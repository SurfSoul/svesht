#!/usr/bin/env python3
"""Свещ's app icon, from the pixel star in web/svesht-icon.svg on a pine-green tile:

    python3 svesht/packaging/make_icons.py      (needs Pillow; the builds do not run this, the files are committed)

  svesht/packaging/icon/svesht-1024.png   the Mac master: Apple's grid, an 824 px tile at 100,100 of 1024, transparent outside
  svesht/packaging/icon/Svesht.icns       Mac app (svesht_macos.spec)
  svesht/packaging/icon/Svesht.ico        Windows: the program, the installer, shortcuts (the tile edge to edge)

The star is a grid of 3 px squares, so it is drawn as whole squares at every size: no blur at 16 px.
"""
import re
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / 'icon'
PINE = (6, 43, 48, 255)     # #062B30, the page background (web/svesht.css)
RECT = re.compile(r'<rect x="(\d+)" y="(\d+)" width="(\d+)" height="(\d+)" fill="(#[0-9A-Fa-f]{6})"')


def star():
    svg = (ROOT / 'web' / 'svesht-icon.svg').read_text(encoding='utf-8')
    side = int(re.search(r'viewBox="0 0 (\d+) ', svg).group(1))
    return side, [(int(x), int(y), int(w), int(h), fill) for x, y, w, h, fill in RECT.findall(svg)]


def tile(size, margin, radius):
    """A `size` px image: the pine tile inset by `margin` (a share of size) with rounded corners, the star at 62% of the tile."""
    big = size * 4      # drawn large and reduced, for smooth corners; the star's squares land on whole pixels after
    img = Image.new('RGBA', (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    m = round(big * margin)
    d.rounded_rectangle((m, m, big - m - 1, big - m - 1), radius=round((big - 2 * m) * radius), fill=PINE)
    img = img.resize((size, size), Image.LANCZOS)
    side, rects = star()
    inner = size - 2 * round(size * margin)
    unit = max(1, round(inner * 0.62 / side))            # one SVG unit in whole pixels
    off = (size - unit * side) // 2
    d = ImageDraw.Draw(img)
    for x, y, w, h, fill in rects:
        d.rectangle((off + x * unit, off + y * unit, off + (x + w) * unit - 1, off + (y + h) * unit - 1), fill=fill)
    return img


def main():
    OUT.mkdir(exist_ok=True)
    mac = tile(1024, 100 / 1024, 0.225)
    mac.save(OUT / 'svesht-1024.png')
    mac.save(OUT / 'Svesht.icns', sizes=[(s, s) for s in (16, 32, 64, 128, 256, 512, 1024)])
    sizes = (16, 20, 24, 32, 40, 48, 64, 128, 256)
    frames = [tile(s, 0.02, 0.2) for s in sizes]
    frames[-1].save(OUT / 'Svesht.ico', sizes=[(s, s) for s in sizes], append_images=frames[:-1])
    print('wrote', ', '.join(p.name for p in sorted(OUT.iterdir())))


if __name__ == '__main__':
    main()
