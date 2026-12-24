#!/usr/bin/env python3
"""Turn translated guides into a library folder the Lastbook engine can index.

Lastbook builds a library from record lists in `library-data/manifests/*.json`
(each record needs `path` and `title`) and the files those records point to.
This script writes both for the Bulgarian translations:

    <data>/library-data/documents/svesht/<source_id>/NN.html  one page per section (what search returns)
    <data>/library-data/documents/svesht/<source_id>.html     the whole guide on one page, linked from each section
    <data>/library-data/manifests/svesht.json                 the record list

Svesht's own guides (--own svesht/content/own, see its README) build only when approved and every number is backed
by a verified claim. Guides with status test-only (D11: the US translations) build only with --fixtures, into a folder
whose path says "fixture", for the tests; never into a reader's library.

Then build the catalogue and search index with upstream's own builder, and open it:

    python3 svesht/pipeline/make_library.py --translated svesht/content/translated --own svesht/content/own \\
        --sources svesht/content/sources.csv --data ~/SveshtData
    LASTBOOK_LIBRARY=~/SveshtData/library-data python3 engine/library.py build
    python3 app/main.py --data ~/SveshtData

Inputs are the `<name>.bg.md` files written by translate.py. A guide whose report
lists failed sections is still included (those sections are in English and marked);
pass --strict to leave such guides out.

Only the standard library is used. The Markdown converter covers what the
translation prompt preserves: headings, paragraphs, lists, block quotes, tables,
bold, italics, code and links.
"""
import argparse
import csv
import datetime
import html
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pictures            # noqa: E402  the step-by-step drawings and where each one goes

COLLECTION = "Свещ: преведени наръчници"
EMERGENCY_911 = re.compile(r"(?<!\d)9-?1-?1(?!\d)")
# the chosen look (pine green; no white sheet, no beige notice), so a page reads as part of the app and of the site
STYLE = "body{max-width:46rem;margin:2rem auto;padding:0 1rem;font:1.05rem/1.6 system-ui,sans-serif;background:#062B30;color:#ECFAF7}" \
        "h1,h2,h3{color:#FFD75E;line-height:1.25}a{color:#3DDBB4}strong{color:#fff}" \
        "blockquote{border-left:4px solid #FF5A3C;margin:1rem 0;padding:.5rem 1rem;background:#0B3C43;border-radius:0 .6rem .6rem 0}" \
        "table{border-collapse:collapse}td,th{border:1px solid #2F7078;padding:.3rem .6rem}th{background:#0B3C43}" \
        ".meta{font-size:.9rem;color:#8FC2BE;border-top:1px solid #2F7078;margin-top:2rem;padding-top:1rem}" \
        "@media print{body{background:#fff;color:#000}h1,h2,h3,strong,a{color:#000}blockquote,th{background:#fff}.meta{color:#222}}"   # a page printed from the app: black on white, as the site's


def front_matter(text):
    meta = {}
    if text.startswith("---\n"):
        head, _, body = text[4:].partition("\n---\n")
        for line in head.splitlines():
            key, _, value = line.partition(":")
            meta[key.strip()] = value.strip()
        return meta, body
    return meta, text


def inline(text):
    text = html.escape(text, quote=False)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![*\w])\*([^*\s][^*]*)\*(?!\w)", r"<em>\1</em>", text)

    def link(m):
        url = m.group(2)
        if not re.match(r"^(https?://|mailto:|#)", url):
            return m.group(1)                      # never emit javascript: or file links
        return f'<a href="{html.escape(url, quote=True)}">{m.group(1)}</a>'

    return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, text)


def list_html(block):
    """A Markdown list, with items indented under an item kept as that item's own list (steps under "Boil water")."""
    def indent(s):
        return len(s) - len(s.lstrip(" "))
    base = indent(block[0])
    ordered = bool(re.match(r"^\s*\d+[.)]\s+", block[0]))
    items, i = [], 0
    while i < len(block):
        text = re.sub(r"^\s*([-*+]|\d+[.)])\s+", "", block[i])
        i += 1
        sub = []
        while i < len(block) and indent(block[i]) > base:
            sub.append(block[i])
            i += 1
        cont = [l for l in sub if not re.match(r"^\s*([-*+]|\d+[.)])\s+", l)]
        nested = [l for l in sub if l not in cont]
        text = " ".join([text] + [l.strip() for l in cont])
        items.append(f"<li>{inline(text)}" + (list_html(nested) if nested else "") + "</li>")
    tag = "ol" if ordered else "ul"
    return f"<{tag}>" + "".join(items) + f"</{tag}>"


