#!/usr/bin/env python3
"""Add-ons a person chooses to download: the map of Bulgaria, the Bulgarian Wikipedia, the speech model for spoken questions (D29)
and short videos with an open licence (D33).

The page (web/svesht-extras.js) shows what the app already holds and what can be added, with sizes. The person ticks what
they want and presses „Изтегляне“; the files come straight into the data folder, and from then on they work with no internet.

  GET  /api/svesht/extras   {"first": bool, "free": bytes, "items": [{"id", "size", "installed", "soon", "date"}], "job": {...}}
  POST /api/svesht/extras   {"start": ["wikipedia", "voice"]}  start, or carry on, a download of these
                            {"stop": true}                      pause it; what has arrived is kept
                            {"seen": true}                      the first-start screen has been answered; do not open it again

Rules kept here:
  - Nothing reaches the network until the person presses the button. Opening the page, or the app, asks nobody anything.
  - Every connection is made by engine/setup/download.py, the app's one network module: HTTPS only, to the hosts it lists,
    trusting only its own root certificates, with no proxy. This file opens no connection itself.
  - What may be fetched is a fixed list of kinds (KINDS). For each: one host, one file-name pattern, one folder under the
    data folder. A list that names anything else is refused whole, wherever it came from.
  - Every file is checked against the SHA-256 in the list while it arrives, and by its first bytes, before it is moved into
    place. A file that fails is deleted and nothing changes.
  - The list of files is extras-v1.json, beside this file. When a download starts, one small GET asks svesht.bg for a newer
    copy of the same list (Kiwix replaces its Wikipedia file every few months); it is used only if it passes the same checks
    and is not older than the bundled one. With no answer, the bundled list is used.
  - Nothing about the person or the computer is sent: a request is the file's address and a Range.

The map comes as a zip cut into pieces (svesht/pipeline/pack_map.py): the pieces are read as one file, only the map's own
file names are taken out of it, and the files are swapped in together once all of them are whole. The videos come the same way
(svesht/pipeline/pack_videos.py); what their zip may hold, and how they join the catalogue, is in svesht/pipeline/videos.py.

A paused or broken download leaves <data>/svesht-downloads/<kind>/<file>.part; pressing the button again carries on from there.

Standard library only, plus the engine's downloader.
"""
import json
import os
import re
import shutil
import sys
import threading
import urllib.parse
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hear  # noqa: E402
import videos  # noqa: E402

BUNDLED = Path(__file__).with_name('extras-v1.json')
REMOTE = 'https://svesht.bg/extras-v1.json'
SPARE = 1024 ** 3              # disk space left free after everything chosen has arrived
WORK = 'svesht-downloads'      # in the data folder: files on their way
SEEN = 'svesht-extras.json'    # in the data folder: {"seen": true} once the first-start screen was answered
ORDER = ('map', 'wikipedia', 'voice', 'videos')   # as the page lists them. A list may also name one as coming: its size, and no file
MAP_FILES = ('derived/geo/national.sqlite', 'derived/geo/places.sqlite', 'derived/geo/map.sqlite', 'derived/geo/national-status.json',
             'derived/geo/socal-cells.json', 'map-set.json')   # what build_map_bg.py makes, and all a map zip may hold

# What may be fetched, and nothing else. host: the one server a file of this kind may be asked from (the downloader follows a
# redirect only to another host on its own list). name: the file's name, which is also the last part of its address.
# to: its folder under the data folder. magic: how such a file begins. least: fewer bytes than this is not that file.
# most: how many files (pieces) a list may name for it. unpack: the pieces are one zip, opened by _unpack_map() or _unpack_videos().
KINDS = {
    'map': {'host': 'downloads.svesht.bg',               # Свещ's own storage (Cloudflare R2), D30
            'name': re.compile(r'^svesht-map-bg-20\d\d-\d\d-\d\d\.zip\.(0[1-9])$'),
            'to': (WORK, 'map'), 'magic': None, 'least': 1, 'most': 9, 'unpack': True},
    'wikipedia': {'host': 'mirror.download.kiwix.org',   # Kiwix's own server; download.kiwix.org hands out mirrors on any host
                  'name': re.compile(r'^wikipedia_bg_(all|top)_(maxi|nopic|mini)_(20\d\d)-(0[1-9]|1[0-2])\.zim$'),
                  'to': ('library-data', 'collections'), 'magic': (b'ZIM\x04',), 'least': 50 * 2 ** 20},
    'videos': {'host': 'downloads.svesht.bg',            # the same storage as the map; only films whose licence allows copying (D33)
               'name': re.compile(r'^svesht-videos-bg-20\d\d-\d\d-\d\d\.zip\.(0[1-9])$'),
               'to': (WORK, 'videos'), 'magic': None, 'least': 1, 'most': 9, 'unpack': True},
    'voice': {'host': 'huggingface.co',                  # the whisper.cpp project's model page
              'name': re.compile(r'^ggml-large-v3-turbo(-q[58]_0)?\.bin$'),
              'to': ('models',), 'magic': hear.MAGIC, 'least': hear.MIN_SIZE},
}

