#!/usr/bin/env python3
"""Add-ons a person chooses to download: the Bulgarian Wikipedia and the speech model for spoken questions (D29).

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
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hear  # noqa: E402

BUNDLED = Path(__file__).with_name('extras-v1.json')
REMOTE = 'https://svesht.bg/extras-v1.json'
SPARE = 1024 ** 3              # disk space left free after everything chosen has arrived
SEEN = 'svesht-extras.json'    # in the data folder: {"seen": true} once the first-start screen was answered
WORK = 'svesht-downloads'      # in the data folder: files on their way
ORDER = ('map', 'wikipedia', 'voice')   # as the page lists them. The map has no kind below yet: it has no download address, so a list can only name it as coming

# What may be fetched, and nothing else. host: the one server a file of this kind may be asked from (the downloader follows a
# redirect only to another host on its own list). name: the file's name, which is also the last part of its address.
# to: its folder under the data folder. magic: how such a file begins. least: fewer bytes than this is not that file.
KINDS = {
    'wikipedia': {'host': 'mirror.download.kiwix.org',   # Kiwix's own server; download.kiwix.org hands out mirrors on any host
                  'name': re.compile(r'^wikipedia_bg_(all|top)_(maxi|nopic|mini)_(20\d\d)-(0[1-9]|1[0-2])\.zim$'),
                  'to': ('library-data', 'collections'), 'magic': (b'ZIM\x04',), 'least': 50 * 2 ** 20},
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
        if kind not in KINDS or not isinstance(it.get('files'), list) or len(it['files']) != 1:
            raise ValueError('unknown item')
        k, f = KINDS[kind], it['files'][0]
        if not isinstance(f, dict):
            raise ValueError('bad file')
        url, size, sha = f.get('url'), f.get('size'), f.get('sha256')
        u = _host_ok(url, kind) if isinstance(url, str) else None
        name = u.path.rsplit('/', 1)[-1] if u else ''
        if not u or not k['name'].match(name) or urllib.parse.quote(u.path) != u.path:
            raise ValueError('address not allowed')
        if not isinstance(size, int) or isinstance(size, bool) or size < k['least'] or size > 64 * 2 ** 30:
            raise ValueError('bad size')
        if not isinstance(sha, str) or not re.fullmatch(r'[0-9a-f]{64}', sha):
            raise ValueError('bad checksum')
        items[kind] = {'id': kind, 'soon': False, 'size': size, 'files': [{'url': url, 'name': name, 'size': size, 'sha256': sha}]}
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
        if kind == 'map':
            return (data / 'derived' / 'geo' / 'national.sqlite').is_file()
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


def _run(ids, control):
    d = _download()
    try:
        m = newest()
        todo = [m['items'][i] for i in ORDER if i in ids and i in m['items'] and not m['items'][i]['soon'] and not installed(i)]
        work = _data() / WORK
        total = sum(it['size'] for it in todo)
        have = 0
        for it in todo:             # what a paused download already brought counts as here
            for f in it['files']:
                part = work / it['id'] / (f['name'] + '.part')
                have += min(part.stat().st_size, f['size']) if part.is_file() else 0
        free = shutil.disk_usage(_data()).free
        if total - have + SPARE > free:
            raise d.Failed('no_space', 'not enough disk space', need=total - have + SPARE, free=free)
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
        _set(state='failed', phase=None, error={'code': e.code, **{k: v for k, v in e.extra.items() if k in ('host', 'need', 'free')}})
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
