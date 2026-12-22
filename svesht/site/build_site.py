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
        nav = [("biblioteka/index.html", "Библиотека", "lib"), ("index.html#kak", "Как работи", ""),
               ("index.html#vklyuchete", "Включете се", ""), ("izvori.html", "Източници", "src"), ("en.html", "EN", "en")]
        links = "".join(f'<a class="pill" href="{root}{href}"' + (' aria-current="page"' if key and key == current else "")
                        + (' lang="en" aria-label="English"' if key == "en" else "") + f">{label}</a>" for href, label, key in nav)
        code = (f'<a href="{esc(cfg["source_url"])}" rel="noopener">Изходен код</a>' if cfg.get("source_url") else "")
        write(dest / rel, base.substitute(
            lang=lang, title=esc(title), description=esc(description or "Свещ: безплатна офлайн библиотека на български."),
            root=root, logo=star(45), nav=links, body=body, code=code,
            preview='<p class="preview">Предварителна версия за преглед. Не е за разпространение.</p>' if preview else ""))

    titles = "".join(f"<li>{esc(g['title'])}</li>" for g in guides)
    if offline:
        cta = (f'<a class="btn" href="biblioteka/index.html"><b>Отворете библиотеката</b><small>{count_bg(len(guides), "наръчник", "наръчника")} · търсене · без интернет</small></a>')
        fine = f"Версия {esc(version)} · това е офлайн копието · копирайте цялата папка на флашка и за близките"
    else:
        cta = (f'<a class="btn" href="{esc(zip_name)}" download><b>Изтеглете Свещ</b><small>.zip · {size_bg(zip_size)} · Windows, macOS, Linux</small></a>'
               '<a class="btn alt" href="biblioteka/index.html"><b>Четете тук</b><small>библиотеката в браузъра</small></a>')
        fine = (f'Версия {esc(version)} · нищо не се инсталира · изтеглете сега, докато имате връзка · '
                '<a href="proverka.html">проверка на файла</a>')
    mail = (f'<p><a href="mailto:{esc(contact)}">{esc(contact)}</a></p>' if contact else "")   # no address yet: no line
    page("index.html", "Свещ: офлайн библиотека на български", tpl("index.html").substitute(
        cta=cta, fine=fine, titles=titles, count=count_bg(len(guides), "наръчник", "наръчника"), mail=mail,
        size=size_bg(zip_size) if zip_size else "няколко мегабайта",
        star_coral=star(60, COLOURS["coral"]), star_yellow=star(60, COLOURS["yellow"]),
        star_mint=star(60, COLOURS["mint"]), star_lilac=star(60, COLOURS["lilac"])),
        description="Практически наръчници на български за дните без ток, вода или интернет. Работи без интернет, без акаунт и без пари.")

    # the website has no page for a download-only guide (D22): a card with no link that points at the download instead
    held = [] if offline else [g for g in guides if g["download_only"]]
    shown = [g for g in guides if g not in held]
    cards = "".join(f'<li><a href="{g["id"]}.html"><b>{esc(g["title"])}</b><span>{esc(g["intro"])}</span>'
                    f'<span>{count_bg(g["sections"], "раздел", "раздела")} · '
                    + ("проверен от специалист" if g["reviewed"] else "не е проверен от специалист") + "</span></a></li>" for g in shown)
    cards += "".join(f'<li class="held"><a href="../index.html"><b>{esc(g["title"])}</b><span>{esc(g["intro"])}</span>'
                     "<span>Пълният текст е в Свещ за изтегляне.</span></a></li>" for g in held)
    page("biblioteka/index.html", "Библиотека · Свещ", tpl("library.html").substitute(cards=cards), current="lib")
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
        mail=f' Contact: <a href="mailto:{esc(contact)}">{esc(contact)}</a>.' if contact else ""), current="en", lang="en",
        description="Svesht is a free offline library in Bulgarian for days without power, water or internet.")

    page("proverka.html", "Проверка на файла · Свещ", tpl("verify.html").substitute(
        body=verify_body(cfg, offline, zip_name, zip_size, zip_digest)))

    assets = dest / "assets"
    for sub in ("fonts", "img"):
        shutil.copytree(SRC / sub, assets / sub, dirs_exist_ok=True)
    for name in ("style.css", "search.js"):
        shutil.copyfile(SRC / name, assets / name)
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