_allowed = None                # tests only: their own hosts and TLS context for a local server. The app never sets these.
_context = None
_lock = threading.Lock()
_job = {'state': 'idle'}       # idle | running | stopped | failed | done
_control = None
_thread = None


def _data():
    return hear._paths()[2]


def _download():
    from engine.setup import download   # only when a download is asked for
    return download


def _host_ok(url, kind):
    try:
        u = urllib.parse.urlsplit(url)
    except ValueError:
        return None
    if u.scheme != 'https' or u.username or u.password or u.query or u.fragment:
        return None
    if _allowed is None and (u.port not in (None, 443) or u.hostname != KINDS[kind]['host']):
        return None
    if _allowed is not None and u.hostname not in _allowed:
        return None
    return u


def validate(raw):
    """The list as this app will use it, or ValueError. Anything it does not know (a kind, a host, a file name) refuses the whole list."""
    if not isinstance(raw, dict) or raw.get('version') != 1 or not re.fullmatch(r'20\d\d-\d\d-\d\d', str(raw.get('updated') or '')):
        raise ValueError('not an extras list')
    items = {}
    for it in raw.get('items') or []:
        if not isinstance(it, dict) or it.get('id') in items:
            raise ValueError('bad item')
        kind = it.get('id')
        if kind in ORDER and it.get('soon') is True and not it.get('files'):   # shown as coming, with its size; nothing to fetch
            size = it.get('size')
            if not isinstance(size, int) or isinstance(size, bool) or size <= 0:
                raise ValueError('bad size')
            items[kind] = {'id': kind, 'soon': True, 'size': size, 'files': []}
            continue
        if kind not in KINDS or not isinstance(it.get('files'), list) or not 1 <= len(it['files']) <= KINDS[kind].get('most', 1):
            raise ValueError('unknown item')
        k, files = KINDS[kind], []
        for n, f in enumerate(it['files'], 1):
            if not isinstance(f, dict):
                raise ValueError('bad file')
            url, size, sha = f.get('url'), f.get('size'), f.get('sha256')
            u = _host_ok(url, kind) if isinstance(url, str) else None
            name = u.path.rsplit('/', 1)[-1] if u else ''
            if not u or not k['name'].match(name) or urllib.parse.quote(u.path) != u.path:
                raise ValueError('address not allowed')
            if k.get('unpack') and (name[-2:] != f'{n:02d}' or name[:-2] != files[0]['name'][:-2] if files else name[-2:] != '01'):
                raise ValueError('pieces out of order')   # .01, .02, … of one zip
            if not isinstance(size, int) or isinstance(size, bool) or size < k['least'] or size > 64 * 2 ** 30:
                raise ValueError('bad size')
            if not isinstance(sha, str) or not re.fullmatch(r'[0-9a-f]{64}', sha):
                raise ValueError('bad checksum')
            files.append({'url': url, 'name': name, 'size': size, 'sha256': sha})
        row = {'id': kind, 'soon': False, 'size': sum(f['size'] for f in files), 'files': files}
        if k.get('unpack'):                               # what the zip holds once opened: the room it needs, and the most it may write
            room = it.get('installed_size')
            if not isinstance(room, int) or isinstance(room, bool) or not 0 < room <= 64 * 2 ** 30:
                raise ValueError('bad size')
            row['installed_size'] = room
        items[kind] = row
    return {'updated': raw['updated'], 'items': items}


def bundled():
    return validate(json.loads(BUNDLED.read_text(encoding='utf-8')))


def newest():
    """The bundled list, or svesht.bg's when it answers with a valid one that is not older. One small GET; called only when
    the person has pressed the button."""
    own = bundled()
    try:
        d = _download()
        got = d.fetch_small(REMOTE, allowed=_allowed, context=_context)
        other = validate(json.loads(got.decode('utf-8'))) if got else None
    except Exception:
        other = None                # no answer, not a list, or not allowed: the bundled one stands
    return other if other and other['updated'] >= own['updated'] else own


