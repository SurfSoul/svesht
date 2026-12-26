# PyInstaller spec for Свещ.app (arm64). Run through svesht/packaging/build_macos.sh.
# Upstream's packaging/lastbook_macos.spec with Свещ's differences, kept in a file of its own so upstream's stays untouched:
#   - the name, icon and bundle identifier are Свещ's
#   - the guides ship inside (svesht-seed/, made by build_seed.py; opened by seed.py at the first start)
#   - Свещ's own modules and word lists (svesht/pipeline, svesht/prompts), which assistant.py loads by path
#   - no local AI runner and no setup manifest: this build downloads nothing and has no model (answers are quotes from the guides)
#   - no Sparkle: there is no update check
# When upstream's spec changes (a new hidden import, a new native package), make the same change here.
import importlib
import json
import os
import re
import sysconfig
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_submodules

HERE = Path(SPECPATH)
ROOT = HERE.parents[1]
APP = ROOT / 'app'
SHIP = Path(os.environ['SVESHT_SHIP'])   # web/ and content/ as packaged (packaging/ship_app_files.py), never the source folders
SEED = Path(os.environ['SVESHT_SEED'])   # the bundled library (build_seed.py)
VERSION = json.loads((ROOT / 'svesht' / 'site' / 'site.json').read_text(encoding='utf-8'))['version']


def files(folder, dest, pattern='*'):
    return [(str(p), dest) for p in sorted((SHIP / folder).glob(pattern)) if p.is_file() and p.name != '.DS_Store']


def tree(folder, dest):
    """Every file under folder, keeping its place under dest."""
    return [(str(p), str(Path(dest) / p.relative_to(folder).parent)) for p in sorted(folder.rglob('*')) if p.is_file() and p.name != '.DS_Store']


def clean_sysconfig():
    """As upstream: the standard library's record of how Python was built names folders on the build machine."""
    name = sysconfig._get_sysconfigdata_name()
    built = importlib.import_module(name).build_time_vars
    clean = {k: re.sub(r'/Users/[^\s:\'"]+', '/python', v) if isinstance(v, str) else v for k, v in built.items()}
    folder = Path(workpath) / 'clean-sysconfig'
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f'{name}.py').write_text(f'build_time_vars = {clean!r}\n', encoding='utf-8')
    return folder


datas = files('web', 'web') + files('content', 'content', 'gaps.json') + files('content/topics', 'content/topics', '*.json')
datas += tree(SEED, 'svesht-seed')
# Свещ's own code is loaded by path (assistant.py, app/main.py), so it ships as files; tests and build tools stay out
PIPELINE = ('answercheck.py', 'numcheck.py', 'quote.py', 'hear.py', 'extras.py', 'videos.py', 'extras-v1.json', 'word_groups.csv', 'phrases.csv', 'emergencies.csv')
datas += [(str(ROOT / 'svesht' / 'pipeline' / name), 'svesht/pipeline') for name in PIPELINE]
datas += [(str(ROOT / 'svesht' / 'prompts' / 'system.bg.md'), 'svesht/prompts'), (str(HERE / 'seed.py'), 'svesht/packaging')]
binaries = []
# The speech recogniser for spoken questions (svesht/pipeline/hear.py looks for <app>/voice/svesht-hear), when build_hear.sh has
# made one and SVESHT_HEAR names its folder. Without it the app is built with no recogniser. Its model is never packed.
HEAR = os.environ.get('SVESHT_HEAR')
if HEAR:
    binaries += [(str(Path(HEAR) / 'svesht-hear'), 'voice')]
    datas += [(str(Path(HEAR) / 'LICENSE-whisper.cpp.txt'), 'voice')]
