#!/usr/bin/env python3
"""Spoken questions: turn a few seconds of speech into Bulgarian text, on this computer.

The page records the microphone (web/svesht-hear.js), sends the sound here in pieces, and gets text back, which it puts
into the question box for the person to read and correct. Nothing is answered from sound alone.

  GET  /api/svesht/hear   {"ready": bool, "runner": bool, "model": name or null, "want", "folder", "page"}: the last
                          three are for the page's note on what is missing and where the model file goes
  POST /api/svesht/hear   {"id": "...", "data": base64 of 16 kHz 16-bit mono PCM, "last": bool}
                          -> {"ok": true} for a piece, {"text": "..."} or {"quiet": true} for the last one
                          {"note": "..."}: the page could not record; one line in the log, nothing else
                          {"open": true}: show the models folder in Finder or Explorer

Two things have to be on the computer; without either, pressing the microphone says what is missing:
  - the recogniser: whisper.cpp's command-line program (MIT). In the packaged app: <app>/voice/svesht-hear(.exe).
    From source: `whisper-cli` on PATH, or SVESHT_HEAR_RUNNER=/path/to/it.
  - a model: a whisper.cpp `ggml-*.bin` file in <data>/models/, put there by svesht/pipeline/add_voice.py. Only the
    medium, large and large-v3-turbo models are taken: on Bulgarian the small one gets close to half the words wrong
    (44.8 % against 26.7 % for medium and 19.9 % for large-v2, Common Voice 9, in Whisper's own paper).

Rules kept here:
  - No network. The recogniser is started with the sound file and the model and nothing else, and reads no address.
  - The sound is not kept. It lives in memory while it arrives, in one temporary file while the recogniser reads it,
    and that file is deleted whatever happens.
  - Silence gives no text: a recogniser handed silence invents a sentence, so sound that is too quiet never reaches it.

Standard library only.
"""
import array
import base64
import binascii
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import wave
from pathlib import Path

RATE = 16000
MAX_SECONDS = 30
MAX_BYTES = RATE * 2 * MAX_SECONDS
MAX_PIECE = 200_000            # the JSON of one piece; the app's window lets no POST over 256 KB through (app/bridge.py MAX_POST)
MIN_BYTES = RATE * 2 * 3 // 10  # under 0,3 s nothing was said
QUIET_RMS = 150                # of 32768. A quiet room through a laptop microphone stays well under this; speech is in the thousands
TIMEOUT = 180
KEEP = 60                      # seconds an unfinished recording may wait for its next piece
MODELS = ('ggml-large-v3-turbo-q5_0.bin', 'ggml-large-v3-turbo-q8_0.bin', 'ggml-large-v3-turbo.bin')   # first choice, in this order
ALLOWED = re.compile(r'^ggml-(large|medium)[-\w.]*\.bin$')
LANGUAGE = 'bg'

_lock = threading.Lock()
_parts = {}                    # id -> [bytearray, last time a piece arrived]
_busy = threading.Lock()       # one recognition at a time: the model takes most of a small computer


def _paths():
    """(packaged?, program folder, data folder): the engine's own answer when this runs inside it (engine/paths.py)."""
    try:
        from engine import paths
        return paths.FROZEN, paths.APP, paths.DATA
    except ImportError:
        frozen = bool(getattr(sys, 'frozen', False))
        app = Path(sys._MEIPASS) if frozen else Path(__file__).resolve().parents[2]
        return frozen, app, Path(os.environ.get('LASTBOOK_DATA') or app).resolve()


def runner():
    """The recogniser program, or None."""
    frozen, app, _ = _paths()
    named = os.environ.get('SVESHT_HEAR_RUNNER')
    if named and not frozen:
        p = Path(named)
        return p if p.is_file() else None
    packed = app / 'voice' / ('svesht-hear.exe' if os.name == 'nt' else 'svesht-hear')
    if packed.is_file():
        return packed
    if frozen:
        return None            # the packaged app runs only what was packed with it, never a program found on PATH
    found = shutil.which('whisper-cli') or shutil.which('whisper-cpp')
    return Path(found) if found else None


