#!/usr/bin/env python3
"""Put a speech recognition model into Свещ's data folder, so questions can be spoken (svesht/pipeline/hear.py).

  python3 svesht/pipeline/add_voice.py ~/Downloads/ggml-large-v3-turbo-q5_0.bin --data ~/SveshtData

Input: a whisper.cpp model file (`ggml-*.bin`), fetched by a person from the whisper.cpp project's model page,
huggingface.co/ggerganov/whisper.cpp; this script never touches the network. It checks that the file is a whisper.cpp
model of a size worth using for Bulgarian, copies it to <data>/models/ and prints its SHA-256, to compare with the one
shown on the model's page. The app finds the file by itself at its next start and shows the microphone in Chat and in
the search box, if the recogniser program is there too (see hear.py).

Which file:
  ggml-large-v3-turbo-q5_0.bin   547 MB   suggested
  ggml-large-v3-turbo.bin        1,5 GB   the same model, not compressed
  ggml-medium*.bin               1,5 GB   older, weaker on Bulgarian
The tiny, base and small models are refused: on Bulgarian the small one gets close to half the words wrong.

The models are OpenAI's Whisper, MIT licence; whisper.cpp is MIT (svesht/docs/LICENSING.md).

Standard library only.
"""
import argparse
import hashlib
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hear  # noqa: E402

MAGIC = (b'lmgg', b'ggml')     # whisper.cpp's file mark, 0x67676d6c, as either byte order writes it
MIN_SIZE = 400 * 2**20         # the smallest allowed model is over 500 MB; a smaller file is cut short or is not one


def check(src):
    """None when the file can be used, or the reason it cannot."""
    if not src.is_file():
        return f'no such file: {src}'
    if not hear.ALLOWED.match(src.name):
        return f'{src.name}: not a medium or large whisper.cpp model (the name should be like {hear.MODELS[0]})'
    with open(src, 'rb') as f:
        if f.read(4) not in MAGIC:
            return f'{src.name}: this is not a whisper.cpp model file'
    if src.stat().st_size < MIN_SIZE:
        return f'{src.name}: {src.stat().st_size / 2**20:.0f} MB is too small for this model; the download may be cut short'
    return None


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(2**20), b''):
            h.update(block)
    return h.hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser(description='Put a speech recognition model into the data folder.')
    ap.add_argument('model', type=Path, help='a whisper.cpp ggml-*.bin file')
    ap.add_argument('--data', type=Path, required=True, help='the data folder the app opens (holds library-data/)')
    ap.add_argument('--sha256', help='the SHA-256 shown on the model page; the copy is refused if it differs')
    a = ap.parse_args(argv)
    why = check(a.model)
    if why:
        print(why, file=sys.stderr)
        return 1
    if not (a.data / 'library-data').is_dir():
        print(f'{a.data} is not a data folder (no library-data/ in it)', file=sys.stderr)
        return 1
    digest = sha256(a.model)
    if a.sha256 and a.sha256.strip().lower() != digest:
        print(f'SHA-256 differs: the file has {digest}', file=sys.stderr)
        return 1
    dest = a.data / 'models' / a.model.name
    dest.parent.mkdir(exist_ok=True)
    part = dest.with_name(dest.name + '.part')
    shutil.copyfile(a.model, part)
    part.replace(dest)
    print(f'{dest}  {dest.stat().st_size / 2**20:.0f} MB')
    print(f'SHA-256 {digest}' + ('' if a.sha256 else '  (compare it with the one on the model page)'))
    print('recogniser program: ' + (str(hear.runner()) if hear.runner() else 'not found; see svesht/pipeline/hear.py'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