def installed(kind):
    data = _data()
    try:
        if kind == 'wikipedia':
            return any(p.is_file() for p in (data / 'library-data' / 'collections').glob('wikipedia_bg_*.zim'))
        if kind == 'voice':
            return hear.model() is not None
        if kind == 'videos':
            return videos.installed(data / 'library-data')
        if kind == 'map':
            return (data / 'derived' / 'geo' / 'national.sqlite').is_file() and (data / 'map-set.json').is_file()
    except OSError:
        pass
    return False


def _seen():
    try:
        return bool(json.loads((_data() / SEEN).read_text(encoding='utf-8')).get('seen'))
    except (OSError, ValueError, AttributeError):
        return False


def _mark_seen():
    try:
        (_data() / SEEN).write_text('{"seen": true}\n', encoding='utf-8')
    except OSError as e:
        print('extras: could not remember that the screen was answered:', type(e).__name__, flush=True)


def status(manifest=None):
    """What the page shows. Reads the bundled list and the disk; asks nobody."""
    m = manifest or bundled()
    items = []
    for kind in ORDER:
        it = m['items'].get(kind)
        if not it:
            continue
        row = {'id': kind, 'size': it['size'], 'installed': installed(kind), 'soon': it['soon']}
        if it.get('installed_size'):
            row['installed_size'] = it['installed_size']   # a zip: what it takes on the disk once opened
        if kind == 'wikipedia' and it['files']:
            d = KINDS[kind]['name'].match(it['files'][0]['name'])
            row['date'] = d.group(3) + '-' + d.group(4)
        items.append(row)
    try:
        free = shutil.disk_usage(_data()).free
    except OSError:
        free = None
    with _lock:
        job = dict(_job)
    offered = [r for r in items if not r['soon'] and not r['installed']]
    return {'first': bool(offered) and not _seen() and job['state'] == 'idle', 'free': free, 'spare': SPARE, 'items': items, 'job': job}


def _set(**kw):
    with _lock:
        _job.update(kw)


def _place(kind, f, src):
    """A finished, checked file goes to its folder. An older Bulgarian Wikipedia is removed only once the new one is in place."""
    k, data = KINDS[kind], _data()
    if k.get('unpack'):
        return                      # a piece of the zip: it waits where it is for the others
    with open(src, 'rb') as fh:
        head = fh.read(4)
    if head not in k['magic']:
        os.unlink(src)
        raise _download().Failed('bad_file', 'not the file its name says')
    folder = data.joinpath(*k['to'])
    folder.mkdir(parents=True, exist_ok=True)
    os.replace(src, folder / f['name'])
    if kind == 'wikipedia':
        for old in folder.glob('wikipedia_bg_*.zim'):
            if old.name != f['name'] and old.is_file():
                try:
                    old.unlink()
                except OSError:
                    pass


class _Pieces:
    """The pieces of one zip read as a single file, for zipfile: no second copy of 480 MB is written to join them."""

    def __init__(self, paths):
        self.paths, self.sizes = paths, [os.path.getsize(p) for p in paths]
        self.size, self.at, self.open_i, self.f = sum(self.sizes), 0, None, None

    def seekable(self):
        return True

    def tell(self):
        return self.at

    def seek(self, n, whence=0):
        self.at = max(0, n if whence == 0 else self.at + n if whence == 1 else self.size + n)
        return self.at

    def read(self, n=-1):
        n = self.size - self.at if n is None or n < 0 else min(n, self.size - self.at)
        out = []
        while n > 0:
            i, off = 0, self.at
            while off >= self.sizes[i]:
                off -= self.sizes[i]
                i += 1
            if self.open_i != i:
                self.close()
                self.f, self.open_i = open(self.paths[i], 'rb'), i
            self.f.seek(off)
            b = self.f.read(min(n, self.sizes[i] - off))
            if not b:
                break
            out.append(b)
            self.at += len(b)
            n -= len(b)
        return b''.join(out)

    def close(self):
        if self.f:
            self.f.close()
        self.f = self.open_i = None


