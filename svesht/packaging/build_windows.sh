#!/bin/bash
# Builds the Свещ desktop app for Windows and Svesht-<version>-Setup.exe. Run in Git Bash on Windows:
#
#   PY=/c/path/to/python.exe WEBVIEW2='C:\path\to\webview2' ISCC='C:\path\to\ISCC.exe' bash svesht/packaging/build_windows.sh
#
# PY        CPython 3.14.10 or a later 3.14 with packaging/requirements_app.txt installed (as upstream's build_app_windows.sh).
# WEBVIEW2  Folder with the three Microsoft files from the NuGet package Microsoft.Web.WebView2 1.0.3856.49, checked against
#           upstream's hashes below. Defaults to app\webview2\.
# ISCC      Inno Setup 6's compiler. Without it the app folder is built and no installer.
# OUT       Build output. Defaults to derived\svesht-build\win.
#
# Upstream's build_app_windows.sh with Свещ's differences: the guides ship inside (build_seed.py, seed.py), there is no local AI
# runner and no setup manifest, and the program is Svesht.exe. The installer is Inno Setup's (svesht_windows.iss), not upstream's
# own setup program: per-user, no administrator prompt, in Bulgarian. Nothing is signed.
set -euo pipefail
HERE="$(dirname "$(realpath "${BASH_SOURCE[0]}")")"
ROOT="$(realpath "$HERE/../..")"
ROOTW="$(cygpath -w "$ROOT")"
HEREW="$(cygpath -w "$HERE")"
PY="${PY:?Set PY to a CPython 3.14 python.exe}"
OUT="${OUT:-$ROOTW\\derived\\svesht-build\\win}"
WEBVIEW2="${WEBVIEW2:-$ROOTW\\app\\webview2}"
OUTU="$(cygpath -u "$OUT")"
mkdir -p "$OUTU/tmp/localappdata" "$OUTU/tmp/pyinstaller"
rm -rf "$OUTU/seed" "$OUTU/ship" "$OUTU/dist"

REALLOCAL="${LOCALAPPDATA:-}"
export TEMP="$OUT\\tmp" TMP="$OUT\\tmp" LOCALAPPDATA="$OUT\\tmp\\localappdata" PYINSTALLER_CONFIG_DIR="$OUT\\tmp\\pyinstaller"
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 PYTHONHASHSEED=0 PYTHONUTF8=1   # UTF-8: the guides' builder prints Cyrillic
unset PYTHONHOME PYTHONPATH

check_hash() {
  local got
  got="$(sha256sum "$(cygpath -u "$WEBVIEW2")/$2" | cut -d' ' -f1)"
  if [ "$got" != "$1" ]; then
    echo "$2 in $WEBVIEW2 is not the expected file: $got" >&2
    exit 1
  fi
}
check_hash 8219a3135436c147f8eb02fb831e99596103eebc18b6d7b794ca93f4c67018a2 Microsoft.Web.WebView2.Core.dll
check_hash c48f8d729dc531288d2c53a6241effe7922ed1b947850b2442008a945c098c48 Microsoft.Web.WebView2.WinForms.dll
check_hash eb5335edeaa6f2122c044e82aab2351dc8c9b4e0fe5e578c71922fb61be285e7 WebView2Loader.dll

"$PY" -I -B -c "import sys; sys.exit(0 if sys.version_info[:2] == (3, 14) and sys.version_info[:3] >= (3, 14, 10) else f'python: want 3.14.10 or a later 3.14, have {sys.version.split()[0]}')"
# As upstream: the native libraries must load here, or PyInstaller quietly leaves them out
"$PY" -I -B -c "import libzim.reader, pypdfium2, onnxruntime, tokenizers"

# The checks CLAUDE.md asks for before anything ships
( cd "$ROOT" && "$PY" -B -m unittest svesht/pipeline/test_numcheck.py svesht/packaging/test_seed.py )
"$PY" -B "$ROOTW\\svesht\\pipeline\\check_catalog.py" "$ROOTW\\translations\\desktop\\en.json" "$ROOTW\\translations\\desktop\\bg.json"

"$PY" -I -B "$ROOTW\\packaging\\ship_app_files.py" "$OUT\\ship"     # web/ and content/ as they ship
"$PY" -B "$HEREW\\build_seed.py" "$OUT\\seed"                # the guides, checked and indexed

