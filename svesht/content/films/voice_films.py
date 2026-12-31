#!/usr/bin/env python3
"""Give Свещ's own films a Bulgarian voice. Runs on the owner's computer; the app needs none of this.

  .venv/bin/python svesht/content/films/voice_films.py own-earthquake      one film, to judge the voice
  .venv/bin/python svesht/content/films/voice_films.py                     every film in built/
  .venv/bin/python svesht/content/films/voice_films.py --out <folder>      (default: ~/Desktop/svesht-films)

For each silent film in svesht/content/films/built (made by make_films.py) it reads the film's own sentences from its
.vtt, has the voice speak each one, and writes the film again with every frame lasting as long as its sentence takes to
say, plus a short pause. The words are the guide's, unchanged; nothing is added. The film, its still and its .vtt with the
new times go into --out, where svesht/pipeline/pack_videos.py looks first, so a spoken film replaces its silent one.

The voice is Piper's „Димитър“ (bg_BG-dimitar-medium): recordings given to the public domain (CC0), the model MIT, so the
spoken films may be published like the rest (CC BY 4.0). It says numbers in Bulgarian words: 112 as „сто и дванадесет“.
A voice can still misread a word or a number, and a wrong number is the worst bug: someone listens to every spoken film
to its end before it ships. The lines that hold a number are printed after each film for that.

On the first run this installs, with pip, into the Python folder it was started from (the repository's .venv) and nowhere
else: piper-tts (the voice program, GPL-3; it is only used here, not shipped), imageio-ffmpeg (brings ffmpeg) and certifi
(the list of authorities that sign websites' certificates, which python.org's Python on a Mac lacks). The
voice file, 63 MB, comes once from huggingface.co into that same folder.
"""
import argparse
import os
import re
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILT = HERE / 'built'
VOICE = 'bg_BG-dimitar-medium'
NEEDS = ['piper-tts', 'imageio-ffmpeg', 'certifi']
PAUSE = 0.7                       # seconds of quiet after each sentence, so the eye can finish the drawing
CUE = re.compile(r'(\d\d):(\d\d):(\d\d\.\d\d\d) --> (\d\d):(\d\d):(\d\d\.\d\d\d)\n(.+?)(?:\n\n|\Z)', re.S)


def stamp(t):
    return f'{int(t // 3600):02d}:{int(t % 3600 // 60):02d}:{t % 60:06.3f}'


def cues(vtt):
    """[(start in seconds, text)] of a film's .vtt."""
    return [(int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]), ' '.join(m[7].split())) for m in CUE.finditer(Path(vtt).read_text(encoding='utf-8'))]


def ready(say=print):
    """Install what is missing into this Python's folder and fetch the voice once. Returns (ffmpeg, the voice file)."""
    def have():
        try:
            import certifi  # noqa: F401
            import imageio_ffmpeg
            import piper_tts  # noqa: F401
            return imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            return None
    ffmpeg = have()
    if not ffmpeg:
        if sys.prefix == sys.base_prefix:
            raise SystemExit("Start this with the repository's own Python, so nothing is installed outside it:  .venv/bin/python svesht/content/films/voice_films.py")
        say(f'installing into {sys.prefix}: ' + ', '.join(NEEDS))
        subprocess.run([sys.executable, '-m', 'pip', 'install', '--quiet', '--upgrade'] + NEEDS, check=True)
        ffmpeg = have()
        if not ffmpeg:
            raise SystemExit('piper-tts or ffmpeg is still missing after the install')
    folder = Path(sys.prefix) / 'svesht-voices'
    model = folder / f'{VOICE}.onnx'
    if not (model.is_file() and model.with_name(model.name + '.json').is_file()):
        say(f'fetching the voice {VOICE} (63 MB) into {folder}')
        folder.mkdir(parents=True, exist_ok=True)
        import certifi
        # python.org's Python on a Mac comes without the list of authorities that sign websites' certificates, and the fetch
        # then stops with CERTIFICATE_VERIFY_FAILED. certifi brings that list; the check itself stays on.
        env = dict(os.environ, SSL_CERT_FILE=os.environ.get('SSL_CERT_FILE') or certifi.where())
        if subprocess.run([sys.executable, '-m', 'piper_tts.download_voices', VOICE, '--download-dir', str(folder)], env=env).returncode != 0:
            raise SystemExit('The voice file could not be fetched from huggingface.co (the lines above say why). If they name a certificate, '
                             'the network here may be filtering that site: try another network, such as a phone hotspot.')
    return ffmpeg, model


