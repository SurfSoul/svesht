#!/usr/bin/env python3
"""Свещ's own short films: a guide's step-by-step drawings shown one after another, each with the guide's own sentence.

  python3 svesht/content/films/make_films.py --out ~/Desktop/svesht-films            every guide that has drawings
  python3 svesht/content/films/make_films.py --out /tmp/films own-earthquake         one guide
  python3 svesht/content/films/make_films.py --register                               print the entries for videos.json

A film is a title, then each drawing of svesht/content/pictures/pictures.json with its line of the guide, word for word,
then a last frame with 112. Nothing is added: no advice, number or step that the guide does not have. A frame stays for as
long as its sentence takes to read. There is no voice yet; the sound track is silent, so every player takes the file.

Written into --out, for svesht/pipeline/pack_videos.py:
  svesht-film-<guide>.mp4   1280x720, H.264 and AAC, which every computer plays
  svesht-film-<guide>.jpg   the first drawing's frame, for the list
  svesht-film-<guide>.vtt   the sentences with their times; the film's page in the app shows them

Text and drawings are Свещ's own, CC BY 4.0 (D16, D33); so are the films.

Needs two programs on the computer that makes the films (never in the app): Node with Playwright, which draws the frames
in a browser so they look as in the app, and ffmpeg, which joins them. Otherwise the standard library only.
"""
import argparse
import base64
import html
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'svesht' / 'pipeline'))
import pictures  # noqa: E402

PICTURES = ROOT / 'svesht' / 'content' / 'pictures'
OWN = ROOT / 'svesht' / 'content' / 'own'
SECONDS = lambda text: round(max(4.0, len(text) / 13), 1)      # about 13 letters a second, and never under 4 seconds
LEAD = 'Какво да направите, стъпка по стъпка'
LAST = 'При спешен случай се обадете на 112.'


def title_of(guide):
    for line in (OWN / f'{guide}.md').read_text(encoding='utf-8').splitlines():
        if line.startswith('# '):
            return line[2:].strip()
    raise SystemExit(f'{guide}: no title in its guide')


def film_id(guide):
    return 'svesht-film-' + re.sub(r'^own-', '', guide)


def slides(guide):
    """[(text spoken by the frame, its HTML body)]: the title, each drawing with its line, the last frame."""
    title, pics = title_of(guide), json.loads((PICTURES / 'pictures.json').read_text(encoding='utf-8'))[guide]
    e = html.escape
    out = [(f'{title}. {LEAD}.', f'<div class="s t"><h1>{e(title)}</h1><p>{e(LEAD)}</p><p class="by">Свещ · svesht.bg</p></div>')]
    for n, p in enumerate(pics, 1):
        svg = (PICTURES / f"{p['picture']}.svg").read_text(encoding='utf-8')
        out.append((p['line'], f'<div class="s"><div class="pic">{svg}</div><div><div class="n">{n} / {len(pics)}</div>'
                               f'<div class="cap">{e(p["line"])}</div></div><div class="foot">{e(title)} · Свещ</div></div>'))
    out.append((LAST, '<div class="s t"><p class="call">При спешен случай се обадете на</p><p class="big">112</p>'
                      '<p class="by">Текст и рисунки: Свещ, лиценз CC BY 4.0 · svesht.bg<br>Свещ не е медицинска организация.</p></div>'))
    return out


