#!/bin/bash
# Has Apple check a signed disk image (notarisation) and staples the answer to it, so it opens with no warning and with no
# internet:   bash svesht/packaging/notarize_macos.sh <Svesht-...dmg>
# The image must be signed already (build_macos.sh with SVESHT_SIGN_IDENTITY). The Apple account is read from the environment
# and never written anywhere:
#   SVESHT_NOTARY_APPLE_ID, SVESHT_NOTARY_PASSWORD (an app-specific password), SVESHT_NOTARY_TEAM_ID
# Stapling changes the file, so its checksum beside it is written again.
set -euo pipefail
DMG="$1"
OUT="$(cd "$(dirname "$DMG")" && pwd -P)"
: "${SVESHT_NOTARY_APPLE_ID:?Set SVESHT_NOTARY_APPLE_ID}" "${SVESHT_NOTARY_PASSWORD:?Set SVESHT_NOTARY_PASSWORD}" "${SVESHT_NOTARY_TEAM_ID:?Set SVESHT_NOTARY_TEAM_ID}"
codesign --verify --verbose=2 "$DMG"
xcrun notarytool submit "$DMG" --apple-id "$SVESHT_NOTARY_APPLE_ID" --password "$SVESHT_NOTARY_PASSWORD" --team-id "$SVESHT_NOTARY_TEAM_ID" --wait | tee "$OUT/notary.txt"
grep -q 'status: Accepted' "$OUT/notary.txt" || { echo "Apple did not accept the disk image: see notary.txt (xcrun notarytool log <id> gives the reasons)" >&2; exit 1; }
xcrun stapler staple "$DMG"
xcrun stapler validate "$DMG"
spctl --assess --type open --context context:primary-signature --verbose=2 "$DMG"
( cd "$OUT" && shasum -a 256 "$(basename "$DMG")" | tee "$(basename "$DMG").sha256" )
echo "signed and notarised" | tee "$OUT/signing.txt"
