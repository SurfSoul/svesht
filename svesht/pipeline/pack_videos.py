#!/usr/bin/env python3
"""Pack videos for download from inside the app (the „Добавки“ page, svesht/pipeline/extras.py and videos.py).

  python3 svesht/pipeline/pack_videos.py --files ~/Desktop/svesht-videos --out ~/Desktop/svesht-videos-packed

Input:
  svesht/content/videos/videos.json   the register of films: id, title, publisher, the address of the original, the licence
                                      and the page that states it, topic, length in seconds
  svesht/content/sources.csv          a film is packed only when the row with its id says status: approved
  --files                             a folder with <id>.mp4 (or .webm) for each film, whole and unedited, and optionally
                                      <id>.jpg or .png, a still to show in the list, and <id>.vtt, its text with times.
                                      A film whose file is not there yet is left out and named; the others are packed
Output, in --out:
  svesht-videos-bg-<date>.zip.01, …   one zip, cut into pieces of at most 250 MB (the storage's upload page takes one file
                                      of up to 315 MB at a time)
  extras-videos.json                  the "videos" entry for svesht/pipeline/extras-v1.json

A film whose row is not approved stops the run. Each film's record
carries a line in Bulgarian with its author, its licence and its original address; the app shows it under the film.
Uses no network: a person fetches the films and uploads the pieces.

Standard library only.
"""
import argparse
import csv
import datetime
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import extras  # noqa: E402
import videos  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
REGISTER = ROOT / 'svesht' / 'content' / 'videos' / 'videos.json'
SOURCES = ROOT / 'svesht' / 'content' / 'sources.csv'
PIECE = 250 * 1000 * 1000
BASE = 'https://' + extras.KINDS['videos']['host'] + '/videos/'


def credit(v):
    """What the person reads under the film: who made it, under which licence, and where the original is."""
    if v.get('credit'):
        return v['credit']
    return f"Автор: {v['publisher']}. Лиценз: {v['license']}. Оригинал: {v['source_url']}. Копието в Свещ е цялото видео, без промени."


def pack(files, out, register=REGISTER, sources=SOURCES, date=None, piece=PIECE, say=print):
    """Write the pieces and extras-videos.json into `out`. Returns the entry."""
    files, out = Path(files).expanduser(), Path(out).expanduser()
    date = date or datetime.date.today().isoformat()
    if not re.fullmatch(r'20\d\d-\d\d-\d\d', date):
        raise SystemExit(f'--date should be like 2026-12-24, not {date!r}')
    with open(sources, encoding='utf-8', newline='') as f:
        status = {r['id']: (r.get('status') or '').strip() for r in csv.DictReader(f)}
    members, recs = [], []
    for v in json.loads(Path(register).read_text(encoding='utf-8')):
        vid, row = v['id'], v.get('source') or v['id']     # source: the guide a film of Свещ's own is made from; its row decides
        film = next((files / f'{vid}.{e}' for e in ('mp4', 'webm') if (files / f'{vid}.{e}').is_file()), None)
        if not film:
            say(f'left out, no file yet: {vid}')          # a film whose file has not arrived waits; the others are packed
            continue
        if status.get(row) != 'approved':
            raise SystemExit(f"{vid}: the row {row} in sources.csv says {status.get(row) or 'nothing'!r}, not 'approved'; a film ships only once its licence is on record and it was watched")
        if not videos.looks_right(film):
            raise SystemExit(f'{film.name}: not a film')
        path = f'videos/svesht/{film.name}'
        rec = {'path': path, 'kind': 'video', 'collection': videos.COLLECTION, 'language': 'bg', 'notes': credit(v), 'retrieved_at': date,
               **{k: v[k] for k in ('title', 'publisher', 'source_url', 'license', 'license_url', 'category', 'upload_date') if v.get(k)}}
        if v.get('duration'):
            rec['duration'] = int(v['duration'])
        members.append((film, path))
        recs.append(rec)
        still = next((files / f'{vid}.{e}' for e in ('jpg', 'png') if (files / f'{vid}.{e}').is_file()), None)
        if still:
            if not videos.looks_right(still):
                raise SystemExit(f'{still.name}: not a picture')
            tpath = f'metadata/videos/svesht/{still.name}'
            members.append((still, tpath))
            recs.append({'path': tpath, 'kind': 'metadata', 'title': v['title'], 'collection': videos.COLLECTION, 'video_path': path, 'thumbnail_path': tpath})
        text = files / f'{vid}.vtt'
        if text.is_file():
            if not videos.looks_right(text):
                raise SystemExit(f'{text.name}: not a WebVTT text')
            xpath = f'transcripts/svesht/{text.name}'
            members.append((text, xpath))
            recs.append({'path': xpath, 'kind': 'transcript', 'title': v['title'], 'collection': videos.COLLECTION, 'video_path': path, 'vtt_path': xpath,
                         'caption_type': 'Текст на Свещ'})
    if not recs:
        raise SystemExit(f'no film of the register has its file in {files}')
    try:
        videos.records(recs, [m[1] for m in members])       # what the app will accept, checked here first
    except ValueError as e:
        raise SystemExit(f'the register does not make a pack the app accepts: {e}')
    out.mkdir(parents=True, exist_ok=True)
    stem = f'svesht-videos-bg-{date}.zip'
    for old in out.glob('svesht-videos-bg-*.zip*'):
        old.unlink()
    whole = out / stem
    with zipfile.ZipFile(whole, 'w', zipfile.ZIP_STORED) as z:   # films are already compressed
        for src, name in members:
            say(f'packing {name}')
            z.write(src, name)
        z.writestr(videos.MANIFEST, json.dumps(recs, ensure_ascii=False, indent=2))
    manifest_size = len(json.dumps(recs, ensure_ascii=False, indent=2).encode('utf-8'))
    entry = {'id': 'videos', 'installed_size': sum(m[0].stat().st_size for m in members) + manifest_size, 'files': []}
    with open(whole, 'rb') as f:
        n = 0
        while True:
            block = f.read(piece)
            if not block:
                break
            n += 1
            if n > extras.KINDS['videos']['most']:
                raise SystemExit('the films are too large for the pieces the app accepts')
            name = f'{stem}.{n:02d}'
            (out / name).write_bytes(block)
            entry['files'].append({'url': BASE + name, 'size': len(block), 'sha256': hashlib.sha256(block).hexdigest()})
            say(f'{name}  {len(block) / 1e6:.1f} MB')
    whole.unlink()
    extras.validate({'version': 1, 'updated': date, 'items': [entry]})
    (out / 'extras-videos.json').write_text(json.dumps(entry, indent=2) + '\n', encoding='utf-8')
    say(f'upload the {n} piece{"s" if n > 1 else ""} to {BASE} and put extras-videos.json into svesht/pipeline/extras-v1.json')
    return entry


def main(argv=None):
    ap = argparse.ArgumentParser(description='Pack approved videos into pieces for download from inside the app (no network).')
    ap.add_argument('--files', required=True, help='the folder that holds <id>.mp4 for each film in the register')
    ap.add_argument('--out', required=True, help='a folder for the pieces and extras-videos.json')
    ap.add_argument('--date', help='the date in the pack\'s name (today when left out)')
    a = ap.parse_args(argv)
    pack(a.files, a.out, date=a.date)
    return 0


if __name__ == '__main__':
    sys.exit(main())
