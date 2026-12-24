#!/bin/bash
# The last part of the Windows build: signs the app's programs when a certificate is named, then makes
# Svesht-<version>-Setup.exe with Inno Setup. Run in Git Bash on Windows, by build_windows.sh or by itself:
#
#   DIST='C:\...\dist\Svesht' OUT='C:\...\win' ISCC='C:\path\to\ISCC.exe' bash svesht/packaging/package_windows.sh
#
# DIST     the app folder build_windows.sh made (Svesht.exe inside)
# OUT      where Setup.exe, its .sha256 and signing.txt go
# ISCC     Inno Setup 6's compiler. Without it nothing is packed.
# VERSION  defaults to the version in svesht/site/site.json (PY or `python` reads it)
#
# Signing is off unless both of these are given. The certificate stays where its issuer keeps it (a card, a token, or
# Certum's cloud shown in this user's certificate store by SimplySign Desktop: simplysign.ps1); only its thumbprint is
# named here, and no key comes into the repository.
#   SIGNTOOL                 signtool.exe from the Windows SDK (64-bit)
#   SVESHT_SIGN_THUMBPRINT   the code-signing certificate's SHA-1 thumbprint
#   SVESHT_SIGN_TIMESTAMP    the issuer's RFC 3161 time-stamp address (default: Certum's)
# Signed: Svesht.exe and the speech recogniser, then (by Inno Setup itself) the uninstaller and Setup.exe.
#
# This is a script of its own so that a signing job can run it alone, on a folder an earlier job built: the job that runs
# pip's packages, PyInstaller and the C++ build then never has the certificate within reach.
set -euo pipefail
HERE="$(dirname "$(realpath "${BASH_SOURCE[0]}")")"
ROOT="$(realpath "$HERE/../..")"
HEREW="$(cygpath -w "$HERE")"
DIST="${DIST:?Set DIST to the built app folder}"
OUT="${OUT:?Set OUT to the output folder}"
OUTU="$(cygpath -u "$OUT")"
[ -f "$(cygpath -u "$DIST")/Svesht.exe" ] || { echo "no Svesht.exe in $DIST" >&2; exit 1; }
mkdir -p "$OUTU"
VERSION="${VERSION:-$("${PY:-python}" -I -B -c "import json,sys; print(json.load(open(sys.argv[1], encoding='utf-8'))['version'])" "$(cygpath -w "$ROOT")\\svesht\\site\\site.json")}"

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
  MSYS2_ARG_CONV_EXCL='*' "$(cygpath -u "$ISCC")" "/DAppVersion=$VERSION" "/DDist=$DIST" "/DOutDir=$OUT" "/DIcon=$HEREW\\icon\\Svesht.ico" ${SIGN_ARGS[@]+"${SIGN_ARGS[@]}"} "$HEREW\\svesht_windows.iss"
  if [ ${#SIGN_ARGS[@]} -gt 0 ]; then
    MSYS2_ARG_CONV_EXCL='*' "$(cygpath -u "$SIGNTOOL")" verify /pa "$OUT\\Svesht-$VERSION-Setup.exe"
  fi
  ( cd "$OUTU" && sha256sum "Svesht-$VERSION-Setup.exe" | tee "Svesht-$VERSION-Setup.exe.sha256" )
  ls -l "$OUTU/Svesht-$VERSION-Setup.exe"
fi
