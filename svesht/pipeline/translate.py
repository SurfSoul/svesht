#!/usr/bin/env python3
"""Translate one source document into Bulgarian, section by section, and check its numbers.

Input: a UTF-8 Markdown or plain-text file (extract PDFs to text first).
Output, next to each other in --out:
    <name>.bg.md            the translation, with a front-matter block
    <name>.report.json      per-section number check, retries, and what needs a human

The model is reached through any OpenAI-compatible chat endpoint, so the same
script works with a hosted model or a local one (llama.cpp's llama-server, Ollama):

    export SVESHT_API_BASE=https://api.example.com/v1     # or http://127.0.0.1:8080/v1
    export SVESHT_API_KEY=...                             # leave unset for a local server
    export SVESHT_MODEL=<model name>

    python3 svesht/pipeline/translate.py source.md --out svesht/content/translated \\
        --source-id who-first-aid-2011 --license "CC BY-NC-SA 3.0 IGO" \\
        --source-url https://example.org/original.pdf

    python3 svesht/pipeline/translate.py source.md --out build/x --dry-run   # no model: tests the plumbing

Rules this script enforces
- A section whose numbers differ from the source is retried once with the differences
  spelled out. If it still differs, the English section is kept in place of the
  translation, marked for review. A wrong dose is never written as if it were checked.
- Every output says it is a machine translation and names its source and licence.

Only the standard library is used.
"""
import argparse
import csv
import datetime
import json
import os
import re
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from numcheck import compare  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PROMPT_PATH = os.path.join(HERE, "..", "prompts", "translate.md")
GLOSSARY_PATH = os.path.join(HERE, "glossary.csv")
MAX_SECTION_CHARS = 6000
NOTICE_BG = (
    "> **Машинен превод, непроверен от специалист.** Този текст е преведен автоматично от "
    "оригинала, посочен в края на страницата. При съмнение вижте оригинала. При спешен случай се обадете на 112."
)
REVIEW_BG = "> **Този раздел не е преведен:** автоматичната проверка на числата не премина. Оригиналният текст е запазен."


def split_sections(text):
    """Split on Markdown headings, then on blank lines when a section is too long."""
    parts, current = [], []
    for line in text.splitlines(keepends=True):
        if re.match(r"^#{1,6}\s", line) and current:
            parts.append("".join(current))
            current = []
        current.append(line)
    if current:
        parts.append("".join(current))

    sections = []
    for part in parts:
        if len(part) <= MAX_SECTION_CHARS:
            sections.append(part)
            continue
        chunk = ""
        for para in re.split(r"(\n\s*\n)", part):
            if len(chunk) + len(para) > MAX_SECTION_CHARS and chunk.strip():
                sections.append(chunk)
                chunk = ""
            chunk += para
        if chunk.strip():
            sections.append(chunk)
    return [s for s in sections if s.strip()]


