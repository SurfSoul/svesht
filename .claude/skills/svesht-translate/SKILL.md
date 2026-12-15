---
name: svesht-translate
description: Use when translating a source document into Bulgarian for Свещ (Svesht), or when checking, fixing or re-running a translation. Covers extraction, the translate and number-check pipeline, the verify pass, and what to do when a section fails.
---

# Translating a document for Свещ

Свещ ships machine-translated safety, health and repair guides to people who may act on them in an emergency. A mistranslated dose or a lost "do not" can hurt someone, so the procedure is built around not shipping one. Speed and coverage come second.

Work in the Свещ repo. The tools are in `svesht/pipeline/`, the prompts in `svesht/prompts/`.

## Before translating

1. The source must have a row in `svesht/content/sources.csv` with `status: approved`. If it does not, stop and run the source-vetting procedure first. `make_library.py` refuses unapproved sources, so translating one is wasted work.
2. Check `translation_allowed` and `conditions` in that row. Some licences require a specific disclaimer or attribution wording; note it for the final step.

## 1. Extract to Markdown

Put the source text in `build/source/<source_id>.md`. The `source_id` is the row's `id`: lower-case letters, digits and hyphens.

- Keep the document's structure: headings at their levels, numbered and bulleted lists, tables as Markdown tables.
- Keep every number, unit and warning exactly as printed. Do not tidy, convert units, or fix apparent mistakes.
- Remove running headers and footers, page numbers, and hyphenation at line ends.
- Where a figure carries information the text does not repeat (a dosing chart, a wiring diagram), add a line saying so: `[Figure: dosing chart by weight, see the original, page 14]`. Do not describe numbers from an image you cannot read reliably.
- For scanned PDFs with poor text, stop and tell the person. OCR errors in numbers are exactly the failure this project cannot afford.

## 2. Translate and check numbers

```bash
export SVESHT_API_BASE=... SVESHT_API_KEY=... SVESHT_MODEL=...
python3 svesht/pipeline/translate.py build/source/<id>.md --out build/translated \
    --source-id <id> --source-url <url> --license "<licence>"
```

The script translates section by section with `svesht/prompts/translate.md` and the matching rows of `svesht/pipeline/glossary.csv`, then runs `numcheck.py` on each section. A section whose numbers differ is retried once with the differences listed. If it still differs, the English section is kept in the output, marked, and listed under `failed` in `<id>.report.json`.

When translating directly instead of through the script, apply the same prompt and glossary, and run the check yourself on every section:

```bash
python3 svesht/pipeline/numcheck.py source_section.txt translated_section.txt
```

## 3. Read the report

Open `build/translated/<id>.report.json`.

- `failed`: sections kept in English. For each, read `missing`, `added` and `unit_changed` and find the cause:
  - The model converted units or added a metric equivalent. Fix by retranslating that section; the prompt forbids conversion.
  - The model merged or split a range, or dropped a sentence. Retranslate that section.
  - The check misread something that is not a quantity (a date, a page reference, a product code). Confirm by eye that the translation is right, then improve `numcheck.py` and add a test for the case. Do not hand-edit numbers to make the check pass.
  - The source itself is inconsistent. Leave the section in English and note it in the source register.
- `spelled_out`: sections where the source writes a quantity in words ("two tablets"). The check cannot see those. Read each one against the source.

## 4. Verify meaning

Run `svesht/prompts/verify.md` on each translated section together with its source. This is required for first aid, medicines, water treatment, food preservation, electricity, gas and fuels. It looks for what the number check cannot see: reversed negation, a right number attached to the wrong thing, softened warnings, missing steps, wrong terms, swapped directions.

- Any `critical` or `major` issue: apply the fix, rerun `numcheck.py` on the section, and verify again.
- Three rounds without a pass: keep the section in English, marked, and record it.

## 5. Update the glossary

When a term was translated inconsistently or wrongly, add it to `svesht/pipeline/glossary.csv` (`en,bg,note`) and, for interface or recurring terms, to `svesht/docs/WORDING.md`. Retranslate the sections that used the old term.

## 6. Build and look

```bash
python3 svesht/pipeline/make_library.py --translated build/translated \
    --sources svesht/content/sources.csv --data ~/SveshtData
LASTBOOK_LIBRARY=~/SveshtData/library-data python3 engine/library.py build
```

Open the document in the app. Check that the translation notice is at the top, the source, publisher and licence are at the bottom, tables and lists survived, and a search for a word from the text finds it.

## What never to do

- Ship a section whose number check failed as if it were translated.
- Edit a number, unit or range in a translation by hand to match the source without understanding why it differed.
- Translate numbers from memory of what the right dose "should" be.
- Remove the machine-translation notice, the source link or the licence.
- Translate a source that is not approved in the register.

## Reporting back

Say how many sections were translated, how many were kept in English and why, which sections have spelled-out quantities that were read by eye, what the verify pass found, and what was added to the glossary.
