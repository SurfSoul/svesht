#!/usr/bin/env python3
"""The videos a person may add to Свещ („Видеоклипове“ on the „Добавки“ page): what a video pack may hold, and how its
records join the library's catalogue.

A pack is one zip (svesht/pipeline/pack_videos.py makes it, extras.py fetches and opens it). Inside, below library-data/:

    videos/svesht/<name>.mp4|webm             the films, whole and unedited
    metadata/videos/svesht/<name>.jpg|png     a still for each, optional
    transcripts/svesht/<name>.vtt             what is said or shown in a film, with times, optional (the film's page shows it)
    manifests/svesht-videos.json              the record list: title, author, licence, the address of the original

Rules kept here:
  - Nothing ships without a licence: every video record names its publisher, its licence, the page that states the licence
    and the address of the original, or the whole pack is refused. The app shows them under „За това видео“.
  - A pack holds only the names above, and every file in it is named by a record: nothing rides along.
  - The catalogue (catalog.json) is what the app reads. merge() puts the pack's records into it and takes out those of an
    older pack; the guides' own records are never touched. engine/library.py's build reads the same record list from
    manifests/, so a rebuilt library keeps the videos.

The search index is not touched, so search and Chat do not find a film by its words; a film's own page shows its text
when the pack brings one. Films are found on the Videos page, by title.

Standard library only.
"""
import hashlib
import json
import os
import re
from pathlib import Path

MANIFEST = 'manifests/svesht-videos.json'
VIDEO = re.compile(r'^videos/svesht/[a-z0-9][a-z0-9-]{0,60}\.(mp4|webm)$')
TEXTS = re.compile(r'^transcripts/svesht/[a-z0-9][a-z0-9-]{0,60}\.vtt$')
THUMB = re.compile(r'^metadata/videos/svesht/[a-z0-9][a-z0-9-]{0,60}\.(jpg|png)$')
COLLECTION = 'Свещ: видеоклипове'
MARK = 'svesht_videos'           # on a catalogue record: it came from a video pack (the value is the pack's date)
MOST = 200                       # records in one pack
TEXT = ('path', 'title', 'kind', 'publisher', 'collection', 'category', 'source_url', 'license', 'license_url', 'notes',
        'upload_date', 'retrieved_at', 'video_path', 'thumbnail_path', 'vtt_path', 'caption_type', 'language')
NEEDED = ('title', 'publisher', 'source_url', 'license', 'license_url')   # a video without these is not shown to anyone
MAGIC = {'mp4': lambda b: b[4:8] == b'ftyp', 'webm': lambda b: b[:4] == b'\x1a\x45\xdf\xa3',
         'jpg': lambda b: b[:3] == b'\xff\xd8\xff', 'png': lambda b: b[:8] == b'\x89PNG\r\n\x1a\n',
         'vtt': lambda b: b[:6] == b'WEBVTT'}


def allowed(name):
    """May a zip of videos hold a file of this name?"""
    return name == MANIFEST or bool(VIDEO.match(name) or THUMB.match(name) or TEXTS.match(name))


def looks_right(path):
    """Does the file begin as its name says (a film, a picture)?"""
    with open(path, 'rb') as f:
        head = f.read(12)
    return MAGIC[str(path).rsplit('.', 1)[-1]](head)


def records(raw, names):
    """The record list as the app will use it, or ValueError. names: the media files that came with it; each must be named by
    a record, and a record may name nothing else."""
    names = set(names) - {MANIFEST}
    if not isinstance(raw, list) or not 1 <= len(raw) <= MOST:
        raise ValueError('not a list of videos')
    out, films, used = [], set(), set()
    for r in raw:
        if not isinstance(r, dict) or set(r) - set(TEXT) - {'duration'}:
            raise ValueError('bad record')
        if any(not isinstance(r[k], str) or len(r[k]) > 2000 or '\x00' in r[k] for k in r if k != 'duration'):
            raise ValueError('bad record')
        d = r.get('duration')
        if d is not None and (not isinstance(d, int) or isinstance(d, bool) or not 0 < d < 24 * 3600):
            raise ValueError('bad length')
        path, kind = r.get('path'), r.get('kind')
        if path not in names or path in used or not r.get('title'):
            raise ValueError('a record names a file that is not here')
        if kind == 'video' and VIDEO.match(path):
            if any(not r.get(k) for k in NEEDED) or any(not re.match(r'^https://[^\s/]+/', r[k]) for k in ('source_url', 'license_url')):
                raise ValueError('a video without its author, licence or original address')
            films.add(path)
        elif kind == 'metadata' and THUMB.match(path) and r.get('thumbnail_path') == path:
            pass
        elif kind == 'transcript' and TEXTS.match(path) and r.get('vtt_path') == path:
            pass
        else:
            raise ValueError('bad record')
        used.add(path)
        out.append(dict(r))
    if used != names or not films or any(r['kind'] != 'video' and r.get('video_path') not in films for r in out):
        raise ValueError('files and records do not match')
    return out


def merge(lib, stamp=''):
    """Put the records of manifests/svesht-videos.json into catalog.json (and take out an older pack's). Returns how many
    videos the catalogue now holds from the pack; 0 when the library has no pack. Raises OSError or ValueError when the
    catalogue or the list cannot be read: nothing is written then."""
    lib = Path(lib)
    cat = lib / 'catalog.json'
    old = [r for r in json.loads(cat.read_text(encoding='utf-8')) if not (isinstance(r, dict) and r.get(MARK) is not None)]
    try:
        raw = json.loads((lib / MANIFEST).read_text(encoding='utf-8'))
    except FileNotFoundError:
        raw = None
    new = []
    if raw is not None:
        here = [r['path'] for r in raw if isinstance(r, dict) and isinstance(r.get('path'), str) and (lib / r['path']).is_file()]
        for r in records(raw, here):
            r.setdefault('collection', COLLECTION)      # the same fields engine/library.py's catalog() fills in
            r.setdefault('category', 'reference')
            r['bytes'] = (lib / r['path']).stat().st_size
            r['id'] = hashlib.sha256(r['path'].encode()).hexdigest()[:16]
            r[MARK] = stamp or 'yes'
            new.append(r)
    taken = {r['path'] for r in new}
    both = sorted([r for r in old if r.get('path') not in taken] + new, key=lambda r: (r.get('category', ''), r.get('collection', ''), r.get('title', '')))
    tmp = cat.with_name('catalog.json.svesht-new')
    tmp.write_text(json.dumps(both, indent=2), encoding='utf-8')   # beside it, then swapped: the app never reads half a catalogue
    os.replace(tmp, cat)
    return sum(1 for r in new if r['kind'] == 'video')


def installed(lib):
    lib = Path(lib)
    try:
        return (lib / MANIFEST).is_file() and any(VIDEO.match(p.relative_to(lib).as_posix()) for p in (lib / 'videos' / 'svesht').iterdir())
    except OSError:
        return False
