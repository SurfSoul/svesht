#!/usr/bin/env bash
# Try a local model on the test questions, on a person's own computer (Mac or Linux), before it is offered to anyone.
#
#     bash svesht/eval/model_trial.sh                       # Gemma 4 E4B, then E2B (4-bit; downloads 5,0 GB and 3,1 GB)
#     bash svesht/eval/model_trial.sh unsloth/gemma-4-E2B-it-GGUF:Q4_K_M
#
# For each model: llama.cpp's llama-server fetches the file from Hugging Face (its own cache, kept for the next run),
# serves it on this computer only (127.0.0.1), run_model_eval.py asks the questions through Chat itself, and the server
# is stopped. Results go to $SVESHT_TRIAL (default ~/svesht-model-trial): one .json per model, the server's log, and
# summary.txt. Nothing is uploaded. This is a developer's test: the app itself never runs it.
#
# Needs: llama.cpp (Mac: brew install llama.cpp) and Python 3.11 or newer. The Python packages the engine needs are
# installed into a private folder under $SVESHT_TRIAL, not into the system.
set -u
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
OUT="${SVESHT_TRIAL:-$HOME/svesht-model-trial}"
PORT="${SVESHT_TRIAL_PORT:-8091}"
LISTS="${SVESHT_TRIAL_LISTS:-questions must_refuse}"
if [ "$#" -gt 0 ]; then MODELS=("$@"); else MODELS=("unsloth/gemma-4-E4B-it-GGUF:Q4_K_M" "unsloth/gemma-4-E2B-it-GGUF:Q4_K_M"); fi
mkdir -p "$OUT"
say() { printf '\n== %s\n' "$*"; }

command -v llama-server >/dev/null || { echo "llama-server is not installed. On a Mac: brew install llama.cpp"; exit 1; }
PY=""
for c in "${PYTHON:-}" python3.13 python3.12 python3.11 /usr/local/bin/python3 /opt/homebrew/bin/python3 python3; do
  [ -n "$c" ] && command -v "$c" >/dev/null && "$c" -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null && { PY="$c"; break; }
done
[ -n "$PY" ] || { echo "Python 3.11 or newer was not found. Set PYTHON=/path/to/python3"; exit 1; }

say "Python packages for the engine (private folder $OUT/venv)"
[ -x "$OUT/venv/bin/python" ] || "$PY" -m venv "$OUT/venv" || exit 1
REQ="$ROOT/packaging/requirements_macos.txt"; [ "$(uname)" = Darwin ] || REQ="$ROOT/packaging/linux/requirements_linux.txt"
"$OUT/venv/bin/python" -m pip -q install -r "$REQ" || { echo "The Python packages could not be installed."; exit 1; }
VPY="$OUT/venv/bin/python"

say "Library from the guides in this copy of the code"
rm -rf "$OUT/lib"
"$VPY" "$ROOT/svesht/pipeline/make_library.py" --own "$ROOT/svesht/content/own" --sources "$ROOT/svesht/content/sources.csv" --data "$OUT/lib" | tail -2 || exit 1
LASTBOOK_LIBRARY="$OUT/lib/library-data" "$VPY" "$ROOT/engine/library.py" build >/dev/null || { echo "The search index could not be built."; exit 1; }

SERVER_PID=""
stop_server() { [ -n "$SERVER_PID" ] && kill "$SERVER_PID" 2>/dev/null && wait "$SERVER_PID" 2>/dev/null; SERVER_PID=""; }
trap stop_server EXIT INT TERM

: > "$OUT/summary.txt"
for MODEL in "${MODELS[@]}"; do
  NAME="$(printf '%s' "$MODEL" | tr '/:' '__')"
  LOG="$OUT/$NAME.server.log"
  say "$MODEL: starting (the first time the file is downloaded; this can take a while)"
  UP=""
  # Text only, thinking off (as upstream's own runner uses Gemma 4). An older llama.cpp may not know a flag: then try without.
  for EXTRA in "--no-mmproj --reasoning-budget 0" "--no-mmproj" ""; do
    # shellcheck disable=SC2086
    llama-server -hf "$MODEL" --host 127.0.0.1 --port "$PORT" --ctx-size 16384 --jinja $EXTRA >"$LOG" 2>&1 &
    SERVER_PID=$!
    for _ in $(seq 1 1800); do   # up to an hour: the download counts
      kill -0 "$SERVER_PID" 2>/dev/null || break
      if curl -s -m 2 "http://127.0.0.1:$PORT/health" 2>/dev/null | grep -q '"ok"'; then UP=1; break; fi
      sleep 2
    done
    [ -n "$UP" ] && { echo "server flags: $EXTRA" >>"$LOG"; break; }
    stop_server
  done
  if [ -z "$UP" ]; then
    echo "$MODEL: the model server did not start. Last lines of $LOG:" | tee -a "$OUT/summary.txt"; tail -5 "$LOG" | tee -a "$OUT/summary.txt"
    continue
  fi
  say "$MODEL: asking the questions"
  # shellcheck disable=SC2086
  "$VPY" "$ROOT/svesht/eval/run_model_eval.py" --data "$OUT/lib" --base "http://127.0.0.1:$PORT" --lists $LISTS \
      ${SVESHT_TRIAL_LIMIT:+--limit $SVESHT_TRIAL_LIMIT} --label "$MODEL" --out "$OUT/$NAME.json" | tee "$OUT/$NAME.run.txt"
  RSS_KB="$(ps -o rss= -p "$SERVER_PID" 2>/dev/null | tr -d ' ')"
  {
    echo "### $MODEL"
    echo "server memory at the end (ps rss): $(( ${RSS_KB:-0} / 1024 )) MB"
    sed -n '/^{/,$p' "$OUT/$NAME.run.txt"
  } >>"$OUT/summary.txt"
  stop_server
done

{ echo "machine: $(uname -sm), $(sysctl -n hw.memsize 2>/dev/null || grep MemTotal /proc/meminfo)"; llama-server --version 2>&1 | head -2; } >>"$OUT/summary.txt"
say "Done. Results are in $OUT (summary.txt and one .json per model)."
