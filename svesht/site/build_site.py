#!/usr/bin/env python3
"""Build Свещ's website and its offline copy: the browser edition, which needs no install, no model and no network.

    python3 svesht/site/build_site.py                 a preview, for review: every page says it is one
    python3 svesht/site/build_site.py --public        a release: only guides cleared in public-guides.txt

Writes, under --out (default build/site, which git ignores):

    online/                        the website: index.html, biblioteka/, izvori.html, en.html, assets/
    online/svesht-<version>.zip    the same site as an offline copy ("download this site"): unzip, open index.html
    online/SHA256SUMS.txt          the zip's checksum
    offline/svesht-<version>/      what the zip holds, for looking at before it ships

The guides are Свещ's own (svesht/content/own). The rules are make_library.py's, through its own functions: a guide
builds only when its register row is approved and every number stands in a verified claim, a page that shows 911 stops
the build, and every page carries the not-reviewed notice and its sources. A release adds one more gate: the guide's id
must be listed in public-guides.txt, which only the owner extends (D12: nothing unreviewed is published by accident).

Only the standard library is used. Pages link to each other relatively, so the site opens from a folder or a USB stick.
"""
import argparse
import hashlib
import html
import json
import os
import re
import shutil
import sys
import zipfile
from pathlib import Path
from string import Template

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "svesht" / "pipeline"))
import make_library as ml   # noqa: E402  the Markdown converter, the register and the claims check
import quote                # noqa: E402  stop words, endings, word groups, emergencies: search here matches Chat's quotes
import pictures             # noqa: E402  the step-by-step drawings, put under their own lines as in the app

SRC = HERE / "src"
PLACEHOLDER = re.compile(r"\[[А-ЯA-Z]{3,}\]")   # [ИМЕЙЛ], [РАЗМЕР]: copy still to be filled in; a release refuses them
ZIP_TIME = (2027, 1, 1, 0, 0, 0)                 # fixed, so the same sources give the same zip and the same checksum
COLOURS = {"coral": "#FF5A3C", "yellow": "#FFD75E", "mint": "#3DDBB4", "lilac": "#B9A5FF"}

# The eight-point shevitsa star of the design, on a 15 by 15 grid: an outer ring, an inner ring and a centre.
OUTER = [(x, y) for y in range(15) for x in range(15) if abs(x - 7) + abs(y - 7) == 7]
INNER = [(x, y) for y in range(15) for x in range(15) if abs(x - 7) + abs(y - 7) == 3]
ACCENT = [(6, 2), (7, 2), (8, 2), (6, 12), (7, 12), (8, 12), (2, 6), (2, 7), (2, 8), (12, 6), (12, 7), (12, 8)]


def star(size, colour=None):
    """The star as inline SVG. One colour for the cards; the logo's four colours when none is given."""
    cell = size / 15

    def rects(points, fill):
        return "".join(f'<rect x="{x * cell:g}" y="{y * cell:g}" width="{cell:g}" height="{cell:g}" fill="{fill}"/>' for x, y in points)
    if colour:
        body = rects(OUTER + INNER + [(7, 7)], colour)
    else:
        body = (rects(OUTER, COLOURS["coral"]) + rects(ACCENT, COLOURS["yellow"]) + rects(INNER, COLOURS["mint"])
                + rects([(7, 7)], COLOURS["lilac"]))
    return f'<svg aria-hidden="true" width="{size}" height="{size}" viewBox="0 0 {size} {size}">{body}</svg>'


def esc(text):
    return html.escape(text, quote=True)


def plain(md):
    """A section's Markdown as the lines search quotes: one per paragraph, list item or table row, without the marks."""
    lines = []
    for line in md.splitlines():
        s = line.strip()
        if not s or s.startswith("#") or re.fullmatch(r"\|?[\s:|-]+\|[\s:|-]*", s):
            continue
        s = re.sub(r"^>\s?", "", s)
        s = re.sub(r"^([-*+]|\d+[.)])\s+", "", s)
        if s.startswith("|"):
            s = " · ".join(c.strip() for c in s.strip("|").split("|") if c.strip())
        s = re.sub(r"\[([^\]]+)\]\([^)\s]+\)", r"\1", s)
        s = re.sub(r"\*\*([^*]+)\*\*", r"\1", s)
        s = re.sub(r"(?<![*\w])\*([^*\s][^*]*)\*(?!\w)", r"\1", s)
        if s:
            lines.append(s)
    return lines


