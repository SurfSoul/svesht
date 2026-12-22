#!/usr/bin/env python3
"""Pack the map of Bulgaria in a data folder for download from inside the app (the „Добавки“ page, svesht/pipeline/extras.py).

  python3 svesht/pipeline/pack_map.py --data ~/SveshtData --out ~/Desktop/svesht-map

Input: a data folder whose map was built by build_map_bg.py (its map-set.json lists the files). Output, in --out:
  svesht-map-bg-<date>.zip.01, .02, …   one zip of the map's files, cut into pieces of at most 250 MB: the upload page of
                                        the storage Свещ uses (Cloudflare R2) takes one file of up to 315 MB at a time
  extras-map.json                       the "map" entry for svesht/pipeline/extras-v1.json: each piece's address, size and SHA-256

The date is the map data's own (map-set.json, data_as_of). The zip holds only the files extras.MAP_FILES names; the app
refuses a zip with anything else in it. Every file is checked against the size map-set.json gives before it is packed.
Uses no network: a person uploads the pieces.

Map data © OpenStreetMap contributors, ODbL 1.0; the credit is inside the map's own files and on the Map page.

Standard library only.
"""
import argparse
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import extras  # noqa: E402

PIECE = 250 * 1000 * 1000
BASE = 'https://' + extras.KINDS['map']['host'] + '/map/'


def pack(data, out, piece=PIECE, say=print):
    """Write the pieces and extras-map.json into `out`. Returns the entry."""
    data, out = Path(data).expanduser(), Path(out).expanduser()
    try:
        info = json.loads((data / 'map-set.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        raise SystemExit(f'{data}: no map here (no map-set.json); build it first with svesht/pipeline/build_map_bg.py')
    date = str(info.get('data_as_of') or '')
    if not re.fullmatch(r'20\d\d-\d\d-\d\d', date):
        raise SystemExit(f'map-set.json: data_as_of should be a date like 2026-12-16, not {date!r}')
    files = info.get('files') or {}
    names = [n for n in extras.MAP_FILES if n != 'map-set.json']
    if sorted(files) != sorted(n for n in names if n in files) or names[0] not in files:
        raise SystemExit('map-set.json lists files this app does not know: ' + ', '.join(sorted(set(files) - set(names))))
    for n, size in files.items():
        p = data.joinpath(*n.split('/'))
        if not p.is_file() or p.stat().st_size != size:
            raise SystemExit(f'{n}: missing, or not the {size:,} bytes map-set.json gives; build the map again')
    out.mkdir(parents=True, exist_ok=True)
    stem = f'svesht-map-bg-{date}.zip'
    for old in out.glob('svesht-map-bg-*.zip*'):
        old.unlink()
    whole = out / stem
    with zipfile.ZipFile(whole, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for n in [n for n in names if n in files] + ['map-set.json']:
            say(f'packing {n}')
            z.write(data.joinpath(*n.split('/')), n)
    entry = {'id': 'map', 'installed_size': sum(files.values()) + (data / 'map-set.json').stat().st_size, 'files': []}
    with open(whole, 'rb') as f:
        n = 0
        while True:
            block = f.read(piece)
            if not block:
                break
            n += 1
            if n > extras.KINDS['map']['most']:
                raise SystemExit('the map is too large for the pieces the app accepts')
            name = f'{stem}.{n:02d}'
            (out / name).write_bytes(block)
            entry['files'].append({'url': BASE + name, 'size': len(block), 'sha256': hashlib.sha256(block).hexdigest()})
            say(f'{name}  {len(block) / 1e6:.0f} MB')
    whole.unlink()
    extras.validate({'version': 1, 'updated': date, 'items': [entry]})   # what the app will accept, checked here first
    (out / 'extras-map.json').write_text(json.dumps(entry, indent=2) + '\n', encoding='utf-8')
    say(f'upload the {n} piece{"s" if n > 1 else ""} to {BASE} and put extras-map.json into svesht/pipeline/extras-v1.json')
    return entry


def main(argv=None):
    ap = argparse.ArgumentParser(description='Pack the built map of Bulgaria into pieces for download from inside the app (no network).')
    ap.add_argument('--data', required=True, help='the data folder that holds the built map (such as ~/SveshtData)')
    ap.add_argument('--out', required=True, help='a folder for the pieces and extras-map.json')
    a = ap.parse_args(argv)
    pack(a.data, a.out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
