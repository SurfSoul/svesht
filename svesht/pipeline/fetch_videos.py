#!/usr/bin/env python3
"""Fetch the approved YouTube films of the register onto the owner's computer, for pack_videos.py.

  .venv/bin/python svesht/pipeline/fetch_videos.py                     into ~/Desktop/svesht-films
  .venv/bin/python svesht/pipeline/fetch_videos.py --out <folder>

For each film in svesht/content/videos/videos.json whose address is a YouTube page, in order:
  1. its row in svesht/content/sources.csv must say status: approved (the owner watched it), or it is skipped;
  2. YouTube is asked for the film's licence, and it must be Creative Commons today, or it is skipped: an author can
     take the licence back, and a film without it needs the publisher's written permission;
  3. the film is saved whole and unedited as <id>.mp4 (at most 720 lines high) and its still as <id>.jpg.
A film that is already in the folder is not fetched again. Nothing is uploaded anywhere and nothing else is fetched.

This runs on the owner's computer, never in the app: the app's only network use stays the „Добавки“ page (D29).
The owner chose on 2026-12-31 to fetch such films (D37); before that the films waited for their authors' own files.

It needs three free programs, and on the first run puts them into the Python folder it was started from (the
repository's .venv), nowhere else on the computer, with pip from pypi.org:
  yt-dlp[default]   fetches the film; its yt-dlp-ejs part reads YouTube's page scripts
  deno              runs those scripts; without it YouTube offers yt-dlp only streamed formats and the fetch fails
  imageio-ffmpeg    brings ffmpeg, which joins a film's picture and sound: above 360 lines YouTube keeps them apart
"""
import argparse
import csv
import json
import re
import ssl
import subprocess
import sys
import sysconfig
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REGISTER = ROOT / 'svesht' / 'content' / 'videos' / 'videos.json'
SOURCES = ROOT / 'svesht' / 'content' / 'sources.csv'
PAGE = re.compile(r'^https://www\.youtube\.com/watch\?v=([A-Za-z0-9_-]{11})$')
TOOL = [sys.executable, '-m', 'yt_dlp']
NEEDS = ['yt-dlp[default]', 'deno', 'imageio-ffmpeg', 'certifi']
# H.264 picture and AAC sound first: every computer's own player takes them. Then whatever fits in 720 lines.
FORMAT = 'bv*[height<=720][vcodec^=avc1]+ba[acodec^=mp4a]/b[height<=720][ext=mp4]/bv*[height<=720]+ba/b[height<=720]'


def helpers():
    """(path of deno, path of ffmpeg), each None when it is not in this Python's folder."""
    deno = next((p for p in (Path(sysconfig.get_path('scripts')) / n for n in ('deno', 'deno.exe')) if p.is_file()), None)
    try:
        import imageio_ffmpeg
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:                                           # not installed, or no ffmpeg for this computer
        ffmpeg = None
    return deno, ffmpeg


def ready(say=print):
    """Install what is missing into this Python's folder, then build yt-dlp's command line."""
    deno, ffmpeg = helpers()
    if not (deno and ffmpeg) or subprocess.run(TOOL + ['--version'], capture_output=True).returncode != 0:
        if sys.prefix == sys.base_prefix:
            raise SystemExit('Start this with the repository\'s own Python, so nothing is installed outside it:  .venv/bin/python svesht/pipeline/fetch_videos.py')
        say(f'installing into {sys.prefix}: ' + ', '.join(NEEDS))
        subprocess.run([sys.executable, '-m', 'pip', 'install', '--quiet', '--upgrade'] + NEEDS, check=True)
        deno, ffmpeg = helpers()
    if not (deno and ffmpeg):
        raise SystemExit(f"still missing after the install: {'' if deno else 'deno '}{'' if ffmpeg else 'ffmpeg'}")
    return TOOL + ['--js-runtimes', f'deno:{deno}', '--ffmpeg-location', str(ffmpeg)]


def licence(url, run=subprocess.run, tool=TOOL):
    r = run(tool + ['--no-playlist', '--skip-download', '--print', '%(license)s', url], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ''


def trusted():
    """The authorities that sign websites' certificates: python.org's Python on a Mac has none of its own, so certifi's list
    is used when it is there. The check is never turned off."""
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def still(key, to, get=urllib.request.urlopen, say=print):
    try:
        with get(f'https://i.ytimg.com/vi/{key}/hqdefault.jpg', timeout=30, context=trusted()) as r:
            b = r.read(2_000_000)
        if b[:3] == b'\xff\xd8\xff':
            to.write_bytes(b)
            return
        say(f'no still for {to.stem}: what came was not a picture')
    except OSError as e:
        say(f'no still for {to.stem} ({e}); the film is shown without one')


def fetch(out, register=REGISTER, sources=SOURCES, run=subprocess.run, get=urllib.request.urlopen, say=print, tool=TOOL):
    out = Path(out).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    with open(sources, encoding='utf-8', newline='') as f:
        status = {r['id']: r['status'] for r in csv.DictReader(f)}
    got = []
    for v in json.loads(Path(register).read_text(encoding='utf-8')):
        m = PAGE.match(v.get('source_url', ''))
        if not m:
            continue
        vid, url, to = v['id'], v['source_url'], out / f"{v['id']}.mp4"
        if status.get(v.get('source') or vid) != 'approved':
            say(f'skipped, not approved in sources.csv: {vid}')
            continue
        if to.is_file():
            say(f'already here: {vid}')
            if not (out / f'{vid}.jpg').is_file():
                still(m.group(1), out / f'{vid}.jpg', get, say)
            got.append(vid)
            continue
        lic = licence(url, run, tool)
        if 'creative commons' not in lic.lower():
            say(f"skipped, YouTube does not show a Creative Commons licence (it says {lic or 'nothing'!r}): {vid}")
            continue
        r = run(tool + ['--no-playlist', '-f', FORMAT, '--merge-output-format', 'mp4', '--remux-video', 'mp4', '-o', str(to), url])
        if r.returncode != 0 or not to.is_file():
            say(f'not fetched (yt-dlp stopped): {vid}')
            continue
        still(m.group(1), out / f'{vid}.jpg', get, say)
        say(f'fetched: {vid}  {to.stat().st_size / 1e6:.1f} MB  licence: {lic}')
        got.append(vid)
    say(f'{len(got)} film(s) in {out}')
    return got


def main(argv=None):
    ap = argparse.ArgumentParser(description='Fetch the approved, Creative Commons YouTube films of the register (runs on the owner\'s computer).')
    ap.add_argument('--out', default='~/Desktop/svesht-films', help='the folder for the films')
    a = ap.parse_args(argv)
    fetch(a.out, tool=ready())
    return 0


if __name__ == '__main__':
    sys.exit(main())
