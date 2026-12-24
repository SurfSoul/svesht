#!/usr/bin/env python3
"""Свещ's step-by-step pictures, put into a guide's page beside the line each one shows.

svesht/content/pictures/pictures.json pairs a picture with one line of a guide, word for word:

    {"own-earthquake": [{"picture": "cover-head-neck", "line": "Покрийте главата и врата си с ръце."}]}

The picture goes right under that list item (or paragraph). A line that is no longer in the guide stops the build, so a
picture can never stay behind under a text that changed. The pictures are inline SVG with no text in them and no colour
of their own (svesht/content/pictures/draw.py draws them); CSS below colours them for the screen and for a black-and-white
printout. Nothing is loaded from anywhere, and what search and Chat read from a page stays the same, because a picture adds
no words: its label for screen readers is the guide's own line.

Standard library only.
"""
import html
import json
import os
import re

FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "content", "pictures")

# One look for the app's pages and the site: light figures on pine green, yellow for shaking and sound, mint arrows, a
# coral circle with a cross for "do not". On paper everything is black on white and the cross and arrows still say it.
CSS = (
    ".pic{margin:.6rem 0 1rem;max-width:26rem}"
    ".pic svg{display:block;width:100%;height:auto;background:#0B3C43;border:1.5px solid #2F7078;border-radius:1rem}"
    ".pic svg *{fill:none;stroke-linecap:round;stroke-linejoin:round}"
    ".pic .c{stroke:#0B3C43}.pic .cf{fill:#0B3C43}.pic .f{stroke:#ECFAF7}.pic .ff{fill:#ECFAF7}"
    ".pic .l{stroke:#8FC2BE;stroke-width:5}.pic .k{stroke-width:8}.pic .t{stroke:#8FC2BE;stroke-width:3}"
    ".pic .pp{stroke:#8FC2BE;stroke-width:22;stroke-linecap:butt}"
    ".pic .o{stroke:#8FC2BE;stroke-width:5;fill:#165861}.pic .of{fill:#8FC2BE}.pic .sc{fill:#062B30;stroke:#8FC2BE;stroke-width:3}"
    ".pic .h{stroke:#FFD75E;stroke-width:5}.pic .hf{fill:#FFD75E}.pic .dg{stroke:#FFD75E}"
    ".pic .a{stroke:#3DDBB4;stroke-width:5}.pic .af{fill:#3DDBB4}"
    ".pic .nb{fill:#FF5A3C;stroke:#0B3C43;stroke-width:4}.pic .nx{stroke:#062B30;stroke-width:7}"
    ".pic .cl{fill:#FFD75E;stroke:#0B3C43;stroke-width:5}.pic .cn{stroke:#062B30;stroke-width:3.5}"
    ".pic .fl{stroke:#0B3C43;stroke-width:3.5}.pic .e{fill:#0B3C43}.pic .d{fill:#8FC2BE;opacity:.7}"
    ".pic .fr{fill:#FF5A3C;stroke:#0B3C43;stroke-width:3}.pic .fi{fill:#FFD75E}"
    ".pic .sm{fill:#5E8F92}.pic .w{stroke:#3DDBB4;stroke-width:5}.pic .wf{fill:#3DDBB4}"
    ".pic .wa{fill:#14606A;stroke:#3DDBB4;stroke-width:5}.pic .tw{stroke:#FFD75E;stroke-width:22}.pic .tp{stroke:#FFD75E;stroke-width:9;stroke-dasharray:22 6;stroke-linecap:butt}"
    ".pic .gk{fill:#178A6C;stroke:#8FC2BE;stroke-width:5}.pic .gx{stroke:#fff;stroke-width:10;stroke-linecap:butt}.pic .dl{stroke:#3DDBB4;stroke-width:5;stroke-dasharray:2 12}"
    "@media print{"
    ".pic svg{background:#fff;border-color:#000}"
    ".pic .c{stroke:#fff}.pic .cf{fill:#fff}.pic .f{stroke:#000}.pic .ff{fill:#000}"
    ".pic .l,.pic .t,.pic .pp,.pic .h,.pic .w,.pic .dg{stroke:#000}.pic .o{stroke:#000;fill:#fff}.pic .of,.pic .hf,.pic .wf{fill:#000}"
    ".pic .sc{fill:#fff;stroke:#000}"
    ".pic .a{stroke:#000;stroke-dasharray:2 11}.pic .af{fill:#000}"
    ".pic .nb{fill:#fff;stroke:#000;stroke-width:5}.pic .nx{stroke:#000}"
    ".pic .cl{fill:#fff;stroke:#000}.pic .cn{stroke:#000}.pic .fl{stroke:#fff}.pic .e{fill:#fff}.pic .d{fill:#000;opacity:1}"
    ".pic .fr{fill:#fff;stroke:#000;stroke-width:5}.pic .fi{fill:#000}.pic .sm{fill:#999}"
    ".pic .wa{fill:#fff;stroke:#000}.pic .tw,.pic .tp,.pic .gx,.pic .dl{stroke:#000}.pic .gk{fill:#fff;stroke:#000}"
    "}"
)


