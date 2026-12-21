#!/bin/bash
# Starts a built Svesht.app once with an empty home folder and checks the first start: the guides are copied to the app's own
# data folder, the engine opens them, and nothing fails in the log.   bash svesht/packaging/smoke_macos.sh <Svesht.app>
set -euo pipefail
APP="$1"
FAKE="$(cd "$(mktemp -d)" && pwd -P)"   # the real path: the log names the folder as the system resolves it
export HOME="$FAKE"            # the app's folders are under ~/Library/Application Support: a clean first start, and nothing of the user's is touched
DATA="$FAKE/Library/Application Support/Svesht/LastbookData"
"$APP/Contents/MacOS/Svesht" &
PID=$!
for _ in $(seq 60); do
  [ -s "$DATA/derived/logs/lastbook.log" ] && grep -q ' start pid=' "$DATA/derived/logs/lastbook.log" && break
  kill -0 "$PID" 2>/dev/null || break
  sleep 1
done
sleep 8                        # time for the window and the first page
ALIVE=no; kill -0 "$PID" 2>/dev/null && ALIVE=yes
kill "$PID" 2>/dev/null || true
echo "--- log"; cat "$DATA/derived/logs/lastbook.log" 2>/dev/null || echo "(no log)"
echo "--- checks"
[ "$ALIVE" = yes ] || { echo "the app ended by itself" >&2; exit 1; }
[ -f "$DATA/library-data/catalog.json" ] || { echo "the guides were not copied to $DATA" >&2; exit 1; }
[ -f "$DATA/library-data/svesht-seed.json" ] || { echo "no seed stamp" >&2; exit 1; }
grep -q "data=$DATA" "$DATA/derived/logs/lastbook.log" || { echo "the app did not open its own data folder" >&2; exit 1; }
if grep -q 'Traceback' "$DATA/derived/logs/lastbook.log"; then echo "an error in the log" >&2; exit 1; fi
echo "first start OK: $(ls "$DATA/library-data/documents/svesht" | grep -c '\.html$') guides in place"
