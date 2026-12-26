"""The library that ships inside the app: Свещ's own guides, already indexed (build_seed.py makes it at build time).

Upstream's packaged app opens Setup when it finds no library and offers to download Lastbook's packs. Свещ's guides are a few
megabytes, so the installer carries them and the app opens on them at once, with no download and no question:

    install(seed, target)   first start: copy the seed to the app's own data folder
    refresh(seed, target)   a newer app over an older one: replace the guides the older app put there

Nothing here uses the network. Only the app's own data folder is ever written: a folder the person named with --data or chose
themselves is theirs and stays as it is. What the person added beside the guides (a Wikipedia file in collections/, the map in
derived/, saved pages, notes) is never touched: refresh replaces only the names listed in OWNED.

Standard library only, so the packaged app needs nothing extra for it.
"""
import json
import os
import shutil
import tempfile
from pathlib import Path

LIBRARY = 'library-data'
VIDEOS = 'svesht-videos.json'   # in manifests/: the record list of a downloaded video pack (svesht/pipeline/videos.py)
STAMP = 'svesht-seed.json'      # in library-data/: which seed these guides came from
# What engine/library.py's build and make_library.py write, and so what a newer seed replaces. collections/ (Wikipedia) is not here.
OWNED = ('catalog.json', 'summary.json', 'search.sqlite', 'index.html', 'reader.css', 'text', 'documents/svesht', 'manifests/svesht.json', STAMP)


def bundled(app):
    """The seed inside the app (app: engine.paths.APP), or None when this build carries none (a run from source)."""
    seed = Path(app) / 'svesht-seed'
    return seed if (seed / LIBRARY / 'catalog.json').is_file() and (seed / LIBRARY / STAMP).is_file() else None


def stamp(folder):
    """The seed's stamp in a data folder ({'id': ..., 'version': ..., 'guides': ...}), or None when the folder has none or it is unreadable."""
    try:
        s = json.loads((Path(folder) / LIBRARY / STAMP).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    return s if isinstance(s, dict) and isinstance(s.get('id'), str) else None


def install(seed, target):
    """First start: the seed becomes the data folder `target`. Returns target, or None when it could not be written (the caller
    then opens Setup, as upstream does). Copied beside the target and renamed, so a copy cut short never looks like a library."""
    seed, target = Path(seed), Path(target)
    if (target / LIBRARY / 'catalog.json').is_file():
        return target                       # already a library: never copied over
    tmp = None
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = Path(tempfile.mkdtemp(prefix=target.name + '.', suffix='.new', dir=target.parent))
        shutil.copytree(seed / LIBRARY, tmp / LIBRARY)
        if target.exists():                 # a folder with no library in it (an emptied one, or only a map): the guides go in beside what is there
            os.replace(tmp / LIBRARY, target / LIBRARY)
        else:
            os.replace(tmp, target)
            tmp = None
        return target
    except OSError as e:
        print('svesht seed: could not put the library in place:', e, flush=True)
        return None
    finally:
        if tmp is not None:
            shutil.rmtree(tmp, ignore_errors=True)


def refresh(seed, target):
    """A newer app: replace the guides an older seed put in `target`. Returns True when it did. Does nothing when the folder was
    not made from a seed (no stamp), has this seed already, or holds other record lists in manifests/ than the guides' and a video pack's (then the index covers more
    than the guides, and replacing it would lose that)."""
    seed, target = Path(seed), Path(target)
    new, old = stamp(seed), stamp(target)
    if not new or not old or new['id'] == old['id']:
        return False
    lib = target / LIBRARY
    try:
        if any(p.name not in ('svesht.json', VIDEOS) for p in (lib / 'manifests').iterdir()):
            return False
        work = Path(tempfile.mkdtemp(prefix='seed.', suffix='.new', dir=lib))
    except OSError as e:
        print('svesht seed: could not refresh the guides:', e, flush=True)
        return False
    try:
        for name in OWNED:                  # everything is copied first: a full disk stops here, with the old guides whole
            src = seed / LIBRARY / name
            if src.is_dir():
                shutil.copytree(src, work / name)
            elif src.is_file():
                (work / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, work / name)
        for name in OWNED:                  # then swapped in, the stamp last: a swap cut short is done again at the next start
            dst = lib / name
            if dst.is_dir():
                shutil.rmtree(dst)
            elif dst.exists():
                dst.unlink()
            if (work / name).exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                os.replace(work / name, dst)
        _keep_videos(lib)
        return True
    except OSError as e:
        print('svesht seed: could not refresh the guides:', e, flush=True)
        return False
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _keep_videos(lib):
    """The seed's catalogue lists the guides only. Films the person downloaded („Добавки“, svesht/pipeline/videos.py) are still in
    the folder with their record list, so they go back into the new catalogue. A failure here loses no file: the films are listed
    again the next time a video pack is installed."""
    if not (lib / 'manifests' / VIDEOS).is_file():
        return
    try:
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pipeline'))
        import videos
        videos.merge(lib)
    except Exception as e:
        print('svesht seed: could not list the downloaded videos again:', type(e).__name__, e, flush=True)


def first_start(app, target):
    """What app/main.py calls when it found no library: the data folder to open, or None (no seed in this build, or it could not be written)."""
    seed = bundled(app)
    return install(seed, target) if seed else None


def on_start(app, target, opened):
    """What app/main.py calls with the library it is about to open: refreshes the guides when `opened` is the app's own folder."""
    seed = bundled(app)
    try:
        own = seed is not None and Path(opened).resolve() == Path(target).resolve()
    except OSError:
        own = False
    return refresh(seed, target) if own else False