def sections(body):
    """The guide split at its second-level headings: [(heading or None, markdown)]. The first part is the title and intro;
    a table stays in the part of the heading and the sentence above it, because tables never hold a heading."""
    parts, cur, head = [], [], None
    for line in body.splitlines():
        m = re.match(r"^##\s+(.+)$", line)
        if m and "".join(cur).strip():
            parts.append((head, "\n".join(cur)))
            cur, head = [], m.group(1).strip()
        elif m:
            head = m.group(1).strip()
        cur.append(line)
    if "".join(cur).strip():
        parts.append((head, "\n".join(cur)))
    out = []
    for head, md in parts:
        out += split_long(head, md)
    return out


PART_CHARS = 2000   # a page the model gets whole: Chat passes at most 3200 characters of a page (assistant.py page_body), and the notice, section links and footer add about 900


def split_long(head, md):
    """A section too long for one page, split between top-level blocks (paragraphs, top-level list items). A table stays
    with the block above it, which introduces it; a block is never cut. A later part is named by its first bold words."""
    if len(md) <= PART_CHARS:
        return [(head, md)]
    blocks, cur = [], []
    for line in md.splitlines():
        top_item = re.match(r"^([-*+]|\d+[.)])\s+", line)
        starts = (top_item or (line.strip() and not line.startswith((" ", "|", ">")) and (not cur or not cur[-1].strip())))
        if starts and not line.startswith("|") and "".join(cur).strip():
            blocks.append(cur)
            cur = []
        cur.append(line)
    blocks.append(cur)
    chunks = [[]]
    for b in blocks:
        text = "\n".join(b)
        if b[0].startswith("|") or b[0].startswith("*") and not re.match(r"^\*\s", b[0]):   # a table or its footnote
            chunks[-1].append(text)
        elif chunks[-1] and len("\n".join(chunks[-1])) + len(text) > PART_CHARS:
            chunks.append([text])
        else:
            chunks[-1].append(text)
    out = []
    for n, c in enumerate(chunks):
        text = "\n".join(c)
        label = head
        if n:
            bold = re.search(r"\*\*([^*]+)\*\*", text)
            label = bold.group(1).strip().rstrip(".,") if bold else f"{head or 'Начало'} (продължение)"
        out.append((label, text if not n or text.lstrip().startswith("#") else f"## {label}\n\n{text}"))
    return out


def markdown_to_html(md):
    out, lines, i = [], md.splitlines(), 0

    def is_item(s):
        return re.match(r"^\s*([-*+]|\d+[.)])\s+", s)

    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m:
            level = len(m.group(1))
            out.append(f"<h{level}>{inline(m.group(2).strip())}</h{level}>")
            i += 1
            continue
        if line.lstrip().startswith(">"):
            block = []
            while i < len(lines) and lines[i].lstrip().startswith(">"):
                block.append(re.sub(r"^\s*>\s?", "", lines[i]))
                i += 1
            out.append("<blockquote>" + markdown_to_html("\n".join(block)) + "</blockquote>")
            continue
        if line.lstrip().startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|?[\s:|-]+\|[\s:|-]*$", lines[i + 1]):
            cells = lambda s: [c.strip() for c in s.strip().strip("|").split("|")]
            rows = ["<tr>" + "".join(f"<th>{inline(c)}</th>" for c in cells(line)) + "</tr>"]
            i += 2
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                rows.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in cells(lines[i])) + "</tr>")
                i += 1
            out.append("<table>" + "".join(rows) + "</table>")
            continue
        if is_item(line):
            block = []
            while i < len(lines) and (is_item(lines[i]) or (lines[i].startswith("  ") and lines[i].strip())):
                block.append(lines[i])
                i += 1
            out.append(list_html(block))
            continue
        para = []
        while i < len(lines) and lines[i].strip() and not re.match(r"^(#{1,6}\s|\s*>|\s*\|)", lines[i]) and not is_item(lines[i]):
            para.append(lines[i].strip())
            i += 1
        out.append("<p>" + inline(" ".join(para)) + "</p>")
    return "\n".join(out)


def load_sources(path):
    if not path or not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8", newline="") as f:
        return {row["id"]: row for row in csv.DictReader(f) if row.get("id")}