def load_guides(public, contact):
    """Every own guide that may be shown: (id, title, html, toc, search sections, sources, reviewed)."""
    sources = ml.load_sources(str(ROOT / "svesht" / "content" / "sources.csv"))
    listed = lambda name: {l.strip() for l in (HERE / name).read_text(encoding="utf-8").splitlines()
                           if l.strip() and not l.startswith("#")}
    # two lists, both the owner's (D22): readable on the website and in the download, or in the download only
    cleared, download = listed("public-guides.txt"), listed("download-guides.txt")
    if cleared & download:
        sys.exit("listed in both public-guides.txt and download-guides.txt: " + ", ".join(sorted(cleared & download)))
    own = ROOT / "svesht" / "content" / "own"
    guides = []
    for path in sorted(own.glob("*.md")):
        if path.name == "README.md":
            continue
        meta, body = ml.front_matter(path.read_text(encoding="utf-8"))
        gid = meta.get("source_id") or path.stem
        row = sources.get(gid)
        if not row:
            sys.exit(f"{path.name}: source_id {gid!r} is not in the source register")
        if row.get("status", "").strip().lower() != "approved":
            print(f"left out: {gid} (status {row.get('status')!r})")
            continue
        if public and gid not in cleared | download:
            print(f"left out of the release: {gid} (not in public-guides.txt or download-guides.txt)")
            continue
        claims = ml.load_claims(str(own / (path.stem + ".claims.csv")))
        problem = ml.check_own(path.name, body, claims)
        if problem:
            sys.exit(problem)
        reviewed = meta.get("reviewed_by", "").strip()
        extra = meta.get("notice", "").strip()
        # the notice's last paragraph invites reports to the contact address; with none set, the invitation is left out
        notice = ml.own_notice(f"Проверен от специалист ({reviewed})." if reviewed else "Не е проверен от специалист.", extra, contact)
        heading = re.search(r"^#\s+(.+)$", body, re.MULTILINE)
        title = row.get("title_bg") or (heading.group(1).strip() if heading else gid)
        body = re.sub(r"^#\s+.+\n", "", body.lstrip(), count=1)   # the page template writes the title once, above the notice

        # sections at the second-level headings; each gets an anchor that the contents list and search results link to
        parts, cur, head = [], [], ""
        for line in body.splitlines():
            m = re.match(r"^##\s+(.+)$", line)
            if m:
                parts.append((head, "\n".join(cur)))
                cur, head = [], m.group(1).strip()
            else:
                cur.append(line)
        parts.append((head, "\n".join(cur)))
        out, toc, index = [], [], []
        for n, (head, md) in enumerate(parts):
            if head:
                out.append(f'<h2 id="s{n}">{ml.inline(head)}</h2>')
                toc.append((f"s{n}", head))
            out.append(ml.markdown_to_html(md))
            lines = plain(md)
            if lines:
                index.append({"g": title, "h": head, "u": f"{gid}.html" + (f"#s{n}" if head else ""), "x": lines})
        page = "\n".join(out).replace("<table>", '<div class="tbl"><table>').replace("</table>", "</table></div>")
        if ml.EMERGENCY_911.search(re.sub(r"<[^>]+>", " ", page)):   # 112 is the only number readers see
            sys.exit(f"{gid}: the guide shows 911; write 112")
        page, placed = pictures.add(page, gid, ml.inline)   # drawings add no words: the search index above is the text alone
        pictures.check_all_placed(gid, placed)
        cited = {"verified": [], "international": [], "unofficial": []}   # as make_library.py's footer: Bulgarian sources first
        for c in claims:
            key = (c.get("source_title") or "", c.get("source_url") or "", c.get("source_publisher") or "")
            group = cited.get((c.get("status") or "").strip().lower())
            if key[0] and group is not None and key not in group:
                group.append(key)
        intro = next((l for l in plain(parts[0][1])), "")
        guides.append({"id": gid, "title": title, "html": page, "notice": ml.markdown_to_html(notice), "toc": toc, "index": index, "cited": cited,
                       "reviewed": reviewed, "written_on": meta.get("written_on", ""), "intro": intro, "sections": len(toc),
                       "download_only": gid in download})
    return guides


FILM_ID = re.compile(r"[A-Za-z0-9_-]{11}")


def load_films():
    """Films of Bulgarian institutions that the website links to, from films.json: topics, each with its films. They are
    links out to YouTube and nothing more (D38): no player, no thumbnail, nothing fetched, so the address is built here
    from the film's id and nothing else can be put in its place."""
    topics = json.loads((HERE / "films.json").read_text(encoding="utf-8"))
    ids = [f["id"] for t in topics for f in t["films"]]
    bad = sorted(i for i in ids if not FILM_ID.fullmatch(i))
    twice = sorted({i for i in ids if ids.count(i) > 1})
    if bad or twice:
        sys.exit("films.json: " + ("not a film id: " + ", ".join(bad) if bad else "listed twice: " + ", ".join(twice)))
    for t in topics:
        for f in t["films"]:
            if not (f["title"].strip() and f["publisher"].strip() and f["length"].strip()):
                sys.exit(f"films.json: {f['id']} needs a title, a publisher and a length")
    return topics


def load_groups(guides):
    """The library's topics, from groups.json: [(group, its guides in the order listed)]. Every guide shown stands in
    exactly one group, so a new guide cannot ship without a place on the home page and in the library."""
    groups = json.loads((HERE / "groups.json").read_text(encoding="utf-8"))
    by_id = {g["id"]: g for g in guides}
    placed = [gid for group in groups for gid in group["guides"]]
    twice = sorted({gid for gid in placed if placed.count(gid) > 1})
    if twice:
        sys.exit("groups.json: listed in two groups: " + ", ".join(twice))
    lost = sorted(set(by_id) - set(placed))
    if lost:
        sys.exit("groups.json: in no group: " + ", ".join(lost))
    # a guide named in a group but not shown (not approved, or not cleared for this release) is simply absent
    return [(group, [by_id[gid] for gid in group["guides"] if gid in by_id]) for group in groups]


def load_news():
    """news.txt as [(date, text)], newest first as written."""
    out = []
    for line in (HERE / "news.txt").read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            day, _, text = line.partition("|")
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day.strip()) or not text.strip():
                sys.exit(f"news.txt: write a line as YYYY-MM-DD | text, not {line!r}")
            out.append((day.strip(), text.strip()))
    return out


MONTHS = ("януари", "февруари", "март", "април", "май", "юни", "юли", "август", "септември", "октомври", "ноември", "декември")


def date_bg(day):
    y, m, d = (int(x) for x in day.split("-"))
    return f"{d} {MONTHS[m - 1]} {y} г."


def addon_size(n):
    """An add-on's size as the app's „Добавки“ page writes it (`gb` in web/svesht-extras.js), so site and app agree."""
    return (f"{n / 1e9:.1f} GB" if n >= 995e6 else f"{n / 1e9:.2f} GB" if n >= 1e8 else f"{max(1, round(n / 1e6))} MB").replace(".", ",")


def source_links(group):
    return "; ".join((f'<a href="{esc(u)}" rel="noopener">{esc(t)}</a>' if u else esc(t)) + (f" ({esc(p)})" if p else "")
                     for t, u, p in group)


