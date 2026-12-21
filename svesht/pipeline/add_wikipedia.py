#!/usr/bin/env python3
"""Put an offline copy of the Bulgarian Wikipedia into Свещ's library.

  python3 svesht/pipeline/add_wikipedia.py ~/Downloads/wikipedia_bg_all_nopic_2026-10.zim --data ~/SveshtData

Input: a ZIM file of bg.wikipedia.org made by Kiwix (openZIM), fetched by a person from
download.kiwix.org/zim/wikipedia/; this script never touches the network. It checks that the file is what its name
says, copies it to <data>/library-data/collections/ and prints its SHA-256, to compare with the one Kiwix publishes
beside the file (the same address with .sha256 at the end). The app finds the file by itself at its next start: the
Уикипедия row appears in the sidebar (web/svesht.js), and search shows its articles under the guides.

The file is used as it is, unchanged. Wikipedia's text is CC BY-SA 4.0 (svesht/content/sources.csv, `wikipedia-bg`);
the app's Уикипедия and About pages carry the licence and the authorship line.

Which file (sizes of the October 2026 copies):
  wikipedia_bg_all_maxi   4,6 GB  every article, with pictures
  wikipedia_bg_all_nopic  1,6 GB  every article, no pictures (suggested)
  wikipedia_bg_all_mini   0,6 GB  the opening of every article
  wikipedia_bg_top_*      0,1 to 1,4 GB  a selection of the most-read articles

Standard library only.
"""
import argparse
import hashlib
import os
import re
import shutil
import sys
from pathlib import Path

NAME = re.compile(r"^wikipedia_bg_(all|top)_(maxi|nopic|mini)_(20\d\d)-(0[1-9]|1[0-2])\.zim$")
MAGIC = b"ZIM\x04"            # the first four bytes of every ZIM file (openZIM file format, header magic number 72173914)
SMALLEST = 50 * 1024 * 1024   # the smallest Bulgarian copy Kiwix publishes is over 100 MB: less than this is a cut download
SPARE = 1024 ** 3             # disk space left free after the copy
CHUNK = 8 * 1024 * 1024


class Refused(Exception):
    """The file is not added; the message says why, for a person."""


def check_name(path):
    """The parts of a Kiwix file name, or Refused. The app's Уикипедия page reads the kind and the date from the name."""
    m = NAME.match(Path(path).name)
    if not m:
        raise Refused(f"{Path(path).name}: the name must be Kiwix's own, such as wikipedia_bg_all_maxi_2026-10.zim "
                      "(Bulgarian Wikipedia only; do not rename the file)")
    return {"selection": m.group(1), "kind": m.group(2), "date": f"{m.group(3)}-{m.group(4)}"}


def check_file(path, smallest=SMALLEST):
    """Refused unless the file is there, starts as a ZIM file does and is not obviously a cut download."""
    path = Path(path)
    if not path.is_file():
        raise Refused(f"{path}: no such file")
    with open(path, "rb") as f:
        head = f.read(len(MAGIC))
    if head != MAGIC:
        raise Refused(f"{path.name}: not a ZIM file (a web page saved under this name, or a download that did not finish)")
    size = path.stat().st_size
    if size < smallest:
        raise Refused(f"{path.name}: only {size:,} bytes; the download did not finish")
    return size


def sha256_of(path, progress=None):
    h, done = hashlib.sha256(), 0
    with open(path, "rb") as f:
        while True:
            block = f.read(CHUNK)
            if not block:
                break
            h.update(block)
            done += len(block)
            if progress:
                progress(done)
    return h.hexdigest()


def older_copies(folder, keep):
    """Other Bulgarian Wikipedia files already in collections/: two of them would both show in the app."""
    return sorted(p for p in Path(folder).glob("wikipedia_bg_*.zim") if p.name != keep and p.is_file())


def add(source, data, expect=None, replace=False, smallest=SMALLEST, say=print):
    """Check `source` and copy it into <data>/library-data/collections/. Returns (target path, sha256)."""
    source = Path(source).expanduser()
    check_name(source)
    size = check_file(source, smallest)
    folder = Path(data).expanduser() / "library-data" / "collections"
    if not folder.parent.is_dir():
        raise Refused(f"{folder.parent}: no library there; build it first with svesht/pipeline/make_library.py")
    target = folder / source.name
    old = older_copies(folder, source.name) if folder.is_dir() else []
    if old and not replace:
        raise Refused("already in the library: " + ", ".join(p.name for p in old)
                      + ". Add --replace to put the new file in its place.")
    digest = sha256_of(source)
    if expect and digest != expect.strip().lower():
        raise Refused(f"{source.name}: SHA-256 is {digest}, expected {expect.strip().lower()}; download the file again")
    folder.mkdir(exist_ok=True)
    if target.is_file() and target.stat().st_size == size and sha256_of(target) == digest:
        say(f"{target.name} is already in the library, the same file.")
    else:
        free = shutil.disk_usage(folder).free
        if free < size + SPARE:
            raise Refused(f"not enough disk space: the file is {size / 1e9:.1f} GB and {free / 1e9:.1f} GB are free "
                          f"on the disk of {folder}")
        part = target.with_name(target.name + ".part")   # a copy that stops halfway never looks like a library file
        try:
            shutil.copyfile(source, part)
            if sha256_of(part) != digest:
                raise Refused(f"{target.name}: the copy differs from the file; check the disk and run this again")
            os.replace(part, target)
        finally:
            if part.exists():
                part.unlink()
        say(f"Copied to {target}")
    for p in old:   # only after the new file is in place
        p.unlink()
        say(f"Removed the older copy {p.name}")
    return target, digest


def main(argv=None):
    ap = argparse.ArgumentParser(description="Put a Bulgarian Wikipedia ZIM file into Свещ's library (no network).")
    ap.add_argument("zim", help="the downloaded file, such as wikipedia_bg_all_maxi_2026-10.zim")
    ap.add_argument("--data", required=True, help="the data folder that holds library-data/ (such as ~/SveshtData)")
    ap.add_argument("--sha256", help="the SHA-256 Kiwix publishes for the file; the file is refused if it differs")
    ap.add_argument("--replace", action="store_true", help="remove an older Bulgarian Wikipedia file already in the library")
    args = ap.parse_args(argv)
    try:
        target, digest = add(args.zim, args.data, expect=args.sha256, replace=args.replace)
    except Refused as e:
        print(f"Not added. {e}", file=sys.stderr)
        return 1
    print(f"SHA-256: {digest}")
    if not args.sha256:
        print("Compare it with the one Kiwix publishes: the file's download address with .sha256 at the end.")
    print("Start Свещ again: Уикипедия is in the sidebar. The downloaded file is no longer needed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
