#!/usr/bin/env python3
"""Fetch the approved films of the register from their own pages and pack them, in one step, on the owner's computer.

  python3 svesht/pipeline/fetch_videos.py          (from the project's folder, with its own Python: .venv/bin/python)

For each film in svesht/content/videos/videos.json whose row in sources.csv says approved, this asks the program yt-dlp
for the film as one MP4 file and for its still picture, puts them in ~/Desktop/svesht-videos, and then runs pack_videos.py
into ~/Desktop/svesht-videos-packed. It stops with a plain sentence when a film does not arrive, is empty or is not a film:
nothing half-done is packed.

This is a tool a person runs once; it is not part of the app and is never packaged. The app itself reaches the network
only through engine/setup/download.py. yt-dlp is installed into the Python that runs this, if it is not there yet.

Only films whose licence allows copying are in the register. Fetching a file from YouTube with an outside program is
against YouTube's own terms of service even then; the owner decides whether to use this or to ask the authors for the files.

Standard library only, plus the yt-dlp program.
"""
import argparse
import csv
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pack_videos  # noqa: E402
import videos  # noqa: E402

LEAST = 100 * 1000   # a film of a minute is several megabytes; less than this is an error page or a cut download


def stop(text):
    raise SystemExit('\nСПРЯНО: ' + text + '\nНищо не е пакетирано. Копирайте този текст в чата.')


def have_ytdlp():
    return subprocess.run([sys.executable, '-m', 'yt_dlp', '--version'], capture_output=True).returncode == 0


def fetch(register=pack_videos.REGISTER, sources=pack_videos.SOURCES, files=None, out=None, say=print):
    files = Path(files or '~/Desktop/svesht-videos').expanduser()
    out = Path(out or '~/Desktop/svesht-videos-packed').expanduser()
    with open(sources, encoding='utf-8', newline='') as f:
        status = {r['id']: (r.get('status') or '').strip() for r in csv.DictReader(f)}
    films = json.loads(Path(register).read_text(encoding='utf-8'))
    for v in films:
        if status.get(v['id']) != 'approved':
            stop(f"{v['id']} is not approved in sources.csv.")
        if not re.fullmatch(r'https://www\.youtube\.com/watch\?v=[A-Za-z0-9_-]{11}', v['source_url']):
            stop(f"{v['id']}: this tool only knows YouTube addresses, not {v['source_url']}")
    if not have_ytdlp():
        say('installing yt-dlp …')
        subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'yt-dlp'])
        if not have_ytdlp():
            stop('yt-dlp could not be installed (is there internet?).')
    files.mkdir(parents=True, exist_ok=True)
    for v in films:
        vid, key = v['id'], v['source_url'][-11:]
        film = files / f'{vid}.mp4'
        for old in (film, files / f'{vid}.jpg'):
            old.unlink(missing_ok=True)
        say(f"fetching {v['title']} …")
        # one ready MP4 (picture and sound together), so nothing has to be joined and no other program is needed
        got = subprocess.run([sys.executable, '-m', 'yt_dlp', '--no-playlist', '--no-part', '-q', '-f', 'b[ext=mp4]', '-o', str(film), v['source_url']])
        if got.returncode != 0 or not film.is_file():
            stop(f"{v['title']} did not download ({v['source_url']}).")
        if film.stat().st_size < LEAST or not videos.looks_right(film):
            stop(f"{v['title']}: the downloaded file is empty or not a film ({film.stat().st_size} bytes).")
        still = files / f'{vid}.jpg'       # the picture shown in the list; a film without one is still packed
        subprocess.run(['curl', '-fsS', '--max-time', '60', '-o', str(still), f'https://i.ytimg.com/vi/{key}/hqdefault.jpg'], capture_output=True)
        if still.is_file() and (still.stat().st_size < 1000 or not videos.looks_right(still)):
            still.unlink()
        say(f'  {film.stat().st_size / 1e6:.1f} MB' + ('' if still.is_file() else ', no still picture'))
    entry = pack_videos.pack(files, out, register=register, sources=sources, say=lambda *a: None)
    piece = out / entry['files'][0]['url'].rsplit('/', 1)[-1]
    say('\nГОТОВО. Файл за качване в Cloudflare (папка videos):\n  ' + str(piece))
    say('\nКопирайте в чата всичко от следващия ред до края:\n' + json.dumps(entry, indent=2))
    return entry


def main(argv=None):
    ap = argparse.ArgumentParser(description='Fetch the approved films and pack them for the „Добавки“ page.')
    ap.add_argument('--files', help='where the films go (default: ~/Desktop/svesht-videos)')
    ap.add_argument('--out', help='where the pack goes (default: ~/Desktop/svesht-videos-packed)')
    a = ap.parse_args(argv)
    fetch(files=a.files, out=a.out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