def guide_footer(g):
    return ('<div class="meta"><p>Текст: Свещ (собствен текст), ' + esc(g["written_on"]) + "."
            + ml.OWN_LICENSE_HTML
            + ("<br>Числата и мерките за безопасност са проверени спрямо български източници: " + source_links(g["cited"]["verified"])
               if g["cited"]["verified"] or not g["cited"]["unofficial"] else "")
            + ("<br>Където не намерихме български източник, използвахме: " + source_links(g["cited"]["international"])
               if g["cited"]["international"] else "")
            + ("<br>" + ml.UNOFFICIAL_BG + " " + source_links(g["cited"]["unofficial"]) if g["cited"]["unofficial"] else "")
            + "</p></div>")


# Windows does not know a new publisher yet, signed or not: say what the blue window is and how to check before going on
# Drawings of our own for the two systems: a desktop screen with a window on it, and an open laptop. Not the makers' logos.
OS_ICONS = {
    "windows": '<svg class="os-icon" viewBox="0 0 32 32" width="34" height="34" aria-hidden="true" fill="none" stroke="currentColor" '
               'stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="5" width="26" height="17" rx="2.5"/>'
               '<path d="M3 10h26M12 27h8M16 22v5"/></svg>',
    "mac": '<svg class="os-icon" viewBox="0 0 32 32" width="34" height="34" aria-hidden="true" fill="none" stroke="currentColor" '
           'stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><rect x="6" y="6" width="20" height="14" rx="2.5"/>'
           '<path d="M2.5 25h27l-2.5-5h-22z"/></svg>',
}

# The makers' own marks, plain and in one colour, used when site.json says "os_icons": "logos" (the owner's choice, D39).
# They are trademarks of Microsoft and of Apple; any other value of os_icons brings our drawings above back.
OS_LOGOS = {
    "windows": '<svg class="os-icon" viewBox="0 0 24 24" width="26" height="26" aria-hidden="true" fill="currentColor">'
               '<path d="M1 1h10.5v10.5H1zM12.5 1H23v10.5H12.5zM1 12.5h10.5V23H1zM12.5 12.5H23V23H12.5z"/></svg>',
    "mac": '<svg class="os-icon" viewBox="0 0 24 24" width="26" height="26" aria-hidden="true" fill="currentColor">'
           '<path d="M12.152 6.896c-.948 0-2.415-1.078-3.96-1.04-2.04.027-3.91 1.183-4.961 3.014-2.117 3.675-.546 9.103 1.519 12.09 '
           '1.013 1.454 2.208 3.09 3.792 3.039 1.52-.065 2.09-.987 3.935-.987 1.831 0 2.35.987 3.96.948 1.637-.026 2.676-1.48 '
           '3.676-2.948 1.156-1.688 1.636-3.325 1.662-3.415-.039-.013-3.182-1.221-3.22-4.857-.026-3.04 2.48-4.494 2.597-4.559'
           '-1.429-2.09-3.623-2.324-4.39-2.376-2-.156-3.675 1.09-4.61 1.09zM15.53 3.83c.843-1.012 1.4-2.427 1.245-3.83-1.207.052'
           '-2.662.805-3.532 1.818-.78.896-1.454 2.338-1.273 3.714 1.338.104 2.715-.688 3.559-1.701"/></svg>',
}
# the package that needs no installing: a box, ours
BOX_ICON = ('<svg class="os-icon" viewBox="0 0 24 24" width="26" height="26" aria-hidden="true" fill="none" stroke="currentColor" '
            'stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2.5 3.5 7v10l8.500 4.500 8.500-4.500V7z"/>'
            '<path d="M3.5 7 12 11.500 20.500 7M12 11.500v10"/></svg>')
ARROW = ('<svg viewBox="0 0 24 24" width="26" height="26" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2.4" '
         'stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14M13 6l6 6-6 6"/></svg>')

WINDOWS_WARNING = ("<p>Свещ е нов и Windows още не го познава, затова може да покаже синия прозорец „Windows защити вашия "
                   "компютър“. Изберете „Повече информация“, проверете, че издателят е същият, и натиснете „Изпълни въпреки това“.</p>")


def load_windows(cfg):
    """The Windows installer the site offers: the owner's entry `windows` in site.json, or None while there is none.
    The file itself is on the project's release page; the site only links it and shows its size, checksum and signer."""
    win = cfg.get("windows")
    if not win:
        return None
    for key in ("version", "file", "url", "size", "sha256", "signer"):
        if not win.get(key):
            sys.exit(f"site.json: windows needs {key}")
    if not re.fullmatch(r"[0-9a-f]{64}", win["sha256"]):
        sys.exit("site.json: windows.sha256 must be 64 lower-case hex digits")
    if not re.fullmatch(r"Svesht-\d+\.\d+\.\d+-Setup\.exe", win["file"]) or f"-{win['version']}-" not in win["file"]:
        sys.exit("site.json: windows.file must look like Svesht-<windows.version>-Setup.exe")
    # only the project's own release page: a link elsewhere is how an altered copy would be offered
    if not cfg.get("source_url") or win["url"] != f"{cfg['source_url']}/releases/download/v{win['version']}/{win['file']}":
        sys.exit("site.json: windows.url must be <source_url>/releases/download/v<version>/<file>")
    if not isinstance(win["size"], int):
        sys.exit("site.json: windows.size is the file's size in bytes")
    return win