def piper(model):
    def speak(text, wav):
        subprocess.run([sys.executable, '-m', 'piper_tts', '-m', str(model), '-f', str(wav), '--', text], check=True, capture_output=True)
    return speak


def voice(name, out, ffmpeg, speak, built=BUILT, say=print):
    """Write <out>/<name>.mp4, .jpg and .vtt: the silent film of built/ with each sentence spoken. Returns its length."""
    out = Path(out).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    film, parts = built / f'{name}.mp4', cues(built / f'{name}.vtt')
    if not film.is_file() or not parts:
        raise SystemExit(f'{name}: no silent film with its text in {built}; run make_films.py first')
    run = lambda *a: subprocess.run([ffmpeg, '-loglevel', 'error', '-y', *a], check=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        sound, order, lines, at, fmt = [], [], [], 0.0, None
        for k, (start, text) in enumerate(parts):
            run('-ss', f'{start + 0.5:.3f}', '-i', str(film), '-frames:v', '1', str(tmp / f'{k:02d}.png'))   # each frame stands still: any moment of it will do
            speak(text, tmp / f'{k:02d}.wav')
            with wave.open(str(tmp / f'{k:02d}.wav'), 'rb') as w:
                if fmt and w.getparams()[:3] != fmt[:3]:
                    raise SystemExit(f'{name}: the voice changed its sound format between sentences')
                fmt = w.getparams()
                data = w.readframes(w.getnframes())
            quiet = b'\0' * (int(PAUSE * fmt.framerate) * fmt.sampwidth * fmt.nchannels)
            long = (len(data) + len(quiet)) / (fmt.framerate * fmt.sampwidth * fmt.nchannels)
            sound += [data, quiet]
            order += [f"file '{tmp / f'{k:02d}.png'}'", f'duration {long:.3f}']
            lines.append(f'{stamp(at)} --> {stamp(at + long)}\n{text}')
            at += long
        order.append(f"file '{tmp / f'{len(parts) - 1:02d}.png'}'")        # ffmpeg's list wants the last frame named twice
        (tmp / 'list.txt').write_text('\n'.join(order), encoding='utf-8')
        with wave.open(str(tmp / 'all.wav'), 'wb') as w:
            w.setnchannels(fmt.nchannels); w.setsampwidth(fmt.sampwidth); w.setframerate(fmt.framerate)
            w.writeframes(b''.join(sound))
        run('-f', 'concat', '-safe', '0', '-i', str(tmp / 'list.txt'), '-i', str(tmp / 'all.wav'), '-vf', 'fps=10,format=yuv420p', '-c:v', 'libx264',
            '-preset', 'medium', '-crf', '20', '-c:a', 'aac', '-b:a', '96k', '-ar', '44100', '-t', f'{at:.3f}', '-movflags', '+faststart', str(out / f'{name}.mp4'))
        run('-i', str(tmp / '01.png' if len(parts) > 1 else tmp / '00.png'), '-vf', 'scale=640:-2', '-q:v', '3', str(out / f'{name}.jpg'))
    (out / f'{name}.vtt').write_text('WEBVTT\n\n' + '\n\n'.join(lines) + '\n', encoding='utf-8')
    say(f'{name}.mp4  {at:.0f} s, spoken')
    for _, text in parts:
        if re.search(r'\d', text):
            say(f'    listen for the number: {text}')
    return at


def main(argv=None):
    ap = argparse.ArgumentParser(description="Give Свещ's own films a Bulgarian voice (runs on the owner's computer).")
    ap.add_argument('guides', nargs='*', help='guide ids such as own-earthquake (every film in built/ when left out)')
    ap.add_argument('--out', default='~/Desktop/svesht-films', help='the folder for the spoken films')
    a = ap.parse_args(argv)
    names = ['svesht-film-' + re.sub(r'^own-', '', g) for g in a.guides] or sorted(p.stem for p in BUILT.glob('svesht-film-*.mp4'))
    ffmpeg, model = ready()
    for name in names:
        voice(name, a.out, ffmpeg, piper(model))
    print(f'{len(names)} film(s) in {Path(a.out).expanduser()}. Listen to each one to its end.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