def _open_zip(it, folder, control, progress, fits, what):
    """Open a kind's zip (its pieces, in order) into <folder>/new and return that folder. fits(names) says whether these are the
    names such a zip may hold; each is taken once, and never more bytes than the list said: a zip that holds anything else, or
    more, is refused whole, its pieces are deleted and nothing changes."""
    d = _download()
    bad = d.Failed('bad_file', what)
    new = folder / 'new'
    shutil.rmtree(new, ignore_errors=True)
    src = _Pieces([str(folder / f['name']) for f in it['files']])
    try:
        try:
            with zipfile.ZipFile(src) as z:
                infos = z.infolist()
                names = [i.filename for i in infos]
                if (len(set(names)) != len(names) or not fits(names)
                        or any(i.flag_bits & 1 or i.is_dir() for i in infos) or sum(i.file_size for i in infos) > it['installed_size']):
                    raise bad
                total, done = sum(i.file_size for i in infos), 0
                for i in infos:
                    out = new.joinpath(*i.filename.split('/'))
                    out.parent.mkdir(parents=True, exist_ok=True)
                    left = i.file_size
                    with z.open(i) as r, open(out, 'wb') as w:
                        while True:
                            control.check()
                            b = r.read(2 ** 20)
                            if not b:
                                break
                            left -= len(b)
                            if left < 0:
                                raise bad
                            w.write(b)
                            done += len(b)
                            progress(done, total)
                    if left:
                        raise bad
        except (zipfile.BadZipFile, zipfile.LargeZipFile, NotImplementedError, EOFError, ValueError, KeyError):
            raise bad from None
    except d.Failed as e:
        src.close()
        if e.code == 'bad_file':    # the pieces are not what they should be: gone, so the next try fetches them again
            shutil.rmtree(folder, ignore_errors=True)
        raise
    finally:
        src.close()
    return new


def _unpack_map(it, folder, control, progress):
    """Open the map's zip and swap its files in. Only MAP_FILES' names are taken."""
    data = _data()
    new = _open_zip(it, folder, control, progress, lambda names: set(names) <= set(MAP_FILES) and {MAP_FILES[0], MAP_FILES[-1]} <= set(names),
                    'not a map of this app')
    (data / 'derived' / 'geo').mkdir(parents=True, exist_ok=True)
    order = sorted((n for n in MAP_FILES if (new.joinpath(*n.split('/'))).is_file()), key=lambda n: n == 'map-set.json')
    for n in order:                 # map-set.json last: it is what says a whole map is here
        os.replace(new.joinpath(*n.split('/')), data.joinpath(*n.split('/')))
    shutil.rmtree(data / 'derived' / 'geo' / 'tilecache', ignore_errors=True)   # tiles drawn from a map before this one
    shutil.rmtree(folder, ignore_errors=True)
    for name in ('server', '__main__'):   # the engine remembers what its map holds; it looks again now
        f = getattr(sys.modules.get(name), 'map_contents', None)
        if hasattr(f, 'cache_clear'):
            f.cache_clear()


def _unpack_videos(it, folder, control, progress):
    """Open the videos' zip and put the films into the library. Only the names videos.py allows are taken; the record list is
    checked (every film with its author, licence and original address; every file named by a record; each file what its name
    says) before anything is moved. The record list goes in last and the catalogue is merged after it, so films cut short by a
    full disk are never listed."""
    d, lib = _download(), _data() / 'library-data'
    bad = d.Failed('bad_file', 'not videos of this app')
    new = _open_zip(it, folder, control, progress, lambda names: videos.MANIFEST in names and all(videos.allowed(n) for n in names), bad.message)
    try:
        media = [p.relative_to(new).as_posix() for p in new.rglob('*') if p.is_file() and p.relative_to(new).as_posix() != videos.MANIFEST]
        videos.records(json.loads((new / videos.MANIFEST).read_text(encoding='utf-8')), media)
        if not all(videos.looks_right(new.joinpath(*n.split('/'))) for n in media):
            raise ValueError('not a film or a picture')
        if not (lib / 'catalog.json').is_file():
            raise ValueError('no library to add them to')
    except (ValueError, OSError):
        shutil.rmtree(folder, ignore_errors=True)
        raise bad from None
    for sub in ('videos/svesht', 'metadata/videos/svesht'):   # an older pack's films that this one no longer holds
        for old in (lib.joinpath(*sub.split('/')).iterdir() if lib.joinpath(*sub.split('/')).is_dir() else ()):
            if old.is_file() and (sub + '/' + old.name) not in media and videos.allowed(sub + '/' + old.name):
                old.unlink()
    for n in media + [videos.MANIFEST]:
        out = lib.joinpath(*n.split('/'))
        out.parent.mkdir(parents=True, exist_ok=True)
        os.replace(new.joinpath(*n.split('/')), out)
    videos.merge(lib, re.search(r'20\d\d-\d\d-\d\d', it['files'][0]['name']).group(0))
    shutil.rmtree(folder, ignore_errors=True)


