#!/bin/bash
# Builds the speech recogniser Свещ packs into its apps for spoken questions (svesht/pipeline/hear.py): whisper.cpp's
# command-line program, as one file with nothing beside it. Run on the system the app is built for:
#   bash svesht/packaging/build_hear.sh <out folder>      -> <out>/svesht-hear(.exe), <out>/LICENSE-whisper.cpp.txt
# Then build the app with SVESHT_HEAR=<out folder>; without it the app is built with no recogniser, as before.
#
# The source is whisper.cpp (MIT, © The ggml authors) at one release, fetched from its own repository and refused unless the
# commit is the one named here. Needs git, cmake and the system's compiler. No model is fetched or packed: the model is an
# add-on a person puts in (svesht/pipeline/add_voice.py).
#   - One file: static libraries, no OpenMP (it would need a runtime library beside the program), no SDL, no curl.
#   - Not tuned to the build machine (GGML_NATIVE=OFF): on Windows it uses what a 2013 or later processor has (AVX2),
#     not what GitHub's machine happens to have.
#   - Mac: Apple Silicon, macOS 14 or later as the app, Metal with its shader library inside the file.
#   - Windows: the C runtime is linked in, so the program does not depend on a Visual C++ package being installed.
set -euo pipefail
TAG=v1.9.6
COMMIT=96ec4d9823e9d0211944172da35f9f29134af990
OUT="${1:?usage: build_hear.sh <out folder>}"
mkdir -p "$OUT"
OUT="$(cd "$OUT" && pwd -P)"
SRC="$OUT/src"
rm -rf "$SRC" "$OUT/build"
git clone --quiet --depth 1 --branch "$TAG" https://github.com/ggml-org/whisper.cpp "$SRC"
got="$(git -C "$SRC" rev-parse HEAD)"
if [ "$got" != "$COMMIT" ]; then
  echo "whisper.cpp $TAG is commit $got, not the expected $COMMIT" >&2
  exit 1
fi
COMMON=(-DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DGGML_NATIVE=OFF -DGGML_OPENMP=OFF
        -DWHISPER_BUILD_TESTS=OFF -DWHISPER_BUILD_SERVER=OFF -DWHISPER_SDL2=OFF -DWHISPER_CURL=OFF)
case "$(uname -s)" in
  Darwin)
    cmake -S "$SRC" -B "$OUT/build" "${COMMON[@]}" -DCMAKE_OSX_ARCHITECTURES=arm64 -DCMAKE_OSX_DEPLOYMENT_TARGET=14.0 -DGGML_METAL=ON -DGGML_METAL_EMBED_LIBRARY=ON
    cmake --build "$OUT/build" --target whisper-cli -j 4
    cp "$OUT/build/bin/whisper-cli" "$OUT/svesht-hear"
    otool -L "$OUT/svesht-hear" | tail -n +2 | awk '{print $1}' | grep -v -e '^/System/Library/' -e '^/usr/lib/' && { echo "the program needs a library that is not part of macOS" >&2; exit 1; } || true
    ;;
  MINGW*|MSYS*|CYGWIN*)
    cmake -S "$SRC" -B "$OUT/build" "${COMMON[@]}" -A x64 -DCMAKE_POLICY_DEFAULT_CMP0091=NEW -DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreaded
    cmake --build "$OUT/build" --config Release --target whisper-cli -j 4
    cp "$OUT/build/bin/Release/whisper-cli.exe" "$OUT/svesht-hear.exe"
    ;;
  *)   # Linux: for trying the script; no Linux app is built yet
    cmake -S "$SRC" -B "$OUT/build" "${COMMON[@]}"
    cmake --build "$OUT/build" --target whisper-cli -j 4
    cp "$OUT/build/bin/whisper-cli" "$OUT/svesht-hear"
    ;;
esac
cp "$SRC/LICENSE" "$OUT/LICENSE-whisper.cpp.txt"
HEAR="$OUT/svesht-hear"; [ -f "$HEAR" ] || HEAR="$OUT/svesht-hear.exe"
# It starts, and it knows the options hear.py passes: a release that renamed one would fail here, not on a person's computer
"$HEAR" --help 2>&1 | tee "$OUT/help.txt" >/dev/null || true
for opt in '--model' '--language' '--no-timestamps' '--no-prints' '--suppress-nst' '--prompt' '--file'; do
  grep -q -e "$opt" "$OUT/help.txt" || { echo "the recogniser does not know $opt" >&2; exit 1; }
done
# It hears: the project's own sample, read with a model that is in no app (the smallest one, fetched for this check only).
# A failed download does not fail the build; a wrong transcript does.
if curl -fsSL --retry 2 -m 300 -o "$OUT/ggml-tiny.bin" https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-tiny.bin; then
  heard="$("$HEAR" -m "$OUT/ggml-tiny.bin" -l en -nt -np -sns -ng --prompt 'A speech.' -f "$SRC/samples/jfk.wav")"
  echo "heard: $heard"
  echo "$heard" | grep -qi 'ask not what your country can do for you' || { echo "the recogniser did not write the sample's words" >&2; exit 1; }
  rm -f "$OUT/ggml-tiny.bin"
else
  echo "the check model could not be fetched: the hearing check was skipped"
fi
rm -rf "$SRC" "$OUT/build" "$OUT/help.txt"
ls -l "$HEAR"
echo "Built: $HEAR"