hidden = ['server', 'retrieval', 'assistant', 'llm_local', 'engine.paths', 'engine.library', 'engine.safe_paths', 'engine.encyclopedias', 'engine.saved_pages', 'engine.address_search', 'engine.page_tables', 'engine.notes', 'engine.model_server', 'bridge', 'shell_macos', 'PyObjCTools.AppHelper', 'update_macos']
# what the files above import from the standard library: PyInstaller does not read files it ships as data
hidden += ['csv', 'fractions', 'functools', 'html', 'html.parser', 'math', 'collections', 'json', 'shutil', 'tempfile', 'unicodedata']
hidden += ['array', 'base64', 'binascii', 'subprocess', 'threading', 'wave']   # svesht/pipeline/hear.py, loaded by path like the modules above
hidden += ['os', 're', 'urllib.parse', 'zipfile']   # svesht/pipeline/extras.py, loaded by path; its downloads go through engine.setup.download
hidden += ['hashlib']   # svesht/pipeline/videos.py, loaded by path by extras.py and by svesht/packaging/seed.py
hidden += collect_submodules('engine.setup')
datas += [(str(ROOT / 'engine' / 'setup' / 'roots.pem'), 'engine/setup')]
for package in ('libzim', 'pypdfium2', 'pypdfium2_raw'):   # loaded only when a ZIM or PDF is first opened, and they carry native libraries
    d, b, h = collect_all(package)
    datas += d
    binaries += b
    hidden += h
for package in ('objc', 'CoreFoundation', 'Foundation', 'AppKit', 'WebKit'):
    hidden += collect_submodules(package)

EXCLUDES = [
    'remote_storage',
    'shell_windows', 'clr', 'clr_loader', 'pythonnet',
    'webview', 'bottle', 'proxy_tools',
    'onnxruntime', 'tokenizers',
    'numpy._core._multiarray_tests', 'numpy._core._umath_tests', 'numpy._core._operand_flag_tests', 'numpy._core._rational_tests', 'numpy._core._struct_ufunc_tests',
    'PyObjCTest', 'pytest', 'unittest', 'doctest', 'test', 'numpy.testing', 'numpy.tests', 'numpy.f2py', 'pypdfium2_cli',
    'tkinter', 'idlelib', 'lib2to3', 'ensurepip', 'venv', 'setuptools', 'pkg_resources', 'pip', 'PyInstaller',
]

# Signing is off unless build_macos.sh is given SVESHT_SIGN_IDENTITY (a "Developer ID Application: ..." certificate in the keychain).
# With it PyInstaller signs every library and the app with the hardened runtime, which notarisation needs; without it, ad hoc as before.
SIGN = os.environ.get('SVESHT_SIGN_IDENTITY') or None

a = Analysis([str(APP / 'main.py')], pathex=[str(clean_sysconfig()), str(APP), str(ROOT)], binaries=binaries, datas=datas, hiddenimports=hidden, excludes=EXCLUDES, noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [('X utf8', None, 'OPTION')], exclude_binaries=True, name='Svesht', console=False, argv_emulation=False, target_arch='arm64', codesign_identity=SIGN, entitlements_file=str(HERE / 'svesht.entitlements') if SIGN else None)
coll = COLLECT(exe, a.binaries, a.datas, name='Svesht')
app = BUNDLE(coll, name='Svesht.app', codesign_identity=SIGN, entitlements_file=str(HERE / 'svesht.entitlements') if SIGN else None, icon=str(HERE / 'icon' / 'Svesht.icns'), bundle_identifier='bg.svesht.desktop', version=VERSION, info_plist={
    'CFBundleDisplayName': 'Свещ',
    'CFBundleName': 'Свещ',
    'CFBundleDevelopmentRegion': 'bg',
    'LSApplicationCategoryType': 'public.app-category.reference',
    'LSMinimumSystemVersion': '14.0',   # what numpy's binaries ask for
    'LSRequiresNativeExecution': True,
    'NSHighResolutionCapable': True,
    'NSMicrophoneUsageDescription': 'Свещ използва микрофона само докато казвате въпроса си на глас. Звукът се превръща в текст на този компютър и не се пази.',
})
