#!/usr/bin/env python3
"""Assemble a hand-made translation the way translate.py would (used for the Phase 0 guides, translated without an API).

    python3 svesht/pipeline/manual_translate.py svesht/content/source/<id>.md svesht/content/translated/sections/<id> \
        --out svesht/content/translated --source-id <id> --source-url <url> --license "<licence>" --credit "<Bulgarian credit>"

<dir>/<n>.bg.md holds the translation of section n, as svesht/pipeline/translate.py's split_sections numbers them.
Each section goes through the same number check as translate.py. A section that fails is written in English with the
review notice, never with a number fixed up. Output: <name>.bg.md and <name>.report.json in the same shape translate.py writes.
"""
import argparse
import datetime
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from translate import split_sections, check_with_notes, NOTICE_BG, REVIEW_BG  # noqa: E402

MODEL = "claude (manual Phase 0 run)"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source")
    ap.add_argument("sections_dir")
    ap.add_argument("--out", required=True)
    ap.add_argument("--source-id", default="")
    ap.add_argument("--source-url", default="")
    ap.add_argument("--license", default="")
    ap.add_argument("--credit", default="", help="credit line in Bulgarian, shown on every page (make_library.py footer)")
    args = ap.parse_args()

    with open(args.source, encoding="utf-8") as f:
        sections = split_sections(f.read())
    name = os.path.splitext(os.path.basename(args.source))[0]
    os.makedirs(args.out, exist_ok=True)
    body, rows = [], []
    for i, section in enumerate(sections, 1):
        path = os.path.join(args.sections_dir, f"{i}.bg.md")
        if not os.path.exists(path):
            sys.exit(f"missing translation for section {i}: {path}")
        with open(path, encoding="utf-8") as f:
            out = f.read()
        report, notes = check_with_notes(section, out)
        body.append(out if report["ok"] else REVIEW_BG + "\n\n" + section)
        rows.append({"section": i, "chars": len(section), "attempts": 1, "translator_notes": notes, **report})
        print(f"section {i}/{len(sections)}: {'ok' if report['ok'] else 'KEPT IN ENGLISH'} "
              f"({report['source_count']} quantities in source, {report['translation_count']} in translation)"
              + (f" missing={report['missing']} added={report['added']} unit_changed={report['unit_changed']}" if not report["ok"] else ""))

    front = "\n".join([
        "---",
        f"source_id: {args.source_id or name}",
        f"source_url: {args.source_url}",
        f"license: {args.license}",
        "language: bg",
        "translation: machine",
        f"model: {MODEL}",
        f"translated_on: {datetime.date.today().isoformat()}",
        "reviewed_by: ",
        f"credit: {args.credit}",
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
        "translator_notes": [r["section"] for r in rows if r["translator_notes"]],
        "model": MODEL,
        "detail": rows,
    }
    with open(os.path.join(args.out, name + ".report.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(f"{len(rows)} sections, {len(summary['failed'])} kept in English, {len(summary['spelled_out'])} with spelled-out quantities to read by eye")
    return 1 if summary["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