def load(folder=FOLDER):
    """{guide id: [(line, svg body)]} from pictures.json and the .svg files. A missing file or a picture with text stops."""
    path = os.path.join(folder, "pictures.json")
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        pairs = json.load(f)
    out = {}
    for guide, items in pairs.items():
        seen = set()
        for item in items:
            name, line = item["picture"], item["line"].strip()
            if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name):
                raise SystemExit(f"pictures.json: {name!r} is not a picture name")
            if line in seen:
                raise SystemExit(f"pictures.json: {guide} has two pictures for the line {line!r}")
            seen.add(line)
            with open(os.path.join(folder, name + ".svg"), encoding="utf-8") as f:
                svg = f.read().strip()
            m = re.fullmatch(r'<svg xmlns="http://www\.w3\.org/2000/svg" viewBox="0 0 400 300" aria-hidden="true">(.*)</svg>', svg, re.S)
            if not m:
                raise SystemExit(f"{name}.svg: not a picture written by draw.py")
            body = m.group(1)
            # shapes and classes only: no words (search and Chat must read the same page), nothing that loads or runs
            if re.search(r">[^<]*[^<\s][^<]*<", body) or re.search(r"(?i)<(?!/?(?:path|circle|rect|polyline|g)\b)|href|url\(|style=|\bon\w+=", body):
                raise SystemExit(f"{name}.svg: a picture holds only path, circle, rect, polyline and g, with no text and no links")
            out.setdefault(guide, []).append((line, body))
    return out


def add(page_html, guide, inline, pictures=None):
    """page_html with the guide's pictures put under their lines. inline is the Markdown-to-HTML function for one line
    (make_library.inline), so a line is found exactly as the page writes it. Returns (html, the lines it placed)."""
    pictures = load() if pictures is None else pictures
    placed = []
    for line, body in pictures.get(guide, []):
        text = inline(line)
        figure = (f'<figure class="pic"><svg viewBox="0 0 400 300" role="img" aria-label="{html.escape("Рисунка: " + line, quote=True)}">'
                  f"{body}</svg></figure>")
        for before in (f"<li>{text}", f"<p>{text}</p>"):
            at = page_html.find(before)
            if at >= 0:
                end = at + len(before)
                if before.startswith("<li>") and not page_html.startswith(("</li>", "<ul>", "<ol>"), end):
                    continue                         # the line is only the start of a longer item: not this picture's line
                page_html = page_html[:end] + figure + page_html[end:]
                placed.append(line)
                break
    return page_html, placed


def check_all_placed(guide, placed_lines, pictures=None):
    """Stops the build when a picture's line is not in the guide any more."""
    pictures = load() if pictures is None else pictures
    missing = [line for line, _ in pictures.get(guide, []) if line not in placed_lines]
    if missing:
        raise SystemExit(f"{guide}: pictures.json names lines that are not in the guide (a picture must stand under its own line): " + " | ".join(missing))