def _run(ids, control):
    d = _download()
    try:
        m = newest()
        todo = [m['items'][i] for i in ORDER if i in ids and i in m['items'] and not m['items'][i]['soon'] and not installed(i)]
        work = _data() / WORK
        total = sum(it['size'] for it in todo)
        room = sum(it.get('installed_size', 0) for it in todo)   # a zip's pieces stay until its files are out
        have = 0
        for it in todo:             # what a paused download already brought counts as here
            for f in it['files']:
                part = work / it['id'] / (f['name'] + '.part')
                have += min(part.stat().st_size, f['size']) if part.is_file() else 0
        free = shutil.disk_usage(_data()).free
        if total - have + room + SPARE > free:
            raise d.Failed('no_space', 'not enough disk space', need=total - have + room + SPARE, free=free)
        _set(total=total, done=0, error=None)
        before = 0
        for it in todo:
            for f in it['files']:
                def progress(done, size, phase, before=before, kind=it['id']):
                    _set(item=kind, phase=phase, waiting=0, **({'done': before + done} if phase == 'downloading' else {}))
                _set(item=it['id'], phase='downloading')
                dest = work / it['id'] / f['name']
                d.Download(f['url'], dest, f['size'], f['sha256'], control, progress, allowed=_allowed, context=_context,
                           waiting=lambda s: _set(waiting=int(s))).run()
                _place(it['id'], f, dest)
                before += f['size']
                _set(done=before)
            if KINDS[it['id']].get('unpack'):
                _set(item=it['id'], phase='installing')
                (_unpack_videos if it['id'] == 'videos' else _unpack_map)(it, work / it['id'], control, lambda done, size: None)
            try:
                (work / it['id']).rmdir()
            except OSError:
                pass
        try:
            work.rmdir()
        except OSError:
            pass
        _mark_seen()
        _set(state='done', item=None, phase=None, got=[it['id'] for it in todo])
    except d.Stopped:
        _set(state='stopped', phase=None)
    except d.Failed as e:
        print('extras:', e.code, e.message, flush=True)
        _set(state='failed', phase=None, error={'code': e.code, **{k: v for k, v in e.extra.items() if k in ('host', 'need', 'free', 'intercepted')}})
    except Exception as e:          # a disk error, or anything unforeseen: said, never left as "running" for ever
        print('extras:', type(e).__name__, e, flush=True)
        _set(state='failed', phase=None, error={'code': 'no_space' if _download().disk_full(e) else 'disk'})


def start(ids):
    """Start, or carry on, fetching these kinds. False when a download is already running."""
    global _control, _thread
    ids = [i for i in ids if i in KINDS]
    if not ids:
        return False
    with _lock:
        if _job.get('state') == 'running':
            return False
        _job.clear()
        _job.update(state='running', item=None, phase='starting', done=0, total=0, waiting=0, error=None, ids=ids)
        _control = _download().Control()
        _thread = threading.Thread(target=_run, args=(ids, _control), name='svesht-extras', daemon=True)
    _thread.start()
    return True


def stop():
    with _lock:
        c = _control if _job.get('state') == 'running' else None
    if c:
        c.stop('paused')


def handle(h, method):
    """The engine's request handler hands /api/svesht/extras here (server.py)."""
    if h.client_address[0] not in ('127.0.0.1', '::1', '::ffff:127.0.0.1'):   # this computer only: nobody else on the network starts a download here
        return h.send_json({'error': 'not found'}, 404)
    if method == 'GET':
        return h.send_json(status())
    try:
        n = int(h.headers.get('Content-Length') or 0)
        if n < 0 or n > 2000:
            raise ValueError
        req = json.loads(h.rfile.read(n) or b'{}')
        if not isinstance(req, dict):
            raise ValueError
    except ValueError:
        return h.send_json({'error': 'bad request'}, 400)
    if req.get('seen'):
        _mark_seen()
    elif req.get('stop'):
        stop()
    elif isinstance(req.get('start'), list):
        if not start([str(i) for i in req['start'][:8]]) and status()['job']['state'] != 'running':
            return h.send_json({'error': 'nothing to download'}, 400)
    else:
        return h.send_json({'error': 'bad request'}, 400)
    return h.send_json(status())
