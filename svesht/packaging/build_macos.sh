#!/bin/bash
# Builds Свещ.app and Svesht-<version>-mac-arm64.dmg for Apple Silicon. Needs uv. Run from anywhere on a Mac:
#   bash svesht/packaging/build_macos.sh
#
# Upstream's packaging/build_app_macos.sh with Свещ's differences (see svesht_macos.spec): the guides ship inside, and there
# is no local AI runner, no setup manifest and no Sparkle, so nothing has to be built or fetched first.
# With SVESHT_HEAR=<folder made by build_hear.sh> the speech recogniser for spoken questions is packed too (never its model).
# Each build gets a new folder, derived/svesht-build/mac/<date-time>/. Nothing is downloaded but the pinned Python packages.
# The app is ad-hoc signed by the build tool and nothing more: no certificate, no notarisation. macOS asks the person to allow
# it the first time (System Settings, Privacy & Security, Open Anyway). Signing is a separate release step.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd -P)"
ROOT="$(cd "$HERE/../.." && pwd -P)"
BUILD="$ROOT/derived/svesht-build"
PYVER=3.11.18   # as upstream: earlier 3.11 releases lack the block on the compromised eMudhra CA keys
VENV="$BUILD/mac-venv-$PYVER"
OUT="$BUILD/mac/$(date +%Y%m%d-%H%M%S)"
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPYCACHEPREFIX="$BUILD/mac/pycache"
export PYINSTALLER_CONFIG_DIR="$BUILD/mac/pyinstaller-cache"
if [ "$(uname -m)" != arm64 ]; then
  echo "This build is for Apple Silicon." >&2
  exit 1
fi
mkdir -p "$OUT"
[ -x "$VENV/bin/python" ] || uv venv --python "$PYVER" "$VENV"
"$VENV/bin/python" -c "import sys; v = '.'.join(map(str, sys.version_info[:3])); sys.exit(None if v == '$PYVER' else f'build Python is {v}, not $PYVER')"
uv pip install --python "$VENV/bin/python" -r "$ROOT/packaging/requirements_macos.txt"
VERSION="$("$VENV/bin/python" -c "import json,sys; print(json.load(open(sys.argv[1], encoding='utf-8'))['version'])" "$ROOT/svesht/site/site.json")"

# The checks CLAUDE.md asks for before anything ships: a build with a failing number check or catalogue does not exist
"$VENV/bin/python" -m unittest "$ROOT/svesht/pipeline/test_numcheck.py" "$HERE/test_seed.py"
"$VENV/bin/python" "$ROOT/svesht/pipeline/check_catalog.py" "$ROOT/translations/desktop/en.json" "$ROOT/translations/desktop/bg.json"

"$VENV/bin/python" -I -B "$ROOT/packaging/ship_app_files.py" "$OUT/ship"   # web/ and content/ as they ship
"$VENV/bin/python" -B "$HERE/build_seed.py" "$OUT/seed"                      # the guides, checked and indexed
export SVESHT_SHIP="$OUT/ship" SVESHT_SEED="$OUT/seed"
"$VENV/bin/python" -m PyInstaller --noconfirm --distpath "$OUT/dist" --workpath "$OUT/work" "$HERE/svesht_macos.spec" 2>&1 | tee "$OUT/build.log"
BUNDLE="$OUT/dist/Svesht.app"
if [ -n "${SVESHT_HEAR:-}" ]; then   # the recogniser is where hear.py looks for it, and it starts from inside the app
  "$BUNDLE/Contents/Frameworks/voice/svesht-hear" --help 2>&1 | grep -q -e '--suppress-nst'
  ls -l "$BUNDLE/Contents/Frameworks/voice/"
fi
"$VENV/bin/python" -I -B "$ROOT/packaging/i18n_catalogs.py" --check --web-dir "$BUNDLE/Contents/Resources/web"
"$VENV/bin/python" "$ROOT/packaging/scan_package_macos.py" "$BUNDLE" --terms-file "$BUILD/scan-terms.txt" | tee "$OUT/scan.txt"
codesign --verify --deep --strict "$BUNDLE"

# The disk image: the app and a shortcut to Applications, so installing is one drag. Read-only and compressed.
DMG="$OUT/Svesht-$VERSION-mac-arm64.dmg"
STAGE="$OUT/dmg"
mkdir -p "$STAGE"
cp -R "$BUNDLE" "$STAGE/"
ln -s /Applications "$STAGE/Applications"
# hdiutil sometimes answers "Resource busy" while the system is still reading the files just copied (seen on GitHub's Mac
# machines, 22 Dec 2026): the same command passes a few seconds later, so it is tried again before the build gives up.
for try in 1 2 3 4 5; do
  hdiutil create -volname "Свещ $VERSION" -srcfolder "$STAGE" -fs HFS+ -format UDZO -ov "$DMG" && break
  [ "$try" = 5 ] && { echo "hdiutil could not make the disk image after 5 tries" >&2; exit 1; }
  sleep $((try * 5))
done
hdiutil verify "$DMG"

# Signing and notarisation: off unless the certificate's name is given. Then the app was signed by the build tool above (the
# spec reads SVESHT_SIGN_IDENTITY), the disk image is signed here, Apple checks it (notarisation) and its answer is stapled to
# the image, so it opens with no warning and with no internet. The keys never come into the repository: the certificate is in
# the keychain, and the Apple account's app-specific password is read from the environment.
#   SVESHT_SIGN_IDENTITY   "Developer ID Application: <name> (<team id>)"
#   SVESHT_NOTARY_APPLE_ID, SVESHT_NOTARY_PASSWORD (app-specific), SVESHT_NOTARY_TEAM_ID   all three, or the image is signed and not notarised
if [ -n "${SVESHT_SIGN_IDENTITY:-}" ]; then
  codesign --verify --deep --strict --verbose=2 "$BUNDLE"
  codesign -d --entitlements - "$BUNDLE" | tee "$OUT/entitlements.txt"
  codesign --force --sign "$SVESHT_SIGN_IDENTITY" --timestamp "$DMG"
  if [ -n "${SVESHT_NOTARY_APPLE_ID:-}" ] && [ -n "${SVESHT_NOTARY_PASSWORD:-}" ] && [ -n "${SVESHT_NOTARY_TEAM_ID:-}" ]; then
    xcrun notarytool submit "$DMG" --apple-id "$SVESHT_NOTARY_APPLE_ID" --password "$SVESHT_NOTARY_PASSWORD" --team-id "$SVESHT_NOTARY_TEAM_ID" --wait | tee "$OUT/notary.txt"
    grep -q 'status: Accepted' "$OUT/notary.txt" || { echo "Apple did not accept the disk image: see notary.txt (xcrun notarytool log <id> gives the reasons)" >&2; exit 1; }
    xcrun stapler staple "$DMG"
    xcrun stapler validate "$DMG"
    spctl --assess --type open --context context:primary-signature --verbose=2 "$DMG"
    echo "signed and notarised" | tee "$OUT/signing.txt"
  else
    echo "signed, NOT notarised (no Apple account given): macOS still warns" | tee "$OUT/signing.txt"
  fi
else
  echo "not signed: macOS asks the person to allow the app" | tee "$OUT/signing.txt"
fi
( cd "$OUT" && shasum -a 256 "$(basename "$DMG")" | tee "$(basename "$DMG").sha256" )
ln -sfn "$BUNDLE" "$BUILD/mac/Svesht.app"
du -sh "$BUNDLE" "$DMG"
echo "Built: $DMG"