VERSION="$("$PY" -I -B -c "import json,sys; print(json.load(open(sys.argv[1], encoding='utf-8'))['version'])" "$ROOTW\\svesht\\site\\site.json")"
STAMP="${STAMP:-$(date -u +%Y%m%d-%H%M%S)}"
cat > "$OUTU/version.txt" <<VERSIONINFO
# UTF-8
VSVersionInfo(ffi=FixedFileInfo(filevers=(${VERSION//./, }, 0), prodvers=(${VERSION//./, }, 0)),
  kids=[StringFileInfo([StringTable('040204B0', [StringStruct('CompanyName', 'Svesht'), StringStruct('FileDescription', 'Свещ'),
    StringStruct('FileVersion', '$VERSION'), StringStruct('ProductName', 'Свещ'), StringStruct('ProductVersion', '$VERSION'),
    StringStruct('Comments', 'build $STAMP')])]),
    VarFileInfo([VarStruct('Translation', [1026, 1200])])])
VERSIONINFO
cp "$HERE/icon/Svesht.ico" "$OUTU/Lastbook.ico"    # app/shell_windows.py loads the window's icon by this name

PIPE="$ROOTW\\svesht\\pipeline"
"$PY" -I -B -m PyInstaller --noconfirm --clean --onedir --windowed --noupx --name Svesht --icon "$HEREW\\icon\\Svesht.ico" --add-data "$OUT\\Lastbook.ico;." --version-file "$OUT\\version.txt" \
  --distpath "$OUT\\dist" --workpath "$OUT\\work" --specpath "$OUT" \
  --paths "$ROOTW\\app" --paths "$ROOTW" \
  --add-data "$OUT\\ship\\web;web" --add-data "$OUT\\ship\\content;content" \
  --add-data "$OUT\\seed;svesht-seed" \
  --add-data "$PIPE\\answercheck.py;svesht\\pipeline" --add-data "$PIPE\\numcheck.py;svesht\\pipeline" --add-data "$PIPE\\quote.py;svesht\\pipeline" --add-data "$PIPE\\hear.py;svesht\\pipeline" --add-data "$PIPE\\extras.py;svesht\\pipeline" --add-data "$PIPE\\extras-v1.json;svesht\\pipeline" \
  --add-data "$PIPE\\word_groups.csv;svesht\\pipeline" --add-data "$PIPE\\phrases.csv;svesht\\pipeline" --add-data "$PIPE\\emergencies.csv;svesht\\pipeline" \
  --add-data "$ROOTW\\svesht\\prompts\\system.bg.md;svesht\\prompts" --add-data "$HEREW\\seed.py;svesht\\packaging" \
  --add-data "$WEBVIEW2\\Microsoft.Web.WebView2.Core.dll;webview2" \
  --add-data "$WEBVIEW2\\Microsoft.Web.WebView2.WinForms.dll;webview2" \
  --add-data "$WEBVIEW2\\WebView2Loader.dll;webview2" \
  --add-data "$ROOTW\\engine\\setup\\roots.pem;engine\\setup" --collect-submodules engine.setup \
  --hidden-import server --hidden-import retrieval --hidden-import assistant --hidden-import llm_local --hidden-import engine.update --hidden-import engine.notes --hidden-import engine.model_server \
  --hidden-import engine.paths --hidden-import engine.library --hidden-import engine.saved_pages --hidden-import engine.quiet_onnx \
  --hidden-import bridge --hidden-import shell_windows --hidden-import clr --hidden-import _cffi_backend \
  --hidden-import csv --hidden-import fractions --hidden-import functools --hidden-import html --hidden-import html.parser --hidden-import math \
  --hidden-import collections --hidden-import json --hidden-import shutil --hidden-import tempfile --hidden-import unicodedata \
  --hidden-import array --hidden-import base64 --hidden-import binascii --hidden-import subprocess --hidden-import threading --hidden-import wave --hidden-import urllib.parse --hidden-import zipfile \
  --exclude-module shell_macos --exclude-module update_macos --exclude-module remote_storage --exclude-module tests \
  --exclude-module webview --exclude-module bottle --exclude-module proxy_tools --exclude-module lastbook_launcher \
  --exclude-module tkinter --exclude-module pytest --exclude-module unittest --exclude-module doctest --exclude-module pdb \
  --exclude-module numpy.tests --exclude-module numpy.testing --exclude-module numpy._core._multiarray_tests --exclude-module numpy.f2py \
  --exclude-module PyInstaller --exclude-module altgraph --exclude-module pefile --exclude-module setuptools --exclude-module pkg_resources \
  --exclude-module _distutils_hack --exclude-module yaml --exclude-module pypdfium2_cli \
  --collect-all libzim --collect-all pypdfium2 --collect-all pypdfium2_raw --collect-all clr_loader --collect-all pythonnet \
  --collect-binaries onnxruntime --collect-binaries tokenizers \
  --python-option "X utf8" \
  "$ROOTW\\app\\main.py"

DIST="$OUT\\dist\\Svesht"
cp "$ROOT/packaging/Lastbook.exe.config" "$(cygpath -u "$DIST")/Svesht.exe.config"    # without it, a downloaded copy cannot open its window
if [ -n "${SVESHT_HEAR:-}" ]; then   # the speech recogniser for spoken questions, made by build_hear.sh (svesht/pipeline/hear.py looks for it here); never its model
  mkdir -p "$(cygpath -u "$DIST")/_internal/voice"
  cp "$(cygpath -u "$SVESHT_HEAR")/svesht-hear.exe" "$(cygpath -u "$SVESHT_HEAR")/LICENSE-whisper.cpp.txt" "$(cygpath -u "$DIST")/_internal/voice/"
  "$(cygpath -u "$DIST")/_internal/voice/svesht-hear.exe" --help 2>&1 | grep -q -e '--suppress-nst'
fi
"$PY" -I -B "$ROOTW\\packaging\\i18n_catalogs.py" --check --web-dir "$DIST\\_internal\\web"
"$PY" -I -B "$ROOTW\\packaging\\scan_app_package.py" "$DIST" --exe Svesht.exe --no-llm --report "$OUT\\package-scan.json"
du -sh "$(cygpath -u "$DIST")"

# Signing: off unless both are given. The certificate stays where its issuer keeps it (a card, a token or a cloud service that
# shows it in this user's certificate store); only its thumbprint is named here, and no key comes into the repository.
#   SIGNTOOL                 signtool.exe from the Windows SDK
#   SVESHT_SIGN_THUMBPRINT   the code-signing certificate's SHA-1 thumbprint
#   SVESHT_SIGN_TIMESTAMP    the issuer's RFC 3161 time-stamp address (default: Certum's)
# Signed: Svesht.exe and the speech recogniser, then (by Inno Setup itself) the uninstaller and Setup.exe.
SIGN_ARGS=()
if [ -n "${SIGNTOOL:-}" ] && [ -n "${SVESHT_SIGN_THUMBPRINT:-}" ]; then
  TS="${SVESHT_SIGN_TIMESTAMP:-http://time.certum.pl}"
  for f in "$DIST\\Svesht.exe" "$DIST\\_internal\\voice\\svesht-hear.exe"; do
    [ -f "$(cygpath -u "$f")" ] || continue
    MSYS2_ARG_CONV_EXCL='*' "$(cygpath -u "$SIGNTOOL")" sign /sha1 "$SVESHT_SIGN_THUMBPRINT" /fd SHA256 /tr "$TS" /td SHA256 "$f"
    MSYS2_ARG_CONV_EXCL='*' "$(cygpath -u "$SIGNTOOL")" verify /pa "$f"
  done
  SIGN_ARGS=("/DSign=1" "/Ssvesht=\$q$SIGNTOOL\$q sign /sha1 $SVESHT_SIGN_THUMBPRINT /fd SHA256 /tr $TS /td SHA256 \$f")
  echo "signed with certificate $SVESHT_SIGN_THUMBPRINT" | tee "$OUTU/signing.txt"
else
  echo "not signed: Windows shows its unknown-publisher warning" | tee "$OUTU/signing.txt"
fi

if [ -n "${ISCC:-}" ]; then
  export LOCALAPPDATA="$REALLOCAL"
  MSYS2_ARG_CONV_EXCL='*' "$(cygpath -u "$ISCC")" "/DAppVersion=$VERSION" "/DDist=$DIST" "/DOutDir=$OUT" "/DIcon=$HEREW\\icon\\Svesht.ico" ${SIGN_ARGS[@]+"${SIGN_ARGS[@]}"} "$HEREW\\svesht_windows.iss"
  ( cd "$OUTU" && sha256sum "Svesht-$VERSION-Setup.exe" | tee "Svesht-$VERSION-Setup.exe.sha256" )
  ls -l "$OUTU/Svesht-$VERSION-Setup.exe"
fi