def verify_body(cfg, offline, zip_name, zip_size, digest):
    """How a reader tells a genuine copy from an altered one. Anyone can change a copy they pass on, zipped or not; what
    they cannot change is the checksum on the official site, nor forge the owner's signature over it."""
    version, site, key = esc(cfg["version"]), cfg.get("site_url", "").strip(), cfg.get("minisign_public_key", "").strip()
    where = f'<a href="{esc(site)}" rel="noopener">{esc(site)}</a>' if site else "официалния сайт на Свещ"
    if offline:   # a copy cannot vouch for itself: whoever changed it could change this page too
        return (f"<p>Това е офлайн копие на Свещ, версия {version}.</p>"
                "<p>Всеки може да промени копие, преди да го даде на друг. Затова истинско е само копието, изтеглено от "
                f"{where}. Ако сте получили Свещ от флашка или от друг сайт и искате да сте сигурни, изтеглете го отново оттам, "
                "когато имате интернет, или сравнете файла по начина, описан на страницата „Проверка на файла“ в сайта.</p>"
                "<p>Свещ никога не иска пари, пароли или лични данни. Ако копие ги иска, то не е истинско.</p>")
    out = (f"<p>Истинският Свещ се изтегля само от {where}. Копие от друго място може да е променено.</p>"
           "<p>Свещ никога не иска пари, пароли или лични данни. Ако копие ги иска, то не е истинско.</p>"
           '<h2 id="otpechatak">Отпечатък на файла</h2>'
           "<p>Всеки файл има отпечатък: дълъг ред от букви и цифри. Ако дори един знак във файла е променен, отпечатъкът е "
           "съвсем различен.</p>"
           f'<div class="tbl"><table><tr><th>Версия</th><td>{version}</td></tr><tr><th>Файл</th><td>{esc(zip_name)}</td></tr>'
           f"<tr><th>Размер</th><td>{size_bg(zip_size)} ({zip_size} байта)</td></tr>"
           f"<tr><th>Отпечатък (SHA-256)</th><td><code>{digest}</code></td></tr></table></div>"
           '<h2 id="kak">Как да проверите</h2>'
           "<p>Отворете папката с изтегления файл и изпълнете командата за вашата система. Сравнете реда, който излезе, с "
           "отпечатъка по-горе. Трябва да съвпадат напълно. Главни и малки букви са без значение.</p>"
           "<ul>"
           f"<li><strong>Windows:</strong> щракнете с десния бутон в папката, изберете „Отваряне в терминал“ и напишете "
           f"<code>Get-FileHash {esc(zip_name)}</code></li>"
           f"<li><strong>macOS:</strong> в Терминал напишете <code>shasum -a 256 {esc(zip_name)}</code></li>"
           f"<li><strong>Linux:</strong> в терминал напишете <code>sha256sum {esc(zip_name)}</code></li>"
           "</ul>"
           "<p>Ако не съвпадат, не използвайте файла. Изтеглете го отново оттук.</p>"
           '<p>Отпечатъкът е и във файла <a href="SHA256SUMS.txt">SHA256SUMS.txt</a>.</p>')
    if key:
        out += ('<h2 id="podpis">Подпис</h2>'
                '<p>Файлът с отпечатъка е подписан с ключа на Свещ. Подписът е във файла '
                '<a href="SHA256SUMS.txt.minisig">SHA256SUMS.txt.minisig</a> и се проверява с програмата minisign:</p>'
                f"<p><code>minisign -Vm SHA256SUMS.txt -P {esc(key)}</code></p>"
                "<p>Така се вижда, че отпечатъкът е публикуван от Свещ, а не от друг.</p>")
    win = cfg.get("windows")
    if win:   # the installer is not in this folder (too large for the host): its checksum is the owner's entry in site.json
        out += ('<h2 id="windows">Приложението за Windows</h2>'
                f'<div class="tbl"><table><tr><th>Версия</th><td>{esc(win["version"])}</td></tr><tr><th>Файл</th><td>{esc(win["file"])}</td></tr>'
                f'<tr><th>Размер</th><td>{size_bg(win["size"])} ({win["size"]} байта)</td></tr>'
                f'<tr><th>Отпечатък (SHA-256)</th><td><code>{esc(win["sha256"])}</code></td></tr>'
                f'<tr><th>Подписан от</th><td>{esc(win["signer"])}</td></tr></table></div>'
                f'<p>Отпечатъкът се сравнява по същия начин: <code>Get-FileHash {esc(win["file"])}</code></p>'
                "<p>Файлът е и подписан. Щракнете върху него с десния бутон, изберете „Свойства“ и отворете раздела „Цифрови "
                f"подписи“. Там трябва да пише „{esc(win['signer'])}“. Ако разделът липсва или името е друго, не отваряйте файла.</p>"
                + WINDOWS_WARNING)
    return out


def count_bg(n, one, many):
    return f"{n} {one if n == 1 else many}"


def size_bg(n):
    return (f"{n / 1048576:.1f} MB" if n >= 1048576 else f"{max(1, round(n / 1024))} KB").replace(".", ",")