MAGIC = (b'lmgg', b'ggml')     # whisper.cpp's file mark, 0x67676d6c, as either byte order writes it
MIN_SIZE = 400 * 2**20         # the smallest allowed model is over 500 MB; a smaller file is cut short or is not one
MODEL_PAGE = 'huggingface.co/ggerganov/whisper.cpp'   # where a person fetches the model; shown as text, never opened by the app


def whole(path):
    """Is this a whisper.cpp model file of a size worth using? A download cut short, or a web page saved under the name, is not."""
    try:
        with open(path, 'rb') as f:
            return f.read(4) in MAGIC and path.stat().st_size >= MIN_SIZE
    except OSError:
        return False


def folder():
    _, _, data = _paths()
    return data / 'models'


def model():
    """The model file in <data>/models/, or None. A file with another name is not used, whatever it holds."""
    try:
        names = sorted(p.name for p in folder().iterdir() if p.is_file() and ALLOWED.match(p.name) and whole(p))
    except OSError:
        return None
    for want in MODELS:
        if want in names:
            return folder() / want
    return folder() / names[0] if names else None


def status():
    """What the page needs to show the microphone, or to say what is missing and where the model file goes."""
    r, m = runner(), model()
    if not m:
        try:
            folder().mkdir(exist_ok=True)   # the page tells the person to move the file here, so it has to be there
        except OSError:
            pass
    return {'ready': bool(r and m), 'runner': bool(r), 'model': m.name if m else None,
            'want': MODELS[0], 'folder': str(folder()), 'page': MODEL_PAGE}