def load_glossary(path, text):
    """Glossary rows whose English term occurs in this section, as prompt lines."""
    if not os.path.exists(path):
        return ""
    lines, lower = [], text.lower()
    with open(path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            term = (row.get("en") or "").strip()
            if term and term.lower() in lower:
                note = f" ({row['note'].strip()})" if (row.get("note") or "").strip() else ""
                lines.append(f"- {term} -> {row['bg'].strip()}{note}")
    return "\n".join(lines)


EMERGENCY = re.compile(r"(?<!\d)9-?1-?1(?!\d)")


def for_check(section):
    """The source as the number check should see it: the prompt replaces 911 with 112."""
    return EMERGENCY.sub("112", section)


# A translator's note: added text, marked, that is not part of the source. Used for a number that only works abroad (a US
# poison centre): the number stays as written and a note beside it gives Bulgaria's. The note may hold 112 and nothing else.
# 911 itself is translated as 112, never kept (D10).
TRANSLATOR_NOTE = re.compile(r"\s*\((?:Бел\. прев\.|Бележка на преводача):[^)]*\)")
NOTE_112 = "(Бел. прев.: в България се обадете на 112.)"


def check_with_notes(section, translation):
    """compare() for a translation that keeps the source's 911 and adds marked notes. The notes are taken out and compared
    with the source as written; a note that holds any number but 112 fails. When the translation has no 911, the source
    is read as the prompt asks (911 as 112). Returns (report, notes)."""
    notes = [m.group(0).strip() for m in TRANSLATOR_NOTE.finditer(translation)]
    body = TRANSLATOR_NOTE.sub("", translation)
    report = compare(section if EMERGENCY.search(body) else for_check(section), body)
    stray = [n for n in notes if re.findall(r"\d+", n) not in ([], ["112"])]
    if stray:
        report = dict(report, ok=False, note_numbers=stray)
    return report, notes


def call_model(system, user, dry_run=False):
    if dry_run:
        return for_check(user.split("<<<SOURCE\n", 1)[1].rsplit("\nSOURCE>>>", 1)[0])
    base = os.environ.get("SVESHT_API_BASE", "").rstrip("/")
    model = os.environ.get("SVESHT_MODEL", "")
    if not base or not model:
        raise SystemExit("Set SVESHT_API_BASE and SVESHT_MODEL (see the top of this file).")
    body = json.dumps({
        "model": model,
        "temperature": 0,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
    }).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if os.environ.get("SVESHT_API_KEY"):
        headers["Authorization"] = "Bearer " + os.environ["SVESHT_API_KEY"]
    request = urllib.request.Request(base + "/chat/completions", data=body, headers=headers)
    with urllib.request.urlopen(request, timeout=600) as response:
        data = json.load(response)
    return data["choices"][0]["message"]["content"].strip("\n") + "\n"


def describe(report):
    lines = []
    for item in report["missing"]:
        lines.append(f"- the source has {item['value']} {item['unit']}".rstrip() + ", your translation does not")
    for item in report["added"]:
        lines.append(f"- your translation has {item['value']} {item['unit']}".rstrip() + ", the source does not")
    for item in report["unit_changed"]:
        lines.append(f"- {item['value']} is '{item['source_unit']}' in the source but '{item['translation_unit']}' in your translation")
    return "\n".join(lines)


def translate_section(system, section, dry_run):
    glossary = load_glossary(GLOSSARY_PATH, section)
    user = ""
    if glossary:
        user += "Glossary for this section (use these exact Bulgarian terms):\n" + glossary + "\n\n"
    user += "Translate this section into Bulgarian.\n<<<SOURCE\n" + section + "\nSOURCE>>>"
    attempts = 1
    out = call_model(system, user, dry_run)
    report = compare(for_check(section), out)
    if not report["ok"]:
        attempts = 2
        retry = (user + "\n\nYour previous translation changed these quantities:\n" + describe(report)
                 + "\nTranslate again. Keep every number, unit and range exactly as in the source.")
        out = call_model(system, retry, dry_run)
        report = compare(for_check(section), out)
    return out, report, attempts


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source")
    ap.add_argument("--out", required=True)
    ap.add_argument("--source-id", default="")
    ap.add_argument("--source-url", default="")
    ap.add_argument("--license", default="")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    with open(args.source, encoding="utf-8") as f:
        text = f.read()
    with open(PROMPT_PATH, encoding="utf-8") as f:
        system = f.read()

    name = os.path.splitext(os.path.basename(args.source))[0]
    os.makedirs(args.out, exist_ok=True)
    sections = split_sections(text)
    body, rows = [], []
    for i, section in enumerate(sections, 1):
        out, report, attempts = translate_section(system, section, args.dry_run)
        if report["ok"]:
            body.append(out)
        else:
            body.append(REVIEW_BG + "\n\n" + section)
        rows.append({"section": i, "chars": len(section), "attempts": attempts, **report})
        print(f"section {i}/{len(sections)}: {'ok' if report['ok'] else 'KEPT IN ENGLISH'}", file=sys.stderr)

    today = datetime.date.today().isoformat()
    front = "\n".join([
        "---",
        f"source_id: {args.source_id or name}",
        f"source_url: {args.source_url}",
        f"license: {args.license}",
        "language: bg",
        "translation: machine",
        f"model: {'dry-run' if args.dry_run else os.environ.get('SVESHT_MODEL', '')}",
        f"translated_on: {today}",
        "reviewed_by: ",
        "---",
        "",
        NOTICE_BG,
        "",
        "",
    ])
    with open(os.path.join(args.out, name + ".bg.md"), "w", encoding="utf-8") as f:
        f.write(front + "\n".join(part.rstrip("\n") + "\n" for part in body))
    summary = {
        "source": args.source,
        "sections": len(rows),
        "failed": [r["section"] for r in rows if not r["ok"]],
        "spelled_out": [r["section"] for r in rows if r["spelled_out_warning"]],
        "detail": rows,
    }
    with open(os.path.join(args.out, name + ".report.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(f"{len(rows)} sections, {len(summary['failed'])} kept in English, "
          f"{len(summary['spelled_out'])} with spelled-out quantities to read by eye", file=sys.stderr)
    return 1 if summary["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