OWN_COLLECTION = "Свещ: собствени наръчници"
OWN_NOTICE = ("> **{review}** Текстът е написан от Свещ. Свещ не е медицинска организация и това не е медицински съвет. При здравословен проблем винаги търсете лекар. "
              "При спешен случай се обадете на 112.{extra}\n>\n"
              "> Ако видите грешка или искате да помогнете да проверим наръчника, пишете ни на [ИМЕЙЛ]. "
              "Адресът ще бъде на сайта на проекта.")
# [ИМЕЙЛ] is filled from svesht/site/site.json by own_notice(); nothing here calls the network
SITE_JSON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "site", "site.json")
# Свещ's own guide texts are CC BY 4.0 (owner, 2026-12-18, D16), and so are its step-by-step drawings (owner, 2026-12-24, D33). The code stays MIT; fonts, images and map data keep their own licences.
OWN_LICENSE = "CC BY 4.0"
OWN_LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"
OWN_LICENSE_HTML = ('<br>Лиценз: <a href="' + OWN_LICENSE_URL + '" rel="noopener">Creative Commons Attribution 4.0 International (CC BY 4.0)</a>. '
                    "Можете да копирате, разпространявате и променяте текста и рисунките към него, ако посочите „Свещ, svesht.bg“ и лиценза и отбележите промените си.")


def contact_email():
    """The address readers write to: one place (the site's settings), so the app's pages and the site never disagree."""
    try:
        with open(SITE_JSON, encoding="utf-8") as f:
            return (json.load(f).get("contact_email") or "").strip()
    except (OSError, ValueError):
        return ""


def own_notice(review, extra, contact):
    """The block quote on every own page. With no address the invitation is left out rather than show a placeholder."""
    notice = OWN_NOTICE.format(review=review, extra=" " + extra if extra else "")
    if contact:
        return notice.replace("[ИМЕЙЛ]. Адресът ще бъде на сайта на проекта.", f"{contact}.")
    return "\n".join(l for l in notice.splitlines() if "[ИМЕЙЛ]" not in l).rstrip(">\n ")


CLAIM_OK = {"verified", "international", "unofficial"}   # claims.csv status a published number may rest on; unofficial (D24) is a trade or specialist site, named as such under the guide


UNOFFICIAL_BG = "За тази тема не намерихме официален източник. Използвахме текстове на търговци и специализирани сайтове:"   # D24: said under the guide, never passed off as an institution