def page(body):
    font = lambda name: base64.b64encode((ROOT / 'web' / name).read_bytes()).decode()
    css = pictures.CSS.split('@media print')[0]
    return f'''<!doctype html><meta charset="utf-8"><style>
@font-face{{font-family:G;src:url(data:font/woff2;base64,{font('svesht-GolosText.woff2')})}}
@font-face{{font-family:U;src:url(data:font/woff2;base64,{font('svesht-Unbounded.woff2')})}}
html,body{{margin:0;width:1280px;height:720px;background:#062B30;color:#ECFAF7;font-family:G,sans-serif;overflow:hidden}}
{css}
.s{{position:absolute;inset:0;display:flex;align-items:center;gap:48px;padding:56px 64px;box-sizing:border-box}}
.pic{{margin:0;max-width:none;width:640px;flex:none}}
.cap{{font-size:38px;line-height:1.3}}.n{{font:700 26px U;color:#FFD75E;margin-bottom:18px}}
.t{{flex-direction:column;justify-content:center;text-align:center;gap:0}}.t h1{{font:700 68px/1.15 U;color:#FFD75E;margin:0 0 28px}}
.t p{{font-size:34px;margin:8px 0;color:#8FC2BE}}.t .call{{color:#ECFAF7}}.t .by{{font-size:24px;margin-top:40px}}
.big{{font:700 150px U !important;color:#FFD75E !important;margin:0 !important}}.foot{{position:absolute;left:64px;bottom:28px;font-size:22px;color:#8FC2BE}}
</style>{body}'''


def stamp(t):
    return f'{int(t // 3600):02d}:{int(t % 3600 // 60):02d}:{t % 60:06.3f}'


def make(guide, out, say=print):
    out, name, parts = Path(out).expanduser(), film_id(guide), slides(guide)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for k, (_, body) in enumerate(parts):
            (tmp / f'{k:02d}.html').write_text(page(body), encoding='utf-8')
        subprocess.run(['node', str(HERE / 'frames.js'), str(tmp)], check=True)
        at, cues, order = 0.0, [], []
        for k, (text, _) in enumerate(parts):
            order += [f"file '{tmp / f'{k:02d}.png'}'", f'duration {SECONDS(text)}']
            cues.append(f'{stamp(at)} --> {stamp(at + SECONDS(text))}\n{text}')
            at += SECONDS(text)
        order.append(f"file '{tmp / f'{len(parts) - 1:02d}.png'}'")     # ffmpeg's list wants the last frame named twice
        (tmp / 'list.txt').write_text('\n'.join(order), encoding='utf-8')
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', str(tmp / 'list.txt'),
                        '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=mono', '-vf', 'fps=10,format=yuv420p', '-c:v', 'libx264', '-preset', 'medium',
                        '-crf', '20', '-c:a', 'aac', '-b:a', '32k', '-shortest', '-movflags', '+faststart', str(out / f'{name}.mp4')], check=True)
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', str(tmp / '01.png'), '-vf', 'scale=640:-2', '-q:v', '3', str(out / f'{name}.jpg')], check=True)
    (out / f'{name}.vtt').write_text('WEBVTT\n\n' + '\n\n'.join(cues) + '\n', encoding='utf-8')
    say(f'{name}.mp4  {at:.0f} s, {len(parts) - 2} drawings')
    return at


def register():
    """The films' entries for svesht/content/videos/videos.json, from the guides as they stand."""
    out = []
    for guide in json.loads((PICTURES / 'pictures.json').read_text(encoding='utf-8')):
        out.append({'id': film_id(guide), 'source': guide, 'title': title_of(guide), 'publisher': 'Свещ', 'source_url': 'https://svesht.bg/',
                    'license': 'CC BY 4.0', 'license_url': 'https://creativecommons.org/licenses/by/4.0/', 'category': 'disaster',
                    'duration': round(sum(SECONDS(t) for t, _ in slides(guide))),
                    'credit': 'Текст и рисунки: Свещ. Лиценз: CC BY 4.0. Филмът показва рисунките и изреченията от наръчника със същото име.'})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Make Свещ's own short films from the guides' drawings.")
    ap.add_argument('guides', nargs='*', help='guide ids such as own-earthquake (all with drawings when left out)')
    ap.add_argument('--out', help='the folder for the films')
    ap.add_argument('--register', action='store_true', help='print the entries for videos.json and make nothing')
    a = ap.parse_args(argv)
    if a.register:
        print(json.dumps(register(), ensure_ascii=False, indent=2))
        return 0
    if not a.out:
        ap.error('--out is needed')
    for guide in a.guides or list(json.loads((PICTURES / 'pictures.json').read_text(encoding='utf-8'))):
        make(guide, a.out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