def rms(pcm):
    a = array.array('h')
    a.frombytes(pcm[:len(pcm) // 2 * 2])
    if sys.byteorder == 'big':
        a.byteswap()
    return (sum(x * x for x in a) / len(a)) ** 0.5 if a else 0.0


def clean(out):
    """The recogniser's output as one line of text. Its notes on what is not speech ([BLANK_AUDIO], (музика), ♪) are not words."""
    t = re.sub(r'\[[^\]\n]{0,40}\]|\([^)\n]{0,40}\)|[♪♫]+', ' ', out)
    return re.sub(r'\s+', ' ', t).strip()[:600]


HINT_CHARS = 420               # the recogniser reads about 220 tokens of it and drops the start of anything longer


def hint(titles):
    """A line of the library's own words for the recogniser to lean on: the guides' names. A single word said into a
    microphone („Наводнение“) has no sentence around it to help, and the recogniser then writes something that only sounds
    alike; told which words this library is about, it prefers them. It is a lean, not a rule: what was said is still
    what is written, and the person reads it before anything is asked."""
    seen, names = set(), []
    for t in titles or ():
        name = str(t).split(':')[0].strip()
        if name and name.lower() not in seen:
            seen.add(name.lower())
            names.append(name)
    out = 'Въпрос към Свещ. Теми:'
    for name in sorted(names, key=len):
        if len(out) + len(name) + 2 > HINT_CHARS:
            break
        out += ' ' + name + ','
    return out.rstrip(',') + '.' if names else ''


def recognise(pcm, words=''):
    """{'text': ...}, {'quiet': True} or {'error': ...} for a whole recording. words: hint()'s line, or nothing."""
    r, m = runner(), model()
    if not r or not m:
        return {'error': 'not installed'}
    if len(pcm) < MIN_BYTES or rms(pcm) < QUIET_RMS:
        return {'quiet': True}
    fd, name = tempfile.mkstemp(prefix='svesht-hear-', suffix='.wav')
    try:
        with os.fdopen(fd, 'wb') as f, wave.open(f, 'wb') as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(pcm)
        quiet = {'creationflags': 0x08000000} if os.name == 'nt' else {}   # CREATE_NO_WINDOW: no console flashing over the app
        with _busy:
            done = subprocess.run([str(r), '-m', str(m), '-l', LANGUAGE, '-nt', '-np', '-sns', *(['--prompt', words] if words else []), '-f', name], stdin=subprocess.DEVNULL,
                                  capture_output=True, timeout=TIMEOUT, **quiet)
    except (OSError, subprocess.SubprocessError) as e:
        return {'error': type(e).__name__}
    finally:
        try:
            os.unlink(name)
        except OSError:
            pass
    if done.returncode != 0:
        print('hear: the recogniser ended with', done.returncode, done.stderr.decode('utf-8', 'replace')[-400:], flush=True)
        return {'error': 'recogniser failed'}
    text = clean(done.stdout.decode('utf-8', 'replace'))
    return {'text': text} if text else {'quiet': True}


def take(req, titles=None):
    """One piece of a recording. Returns (reply, status). titles: a function giving the library's page titles, for hint()."""
    rid = str(req.get('id') or '')
    if not re.fullmatch(r'[A-Za-z0-9]{8,40}', rid):
        return {'error': 'bad request'}, 400
    try:
        piece = base64.b64decode(str(req.get('data') or ''), validate=True)
    except (binascii.Error, ValueError):
        return {'error': 'bad request'}, 400
    now = time.monotonic()
    with _lock:
        for old in [k for k, v in _parts.items() if now - v[1] > KEEP]:
            del _parts[old]
        if rid not in _parts and len(_parts) >= 2:   # one person, one microphone: more than this is not the app's own page
            return {'error': 'busy'}, 429
        buf = _parts.setdefault(rid, [bytearray(), now])
        buf[0] += piece
        buf[1] = now
        if len(buf[0]) > MAX_BYTES:
            del _parts[rid]
            return {'error': 'too long'}, 413
        if not req.get('last'):
            return {'ok': True}, 200
        pcm = bytes(_parts.pop(rid)[0])
    try:
        words = hint(titles()) if titles else ''
    except Exception:
        words = ''             # the hint is a help, never a reason to fail
    out = recognise(pcm, words)
    return out, 500 if 'error' in out else 200


def handle(h, method, titles=None):
    """The engine's request handler hands /api/svesht/hear here (server.py)."""
    if h.client_address[0] not in ('127.0.0.1', '::1', '::ffff:127.0.0.1'):   # this computer only: a phone on the same network has its own microphone, not this one
        return h.send_json({'error': 'not found'}, 404)
    if method == 'GET':
        return h.send_json(status())
    try:
        n = int(h.headers.get('Content-Length') or 0)
        if n < 0:
            raise ValueError
        if n > MAX_PIECE:
            return h.send_json({'error': 'request too large'}, 413)
        req = json.loads(h.rfile.read(n) or b'{}')
        if not isinstance(req, dict):
            raise ValueError
    except ValueError:
        return h.send_json({'error': 'bad request'}, 400)
    if req.get('open'):   # show the models folder in Finder or Explorer, so the file can be moved there without a terminal
        try:
            folder().mkdir(exist_ok=True)
            if sys.platform == 'darwin':
                subprocess.Popen(['/usr/bin/open', str(folder())], stdin=subprocess.DEVNULL)
            elif os.name == 'nt':
                os.startfile(str(folder()))
            else:
                return h.send_json({'error': 'not here'}, 404)
        except OSError as e:
            print('hear: could not open the folder:', type(e).__name__, flush=True)
            return h.send_json({'error': 'could not open'}, 500)
        return h.send_json({'ok': True})
    if 'note' in req:   # the page could not record: said in the log, where a person helping can read it. A fixed alphabet, so nothing else gets in
        print('hear: the page could not record:', re.sub(r'[^A-Za-z0-9 ._-]', '', str(req['note']))[:80], flush=True)
        return h.send_json({'ok': True})
    out, code = take(req, titles)
    if 'error' in out:
        print('hear:', out['error'], flush=True)
    return h.send_json(out, code)
