#!/usr/bin/env python3
"""Turn translated guides into a library folder the Lastbook engine can index.

Lastbook builds a library from record lists in `library-data/manifests/*.json`
(each record needs `path` and `title`) and the files those records point to.
This script writes both for the Bulgarian translations:

    <data>/library-data/documents/svesht/<source_id>.html     one page per guide
    <data>/library-data/manifests/svesht.json                 the record list

Then build the catalogue and search index with upstream's own builder, and open it:

    python3 svesht/pipeline/make_library.py --translated build/translated \\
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

COLLECTION = "Свещ: преведени наръчници"
STYLE = "body{max-width:46rem;margin:2rem auto;padding:0 1rem;font:1.05rem/1.6 system-ui,sans-serif}" \
        "blockquote{border-left:4px solid #c80;margin:1rem 0;padding:.5rem 1rem;background:#fff7e6}" \
        "table{border-collapse:collapse}td,th{border:1px solid #999;padding:.3rem .6rem}" \
        ".meta{font-size:.9rem;color:#444;border-top:1px solid #ccc;margin-top:2rem;padding-top:1rem}"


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
            ordered = bool(re.match(r"^\s*\d+[.)]\s+", line))
            items = []
            while i < len(lines) and (is_item(lines[i]) or (lines[i].startswith("  ") and lines[i].strip())):
                if is_item(lines[i]):
                    items.append(re.sub(r"^\s*([-*+]|\d+[.)])\s+", "", lines[i]))
                else:
                    items[-1] += " " + lines[i].strip()
                i += 1
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>" + "".join(f"<li>{inline(x)}</li>" for x in items) + f"</{tag}>")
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


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--translated", required=True, help="folder with *.bg.md and *.report.json from translate.py")
    ap.add_argument("--sources", default="", help="svesht/content/sources.csv")
    ap.add_argument("--data", required=True, help="data folder; library-data/ is created inside it")
    ap.add_argument("--strict", action="store_true", help="leave out guides with sections that failed the number check")
    args = ap.parse_args()

    sources = load_sources(args.sources)
    library = os.path.join(os.path.expanduser(args.data), "library-data")
    docs = os.path.join(library, "documents", "svesht")
    os.makedirs(docs, exist_ok=True)
    os.makedirs(os.path.join(library, "manifests"), exist_ok=True)

    records, skipped = [], []
    for name in sorted(os.listdir(args.translated)):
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
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,80}", source_id):
            sys.exit(f"{name}: source_id {source_id!r} must be lower-case letters, digits and hyphens")
        row = sources.get(source_id, {})
        if sources and not row:
            sys.exit(f"{name}: source_id {source_id!r} is not in the source register")
        if row and row.get("status", "").strip().lower() != "approved":
            sys.exit(f"{name}: source {source_id!r} is not approved in the source register (status: {row.get('status')!r})")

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
            + "</p></div>"
        )
        page = (
            f'<!doctype html><html lang="bg"><head><meta charset="utf-8"><title>{html.escape(title)}</title>'
            f"<style>{STYLE}</style></head><body>\n{markdown_to_html(body)}\n{footer}\n</body></html>\n"
        )
        rel = f"documents/svesht/{source_id}.html"
        with open(os.path.join(library, rel), "w", encoding="utf-8") as f:
            f.write(page)
        records.append({
            "path": rel,
            "title": title,
            "kind": "html",
            "publisher": row.get("publisher") or "See source",
            "collection": COLLECTION,
            "category": row.get("topic") or "reference",
            "source_url": source_url,
            "license": license_name,
            "license_url": row.get("license_url", ""),
            "retrieved_at": row.get("checked_on") or datetime.date.today().isoformat(),
            "notes": "Машинен превод на български; не е проверяван от специалист."
                     + (" Някои раздели са оставени на английски." if failed else ""),
        })

    with open(os.path.join(library, "manifests", "svesht.json"), "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)
    print(f"{len(records)} guides written to {docs}")
    if skipped:
        print("left out (failed sections, --strict):", ", ".join(skipped))
    print("next: LASTBOOK_LIBRARY=" + library + " python3 engine/library.py build")


if __name__ == "__main__":
    main()