def load_claims(path):
    """An own guide's claims.csv: every number or safety-critical statement, with the source it was checked against."""
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def check_own(name, body, claims):
    """None when every quantity in the guide stands in a verified, international or unofficial claim; otherwise the reason."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from numcheck import extract
    backed = set()
    for c in claims:
        if (c.get("status") or "").strip().lower() in CLAIM_OK:
            backed.update(extract(c.get("value") or ""))
    body = re.sub(r"(?m)^\s*\d+\.\s", "", body)   # the numbers of numbered steps are not quantities
    missing = sorted({q for q in extract(body) if q not in backed and q != (112, "")}, key=str)   # 112 is the rule, not a claim
    if missing:
        return f"{name}: numbers not backed by a verified claim in claims.csv: " + ", ".join(f"{v} {u}".strip() for v, u in missing)
    return None


def write_guide(library, docs, records, source_id, title, notice, body, footer, collection, notes, row, source_url, license_name):
    """One page per section (what search returns and Chat quotes) and the whole guide on one page (linked, not indexed)."""
    def page(page_title, md, nav, whole_guide=False):
        html_body, placed = pictures.add(markdown_to_html(md), source_id, inline)   # step-by-step drawings under their own lines
        if whole_guide:
            pictures.check_all_placed(source_id, placed)
        if EMERGENCY_911.search(re.sub(r"<[^>]+>", " ", html_body)):   # 112 is the number readers see (CLAUDE.md, D10)
            sys.exit(f"{source_id}: the page '{page_title}' shows 911; translate it as 112")
        return (f'<!doctype html><html lang="bg"><head><meta charset="utf-8"><title>{html.escape(page_title)}</title>'
                f"<style>{STYLE}{pictures.CSS if placed else ''}</style></head><body>\n{html_body}\n{nav}\n{footer}\n</body></html>\n")

    parts = sections(body)
    os.makedirs(os.path.join(docs, source_id), exist_ok=True)
    for old in os.listdir(os.path.join(docs, source_id)):   # a section removed from the guide must not stay in the library
        if old.endswith('.html'):
            os.remove(os.path.join(docs, source_id, old))
    whole = f"documents/svesht/{source_id}.html"
    names = [f"{n:02d}.html" for n in range(1, len(parts) + 1)]
    labels = [head or "Начало" for head, _ in parts]

    def nav(here):
        links = " · ".join(html.escape(label) if name == here else f'<a href="{name}">{html.escape(label)}</a>'
                           for name, label in zip(names, labels))
        return (f'<nav class="meta"><p>Раздели: {links}<br><a href="../{source_id}.html">Целият наръчник на една страница</a></p></nav>'
                if here else "")

    anchored = "\n".join((f'<a id="s{n}"></a>\n' if n > 1 else "") + md for n, (_, md) in enumerate(parts, 1))
    with open(os.path.join(library, whole), "w", encoding="utf-8") as f:
        f.write(page(title, anchored, "", whole_guide=True))
    for n, ((head, md), name) in enumerate(zip(parts, names), 1):
        rel = f"documents/svesht/{source_id}/{name}"
        text = md if n == 1 else f"{notice}\n\n# {title}\n\n{md}"
        with open(os.path.join(library, rel), "w", encoding="utf-8") as f:
            f.write(page(title if n == 1 else f"{title}: {head}", text, nav(name)))
        records.append({
            "path": rel, "title": title if n == 1 else f"{title}: {head}", "kind": "html",
            "publisher": row.get("publisher") or "See source", "collection": collection,
            "category": row.get("topic") or "reference", "source_url": source_url, "license": license_name,
            "license_url": row.get("license_url", ""), "retrieved_at": row.get("checked_on") or datetime.date.today().isoformat(),
            "notes": notes, "svesht_guide": source_id, "svesht_section": n,
        })


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--translated", default="", help="folder with *.bg.md and *.report.json from translate.py")
    ap.add_argument("--own", default="", help="folder with Svesht's own guides: <id>.md and <id>.claims.csv (svesht/content/own)")
    ap.add_argument("--sources", required=True, help="svesht/content/sources.csv")
    ap.add_argument("--data", required=True, help="data folder; library-data/ is created inside it")
    ap.add_argument("--strict", action="store_true", help="leave out guides with sections that failed the number check")
    ap.add_argument("--fixtures", action="store_true",
                    help="tests only: also build guides with status test-only (D11), into a data folder whose path says 'fixture'")
    args = ap.parse_args()
    if args.fixtures and "fixture" not in os.path.abspath(os.path.expanduser(args.data)).lower():
        sys.exit("--fixtures builds only into a folder whose path contains 'fixture'; test-only guides are never shown to readers")
    allowed = {"approved", "test-only"} if args.fixtures else {"approved"}

    sources = load_sources(args.sources)
    library = os.path.join(os.path.expanduser(args.data), "library-data")
    docs = os.path.join(library, "documents", "svesht")
    os.makedirs(docs, exist_ok=True)
    os.makedirs(os.path.join(library, "manifests"), exist_ok=True)

    def register(name, source_id):
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,80}", source_id):
            sys.exit(f"{name}: source_id {source_id!r} must be lower-case letters, digits and hyphens")
        row = sources.get(source_id)
        if not row:
            sys.exit(f"{name}: source_id {source_id!r} is not in the source register")
        status = row.get("status", "").strip().lower()
        if status not in allowed:
            print(f"left out: {source_id} (status {status!r})")
            return None
        return row

    records, skipped = [], []
    for name in sorted(os.listdir(args.translated)) if args.translated else []:
        if not name.endswith(".bg.md"):
            continue
        stem = name[: -len(".bg.md")]
        with open(os.path.join(args.translated, name), encoding="utf-8") as f:
            meta, body = front_matter(f.read())
        report_path = os.path.join(args.translated, stem + ".report.json")
        failed = []
        if os.path.exists(report_path):
            with open(report_path, encoding="utf-8") as f:
                failed = json.load(f).get("failed", [])
        if failed and args.strict:
            skipped.append(stem)
            continue
        source_id = meta.get("source_id") or stem
        row = register(name, source_id)
        if row is None:
            continue
        heading = re.search(r"^#\s+(.+)$", body, re.MULTILINE)
        title = row.get("title_bg") or (heading.group(1).strip() if heading else stem)
        source_url = meta.get("source_url") or row.get("url", "")
        license_name = meta.get("license") or row.get("license", "")
        footer = (
            '<div class="meta"><p>Оригинал: '
            + (f'<a href="{html.escape(source_url, quote=True)}">{html.escape(row.get("title") or source_url)}</a>' if source_url else html.escape(row.get("title", "")))
            + f'<br>Издател: {html.escape(row.get("publisher", ""))}'
            + f'<br>Лиценз: {html.escape(license_name)}'
            + f'<br>Преведено машинно на {html.escape(meta.get("translated_on", ""))} с модел {html.escape(meta.get("model", ""))}.'
            + (f'<br>Проверено от: {html.escape(meta["reviewed_by"])}' if meta.get("reviewed_by") else "<br>Не е проверявано от специалист.")
            + (f'<br>{html.escape(meta["credit"])}' if meta.get("credit") else "")
            + "</p></div>"
        )
        # The notice is the block quote above the title; every page carries it, with the footer's source and licence.
        notice = "\n".join(l for l in body.lstrip().splitlines() if l.startswith(">")) if body.lstrip().startswith(">") else ""
        write_guide(library, docs, records, source_id, title, notice, body, footer, COLLECTION,
                    "Машинен превод на български; не е проверяван от специалист." + (" Някои раздели са оставени на английски." if failed else ""),
                    row, source_url, license_name)

    contact = contact_email()
    for name in sorted(os.listdir(args.own)) if args.own else []:
        if not name.endswith(".md") or name == "README.md":
            continue
        stem = name[:-3]
        with open(os.path.join(args.own, name), encoding="utf-8") as f:
            meta, body = front_matter(f.read())
        source_id = meta.get("source_id") or stem
        row = register(name, source_id)
        if row is None:
            continue
        claims = load_claims(os.path.join(args.own, stem + ".claims.csv"))
        problem = check_own(name, body, claims)
        if problem:
            sys.exit(problem)
        reviewed = meta.get("reviewed_by", "").strip()
        extra = meta.get("notice", "").strip()   # a guide's own extra warning, on every page (first aid: not a substitute for training)
        notice = own_notice(f"Проверен от специалист ({reviewed})." if reviewed else "Не е проверен от специалист.", extra, contact)
        heading = re.search(r"^#\s+(.+)$", body, re.MULTILINE)
        title = row.get("title_bg") or (heading.group(1).strip() if heading else stem)
        # Bulgarian sources first; a foreign source (status international, D11) only where no Bulgarian one gives the fact
        cited = {"verified": [], "international": [], "unofficial": []}
        for c in claims:
            key = (c.get("source_title") or "", c.get("source_url") or "", c.get("source_publisher") or "")
            group = cited.get((c.get("status") or "").strip().lower())
            if key[0] and group is not None and key not in group:
                group.append(key)

        def links(group):
            return "; ".join((f'<a href="{html.escape(u, quote=True)}">{html.escape(t)}</a>' if u else html.escape(t))
                             + (f" ({html.escape(p)})" if p else "") for t, u, p in group)
        footer = (
            '<div class="meta"><p>Текст: Свещ (собствен текст), ' + html.escape(meta.get("written_on", "")) + "."
            + OWN_LICENSE_HTML
            + ("<br>Числата и мерките за безопасност са проверени спрямо български източници: " + links(cited["verified"])
               if cited["verified"] or not cited["unofficial"] else "")
            + ("<br>Където не намерихме български източник, използвахме: " + links(cited["international"])
               if cited["international"] else "")
            + ("<br>" + UNOFFICIAL_BG + " " + links(cited["unofficial"]) if cited["unofficial"] else "")
            + "</p></div>"
        )
        write_guide(library, docs, records, source_id, title, notice, notice + "\n\n" + body.lstrip(), footer, OWN_COLLECTION,
                    "Собствен текст на Свещ." + ("" if reviewed else " Не е проверен от специалист."), row, "", row.get("license") or OWN_LICENSE)

    with open(os.path.join(library, "manifests", "svesht.json"), "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)
    print(f"{len({r['svesht_guide'] for r in records})} guides, {len(records)} section pages written to {docs}")
    if skipped:
        print("left out (failed sections, --strict):", ", ".join(skipped))
    print("next: LASTBOOK_LIBRARY=" + library + " python3 engine/library.py build")


if __name__ == "__main__":
    main()