def tpl(name):
    return Template((SRC / "pages" / name).read_text(encoding="utf-8"))


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def render(dest, cfg, guides, offline, preview, zip_name="", zip_size=0, zip_digest=""):
    """One copy of the site into dest. The offline copy has no download buttons: it is the download."""
    version, contact = cfg["version"], cfg.get("contact_email", "").strip()
    base = tpl("base.html")

    def page(rel, title, body, current="", lang="bg", description=""):
        root = "../" * rel.count("/")
        # Източници and English are in the footer of every page; the menu is what a first visitor looks for
        nav = [("biblioteka/index.html", "Библиотека", "lib")] + ([] if offline else [("filmi.html", "Филми", "films")]) + [("index.html#prilozhenie", "Приложение", ""),
               ("index.html#kak", "Как работи", ""), ("index.html#vaprosi", "Въпроси", ""), ("index.html#vklyuchete", "Включете се", "")]
        links = "".join(f'<a class="pill" href="{root}{href}"' + (' aria-current="page"' if key and key == current else "")
                        + (' lang="en" aria-label="English"' if key == "en" else "") + f">{label}</a>" for href, label, key in nav)
        code = (f'<a href="{esc(cfg["source_url"])}" rel="noopener">Изходен код</a>' if cfg.get("source_url") else "")
        write(dest / rel, base.substitute(
            lang=lang, title=esc(title), description=esc(description or "Свещ: безплатна офлайн библиотека на български."),
            root=root, logo=star(45), nav=links, body=body, code=code,
            preview='<p class="preview">Предварителна версия за преглед. Не е за разпространение.</p>' if preview else ""))

    groups = load_groups(guides)
    dated = f" · {date_bg(cfg['date'])}" if cfg.get("date") else ""
    # the website has no page for a download-only guide (D22): its card points at the download instead
    held = [] if offline else [g for g in guides if g["download_only"]]
    shown = [g for g in guides if g not in held]
    tints = list(COLOURS)
    tiles = "".join(
        f'<a class="card tile" href="biblioteka/index.html#{group["id"]}">{star(44, COLOURS[tints[n % 4]])}'
        f'<h3 class="c-{tints[n % 4]}">{esc(group["title"])}</h3><span class="tag">{count_bg(len(inside), "наръчник", "наръчника")}</span>'
        f'<p>{esc(group["line"])}</p></a>' for n, (group, inside) in enumerate(groups) if inside)
    extras = {i["id"]: i for i in json.loads((ROOT / "svesht" / "pipeline" / "extras-v1.json").read_text(encoding="utf-8"))["items"]}
    weigh = lambda key: addon_size(extras[key].get("size") or sum(f["size"] for f in extras[key].get("files", [])))
    news = "".join(f'<li><time datetime="{day}">{date_bg(day)}</time><span>{esc(text)}</span></li>' for day, text in load_news()[:5])
    if offline:
        cta = (f'<a class="btn" href="biblioteka/index.html"><b>Отворете библиотеката</b><small>{count_bg(len(guides), "наръчник", "наръчника")} · търсене · без интернет</small></a>')
        fine = f"Версия {esc(version)}{dated} · това е офлайн копието · копирайте цялата папка на флашка и за близките"
    else:
        zip_btn = (f'<a class="btn{{kind}}" href="{esc(zip_name)}" download><b>{{label}}</b><small>.zip · {size_bg(zip_size)} · Windows, macOS, Linux</small></a>')
        read_btn = '<a class="btn alt" href="biblioteka/index.html"><b>Четете тук</b><small>библиотеката в браузъра</small></a>'
        cta = zip_btn.format(kind="", label="Изтеглете Свещ") + read_btn
        fine = (f'Версия {esc(version)}{dated} · нищо не се инсталира · изтеглете сега, докато имате връзка · '
                '<a href="proverka.html">проверка на файла</a>')
    win, site = cfg.get("windows"), cfg.get("site_url", "").strip()
    if not win:
        app = dict(app_tag="Очаквайте", app_cta="",
                   app_lead="Подготвяме приложение за Mac и Windows. В него са същите наръчници и същото търсене, а по желание добавяте още три неща.",
                   app_fine="Приложението още не е пуснато. Когато е готово, ще го намерите тук. Дотогава всички наръчници са в Свещ за изтегляне.")
    else:
        app = dict(app_tag="Ново за Windows",
                   app_lead="Приложението за Windows е готово, а за Mac го подготвяме. В него са същите наръчници и същото търсене, а по желание добавяте още три неща.")
        if offline:   # the copy has no download buttons, and the installer is not inside it
            app.update(app_cta="", app_fine="Приложението за Windows се изтегля от "
                       + (f'<a href="{esc(site)}" rel="noopener">{esc(site)}</a>' if site else "официалния сайт на Свещ") + ", когато имате интернет. То е безплатно.")
        else:
            # one row of equal buttons, as on lastbook.org (the owner's ask): Windows, the Mac as coming, and the package that
            # needs no installing in the place of Linux. The Mac one is no link, so nothing can be pressed before there is a
            # signed package behind it. Under the row, a wide way in to „Включете се“.
            icons = OS_LOGOS if cfg.get("os_icons") == "logos" else OS_ICONS
            systems = (f'<a class="btn os" href="{esc(win["url"])}" rel="noopener">{icons["windows"]}<b>Изтеглете за Windows</b></a>'
                       f'<span class="btn os wait" aria-disabled="true">{icons["mac"]}<b>За Mac: очаквайте скоро</b></span>')
            cta = (systems + f'<a class="btn os" href="{esc(zip_name)}" download>{BOX_ICON}<b>Без инсталиране (.zip)</b></a>'
                   '<a class="btn join" href="#vklyuchete"><span><b>Помогнете да направим Свещ</b>'
                   f'<small>Свещ се прави от доброволци. Трябвате ни и вие.</small></span><i>{ARROW}</i></a>')
            fine = (f'Версия {esc(version)}{dated} · безплатно · за Windows: .exe, {size_bg(win["size"])}, Windows 10 и 11 · '
                    f'без инсталиране: .zip, {size_bg(zip_size)}, отваря се в браузъра на всеки компютър · '
                    '<a href="biblioteka/index.html">четете тук, в браузъра</a> · <a href="proverka.html">проверка на файла</a>')
            app.update(app_cta=f'<div class="cta">{systems}</div>',
                       app_fine=f'Версия {esc(win["version"])} · безплатно · подписано от „{esc(win["signer"])}“ · '
                                '<a href="proverka.html#windows">проверка на файла</a> · версията за Mac се подготвя</p>'
                                '<p class="fine">Windows може да покаже синия прозорец „Windows защити вашия компютър“, защото Свещ е нов. '
                                'Изберете „Повече информация“ и после „Изпълни въпреки това“.')
    # the app's own „Добавки“ page shows the map as „Скоро“ until its download is confirmed (D30): the site says the same
    map_note = "Добавка от " + weigh("map") + "." if not extras["map"].get("soon") else "Добавката с картата идва скоро."
    # „Как работи“ and „Въпроси“ say what this copy is. The website with a `windows` entry offers two downloads, the app and
    # the package without installing; without the entry, and in the offline copy, there is the package alone.
    both = bool(win) and not offline
    zip_mb = size_bg(zip_size) if zip_size else "няколко мегабайта"
    step = lambda n, tint, title, text: f'<div class="step"><span class="n c-{tint}">{n:02d}</span><h3>{title}</h3><p>{text}</p></div>'
    if both:
        steps = (step(1, "coral", "Изтеглете, докато има интернет", f"За Windows: приложението, {size_bg(win['size'])}. За Mac, Linux и всеки "
                      f"друг компютър: „Без инсталиране“, .zip файл от {zip_mb}. Сваля се веднъж.")
                 + step(2, "yellow", "Отворете", "Приложението: отворете изтегления файл и следвайте стъпките. Инсталира се само за вашия "
                        "потребител. „Без инсталиране“: разархивирайте и щракнете два пъти върху index.html.")
                 + step(3, "mint", "Добавете още, ако искате", "В приложението страницата „Добавки“ сваля Уикипедия на български и "
                        "разпознаването на глас. Наръчниците работят и без тях.")
                 + step(4, "lilac", "Копирайте на флашка и за близките", "Папката „Без инсталиране“ работи направо от флашка. "
                        "Наръчниците могат и да се отпечатат на хартия."))
    else:
        steps = (step(1, "coral", "Изтеглете, докато има интернет", f"Един .zip файл, {zip_mb}. Сваля се веднъж.")
                 + step(2, "yellow", "Разархивирайте и отворете", "Отворете папката и щракнете два пъти върху index.html. Библиотеката се "
                        "отваря в браузъра ви, без интернет.")
                 + step(3, "mint", "Копирайте на флашка и за близките", "Работи направо от флашка. Наръчниците могат и да се отпечатат на хартия."))
    ask = lambda q, a: f"<details><summary>{q}</summary><p>{a}</p></details>"
    reviewed = ask("Проверени ли са текстовете от лекар?", "Още не. Наръчниците са написани от Свещ и всяко число и всяка мярка за безопасност "
                   "са сверени с източник, посочен в края на страницата. Свещ не е медицинска организация и това не е медицински съвет. "
                   "При здравословен проблем търсете лекар, а при спешен случай се обадете на 112.")
    genuine = ask("Как да знам, че копието ми е истинско?", "Истинският Свещ се изтегля само от официалния сайт. На страницата "
                  '<a href="proverka.html">„Проверка на файла“</a> пише как да сравните вашия файл.')
    cost = ask("Колко струва и кой стои зад Свещ?", "Нищо не струва. Свещ е доброволен проект с обществена полза: без реклами, без акаунти "
               "и без събиране на данни. Кодът е отворен и е изграден върху Lastbook.")
    if both:
        faq = "\n".join([
            ask("Ще работи ли на моя компютър или телефон?", "На Windows 10 и 11 инсталирате приложението. На Mac, Linux и по-стар Windows "
                "изтегляте „Без инсталиране“, което се отваря в браузъра. Приложението за Mac се подготвя. Изтеглянията са направени за "
                "компютър: на телефон четете наръчниците тук, на сайта."),
            ask("Каква е разликата между приложението и „Без инсталиране“?", "В двете са същите наръчници и същото търсене с дословни цитати. "
                "Приложението за Windows добавя чат, който отговаря с цитати от наръчниците, четене на глас и по желание Уикипедия на "
                "български и въпроси с глас. „Без инсталиране“ е папка, която се отваря в браузъра на всеки компютър и се копира на флашка."),
            ask("Колко място заема?", f"Приложението за Windows се изтегля като файл от {size_bg(win['size'])}. „Без инсталиране“ е {zip_mb}. "
                f"Добавките в приложението са по желание: Уикипедия на български е {weigh('wikipedia')}, а разпознаването на глас е {weigh('voice')}."),
            ask("Трябва ли интернет?", "Само за изтеглянето: на Свещ и, ако искате, на добавките. След това всичко работи без интернет. "
                "Приложението се свързва с интернет единствено когато натиснете „Изтегляне“ на страницата „Добавки“."),
            ask("Използва ли Свещ изкуствен интелект?", "В тази версия няма ИИ, който да съчинява отговори. Търсенето и чатът намират "
                "най-близките места в наръчниците и ги показват дословно, с връзка към страницата. Нищо не се измисля и нищо не се "
                "изпраща в интернет. Само добавката за въпроси с глас използва модел за разпознаване на реч, който работи на вашия "
                "компютър. Изпробваме и ИИ, който да работи на вашия компютър и да отговаря само от библиотеката. Ще го предложим "
                "единствено ако отговаря достатъчно добре."),
            reviewed,
            ask("Защо някои наръчници са само в изтеглянето?", "Новите наръчници излизат първо в изтеглянията: в приложението за Windows и "
                "в „Без инсталиране“. Така библиотеката е у вас и когато няма връзка. В библиотеката на сайта те са отбелязани с „само в "
                "изтеглянето“.") if held else "",
            genuine, cost,
            ask("Мога ли да го отпечатам или да го сложа на флашка?", "Да. „Без инсталиране“ работи направо от флашка, а всеки наръчник "
                "се отпечатва черно на бяло. Копирайте го и за близките си."),
        ])
    else:
        faq = "\n".join([
            ask("Ще работи ли на моя компютър или телефон?", "Свещ се отваря в браузъра на Windows, macOS и Linux. Нищо не се инсталира. "
                "Изтеглянето е направено за компютър: на телефон четете наръчниците на сайта."),
            ask("Колко място заема?", "Изтегленият файл е " + size_bg(zip_size) + "." if zip_size else "Това копие е няколко мегабайта."),
            ask("Трябва ли интернет?", "Само за да изтеглите Свещ. След това наръчниците и търсенето работят без интернет."),
            ask("Използва ли Свещ изкуствен интелект?", "Не. Търсенето намира най-близките места в наръчниците и ги показва дословно, "
                "с връзка към страницата. Нищо не се измисля и нищо не се изпраща в интернет."),
            reviewed,
            ask("Защо някои наръчници са само в изтеглянето?", "Новите наръчници излизат първо в Свещ за изтегляне. Така библиотеката е у "
                "вас и когато няма връзка. В библиотеката те са отбелязани с „само в изтеглянето“.") if held else "",
            genuine, cost,
            ask("Мога ли да го отпечатам или да го сложа на флашка?", "Да. Свещ работи направо от флашка, а всеки наръчник се отпечатва "
                "черно на бяло. Копирайте го и за близките си."),
        ])
    mail = (f'<p><a href="mailto:{esc(contact)}">{esc(contact)}</a></p>' if contact else "")   # no address yet: no line
    page("index.html", "Свещ: офлайн библиотека на български", tpl("index.html").substitute(
        cta=cta, fine=fine, tiles=tiles, count=count_bg(len(guides), "наръчник", "наръчника"), mail=mail, news=news,
        size_wikipedia=weigh("wikipedia"), map_note=map_note, size_voice=weigh("voice"), **app,
        steps=steps, faq=faq,
        ),
        description="Практически наръчници на български за дните без ток, вода или интернет. Работи без интернет, без акаунт и без пари.")

    def card(g):
        if g in held:   # straight to the package: the home page was a dead end for someone who wanted this guide
            return (f'<li class="held"><a href="../{esc(zip_name)}" download><b>{esc(g["title"])}</b><span>{esc(g["intro"])}</span>'
                    f'<span class="tag">само в изтеглянето</span><span>Пълният текст е в Свещ за изтегляне. Изтеглете .zip, {size_bg(zip_size)}.</span></a></li>')
        return (f'<li><a href="{g["id"]}.html"><b>{esc(g["title"])}</b><span>{esc(g["intro"])}</span>'
                f'<span>{count_bg(g["sections"], "раздел", "раздела")} · '
                + ("проверен от специалист" if g["reviewed"] else "не е проверен от специалист") + "</span></a></li>")
    jump = "".join(f'<a class="pill" href="#{group["id"]}">{esc(group["title"])}</a>' for group, inside in groups if inside)
    shelves = "".join(
        f'<section class="shelf" id="{group["id"]}"><h2 class="h2">{esc(group["title"])}</h2><p class="fine">{esc(group["line"])}</p>'
        f'<ul class="guides">{"".join(card(g) for g in inside)}</ul></section>' for group, inside in groups if inside)
    page("biblioteka/index.html", "Библиотека · Свещ", tpl("library.html").substitute(jump=jump, shelves=shelves), current="lib")
    for g in shown:
        toc = "".join(f'<li><a href="#{a}">{esc(h)}</a></li>' for a, h in g["toc"])
        page(f"biblioteka/{g['id']}.html", f"{g['title']} · Свещ",
             tpl("guide.html").substitute(title=esc(g["title"]), toc=toc, notice=g["notice"], html=g["html"], footer=guide_footer(g)), current="lib")

    credits = "".join(
        f'<h2 id="{g["id"]}">{esc(g["title"])}</h2><p>Текст: Свещ (собствен текст). '
        + (f'Проверен от специалист ({esc(g["reviewed"])}).' if g["reviewed"] else "Не е проверен от специалист.") + "</p>"
        + ("<p>Числата и мерките за безопасност са проверени спрямо български източници:</p><ul>"
           + "".join(f"<li>{source_links([s])}</li>" for s in g["cited"]["verified"]) + "</ul>" if g["cited"]["verified"] or not g["cited"]["unofficial"] else "")
        + ("<p>Където не намерихме български източник, използвахме:</p><ul>"
           + "".join(f"<li>{source_links([s])}</li>" for s in g["cited"]["international"]) + "</ul>" if g["cited"]["international"] else "")
        + ("<p>" + ml.UNOFFICIAL_BG + "</p><ul>"
           + "".join(f"<li>{source_links([s])}</li>" for s in g["cited"]["unofficial"]) + "</ul>" if g["cited"]["unofficial"] else "")
        for g in guides)
    page("izvori.html", "Източници и лицензи · Свещ", tpl("sources.html").substitute(credits=credits), current="src")
    page("en.html", "Svesht: an offline library in Bulgarian", tpl("en.html").substitute(
        count=len(guides), s="" if len(guides) == 1 else "s",
        app_en=("<p>There are two ways to get it. The app for Windows 10 and 11 adds a chat that answers with quotes from the guides and, "
                "as optional downloads, Bulgarian Wikipedia and voice. The package without installing is a folder that opens in the "
                "browser of any computer. A Mac app and an offline map of Bulgaria are being prepared. This version ships no AI model: "
                "search and chat show the guides’ own words.</p>" if cfg.get("windows") else
                "<p>Coming next: more guides, an app with Bulgarian Wikipedia and an offline map of Bulgaria.</p>"),
        mail=f' Contact: <a href="mailto:{esc(contact)}">{esc(contact)}</a>.' if contact else ""), current="en", lang="en",
        description="Svesht is a free offline library in Bulgarian for days without power, water or internet.")

    # the films play on YouTube, so the page is the website's alone: the offline copy holds only what works with no network
    if not offline:
        films = load_films()
        page("filmi.html", "Филми · Свещ", tpl("films.html").substitute(
            jump="".join(f'<a class="pill" href="#{t["id"]}">{esc(t["title"])}</a>' for t in films),
            shelves="".join(
                f'<section class="shelf" id="{t["id"]}"><h2 class="h2">{esc(t["title"])}</h2><ul class="guides films">'
                + "".join(f'<li><a href="https://www.youtube.com/watch?v={f["id"]}" rel="noopener noreferrer"><b>{esc(f["title"])}</b>'
                          f'<span>{esc(f["publisher"])}</span><span class="tag">YouTube · {esc(f["length"])} · {f["year"]} г.</span></a></li>'
                          for f in t["films"]) + "</ul></section>" for t in films)), current="films",
            description="Филми на български институции за бедствия, първа помощ и планина. Гледат се в YouTube и искат интернет.")

    page("proverka.html", "Проверка на файла · Свещ", tpl("verify.html").substitute(
        body=verify_body(cfg, offline, zip_name, zip_size, zip_digest)))

    assets = dest / "assets"
    for sub in ("fonts", "img"):
        shutil.copytree(SRC / sub, assets / sub, dirs_exist_ok=True)
    for name in ("style.css", "search.js"):
        shutil.copyfile(SRC / name, assets / name)
    with open(assets / "style.css", "a", encoding="utf-8") as f:   # the drawings' colours, screen and print: one copy, shared with the app's pages
        f.write("\n/* step-by-step drawings (svesht/pipeline/pictures.py) */\n" + pictures.CSS + "\n")
    write(assets / "star.svg", star(45).replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ').replace(' aria-hidden="true"', ""))
    index = {
        "sections": [s for g in shown for s in g["index"]],
        "stop": sorted(quote.STOP), "endings": quote.ENDINGS, "derived": quote.DERIVED, "vowels": "".join(sorted(quote.VOWELS)),
        "exact": quote.EXACT, "groups": quote.GROUPS, "phrases": [[phrase, means] for _, means, phrase in quote.PHRASES],
        "also": {k: sorted(v) for k, v in quote.ALSO.items() if v},
        # only the life-threatening ones: an injury that is not always 112 (call "no") is found by the search itself
        "emergencies": [{"name": n, "triggers": t, "topics": sorted(w), "section": sect}
                        for n, t, w, call, sect in quote.EMERGENCIES if call],
        "text": {"call": "Обадете се на 112. При опасност за живота първо се обадете на 112.",
                 "none": quote.NOT_FOUND, "urgentNone": quote.EMERGENCY_NOT_FOUND},
    }
    write(assets / "search-index.js", "window.SVESHT_INDEX = " + json.dumps(index, ensure_ascii=False, separators=(",", ":")) + ";\n")
    shutil.copyfile(ROOT / "LICENSE", dest / "LICENSE.txt")
    if offline:   # with a byte-order mark, so Notepad on an old Windows reads the Cyrillic
        (dest / "PROCHETI.txt").write_text(tpl("readme.txt").substitute(version=version), encoding="utf-8-sig", newline="\r\n")


def check(dest, public):
    """What must never ship: another emergency number, a remote asset, and in a release an unfilled placeholder."""
    for path in sorted(dest.rglob("*.html")):
        text = path.read_text(encoding="utf-8")
        seen = re.sub(r"<[^>]+>", " ", text)
        seen = re.sub(r"\b[0-9a-f]{64}\b", " ", seen)   # the package's checksum is no phone number: „a911f“ in it stopped a build by chance
        if ml.EMERGENCY_911.search(seen):
            sys.exit(f"{path}: shows 911; the number is 112")
        remote = re.search(r'<(?:link|script|img|source|iframe)\b[^>]*\b(?:src|href)="(?:https?:)?//', text)
        if remote:
            sys.exit(f"{path}: loads something from the network: {remote.group(0)}")
        if public and PLACEHOLDER.search(seen):
            sys.exit(f"{path}: a release cannot show the placeholder {PLACEHOLDER.search(seen).group(0)}; fill in site.json")
    for path in sorted(dest.rglob("*.css")):
        if re.search(r"url\(\s*[\"']?(?:https?:)?//", path.read_text(encoding="utf-8")):
            sys.exit(f"{path}: loads something from the network")


def make_zip(folder, target):
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for path in sorted(p for p in folder.rglob("*") if p.is_file()):
            info = zipfile.ZipInfo(f"{folder.name}/{path.relative_to(folder).as_posix()}", ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, path.read_bytes())


# Response headers for the hosted site, in the `_headers` format Cloudflare Pages and Netlify read. The policy matches
# what the pages are: their own files only, no script or style from anywhere else, nothing sent anywhere, no framing.
HEADERS = """/*
  Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'
  X-Content-Type-Options: nosniff
  Referrer-Policy: no-referrer
  X-Frame-Options: DENY
  Permissions-Policy: geolocation=(), camera=(), microphone=(), interest-cohort=()
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(ROOT / "build" / "site"), help="output folder (default build/site)")
    ap.add_argument("--public", action="store_true",
                    help="a release: only guides listed in public-guides.txt, no preview banner, no unfilled placeholders")
    args = ap.parse_args()
    cfg = json.loads((HERE / "site.json").read_text(encoding="utf-8"))
    if not re.fullmatch(r"\d+\.\d+\.\d+", cfg.get("version", "")):
        sys.exit("site.json: version must look like 0.1.0")
    load_windows(cfg)
    guides = load_guides(args.public, cfg.get("contact_email", "").strip())
    if not guides:
        sys.exit("no guide may be shown: a release needs at least one id in svesht/site/public-guides.txt")
    out = Path(args.out).expanduser().resolve()
    for sub in ("online", "offline"):
        shutil.rmtree(out / sub, ignore_errors=True)
    name = f"svesht-{cfg['version']}"
    offline, online = out / "offline" / name, out / "online"
    render(offline, cfg, guides, offline=True, preview=not args.public)
    check(offline, args.public)
    online.mkdir(parents=True)
    make_zip(offline, online / f"{name}.zip")
    digest = hashlib.sha256((online / f"{name}.zip").read_bytes()).hexdigest()
    size = (online / f"{name}.zip").stat().st_size
    render(online, cfg, guides, offline=False, preview=not args.public, zip_name=f"{name}.zip", zip_size=size, zip_digest=digest)
    check(online, args.public)
    write(online / "SHA256SUMS.txt", f"{digest}  {name}.zip\n")
    write(online / "_headers", HEADERS)   # for the host only (Cloudflare Pages reads it); not a page, not in the zip
    # The app's „Добавки“ page asks for this list when a person starts a download (svesht/pipeline/extras.py): hosted, never in the zip
    shutil.copyfile(ROOT / "svesht" / "pipeline" / "extras-v1.json", online / "extras-v1.json")
    if cfg.get("minisign_public_key", "").strip():
        print("sign before publishing:  minisign -Sm " + str(online / "SHA256SUMS.txt") + "   (the page links SHA256SUMS.txt.minisig)")
    kind = "release" if args.public else "preview (not for distribution)"
    print(f"{kind}: {len(guides)} guides, {sum(len(g['index']) for g in guides)} searchable sections")
    print(f"site:    {online / 'index.html'}")
    print(f"package: {online / (name + '.zip')}  {size_bg(size)}  sha256 {digest}")


if __name__ == "__main__":
    main()
