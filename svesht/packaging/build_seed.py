#!/usr/bin/env python3
"""Build the library that ships inside the app (see seed.py):

    python3 svesht/packaging/build_seed.py <new folder> [--python <python with the app's packages>]

Runs make_library.py with its usual checks (approved sources only, every number backed, no 911) and then upstream's own
index builder, so the seed is exactly the library a person would build by hand. The folder gets library-data/ and, in it,
svesht-seed.json: the version from svesht/site/site.json, the number of guides, and an id made from the pages' bytes, so two
builds of the same guides are the same seed and seed.refresh() leaves them alone.

Uses no network. The index builder needs the app's packages (beautifulsoup4 and the rest of packaging/requirements_*.txt):
name that Python with --python when this script runs under another one.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import seed  # noqa: E402


def pages_id(lib):
    """SHA-256 over the guides' pages and their record list: names and bytes, in name order."""
    h = hashlib.sha256()
    files = sorted((lib / 'documents' / 'svesht').rglob('*')) + [lib / 'manifests' / 'svesht.json']
    for p in files:
        if p.is_file():
            h.update(p.relative_to(lib).as_posix().encode('utf-8') + b'\0')
            h.update(hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('out', type=Path, help='a folder that does not exist yet')
    ap.add_argument('--python', default=sys.executable, help='the Python that runs engine/library.py build')
    a = ap.parse_args()
    out = a.out.resolve()
    if out.exists():
        sys.exit(f'{out} exists already: name a new folder, so nothing old is left in the seed')
    run = lambda *cmd, **kw: subprocess.run(cmd, check=True, cwd=ROOT, **kw)
    run(sys.executable, '-B', 'svesht/pipeline/make_library.py', '--translated', 'svesht/content/translated', '--own', 'svesht/content/own',
        '--sources', 'svesht/content/sources.csv', '--data', str(out))
    lib = out / seed.LIBRARY
    env = dict(os.environ, LASTBOOK_LIBRARY=str(lib), PYTHONDONTWRITEBYTECODE='1')
    env.pop('LASTBOOK_DATA', None)
    run(a.python, '-B', 'engine/library.py', 'build', env=env, stdout=subprocess.DEVNULL)
    (lib / 'index.lock').unlink(missing_ok=True)       # the builder's own lock: nothing to ship
    catalog = json.loads((lib / 'catalog.json').read_text(encoding='utf-8'))
    records = catalog if isinstance(catalog, list) else catalog.get('resources') or catalog.get('documents') or []
    guides = sum(1 for p in (lib / 'documents' / 'svesht').glob('*.html'))
    if not guides or not records:
        sys.exit('the seed has no guides: nothing to ship')
    site = json.loads((ROOT / 'svesht' / 'site' / 'site.json').read_text(encoding='utf-8'))
    stamp = {'id': pages_id(lib), 'version': site.get('version', ''), 'guides': guides}
    (lib / seed.STAMP).write_text(json.dumps(stamp, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    size = sum(p.stat().st_size for p in out.rglob('*') if p.is_file())
    print(f'seed: {guides} guides, {size / 1048576:.1f} MB, id {stamp["id"][:12]} in {out}')


if __name__ == '__main__':
    main()
