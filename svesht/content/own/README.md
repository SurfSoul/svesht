# Свещ's own guides

Guides written by Свещ in Bulgarian (D11), for general survival and preparedness skills. They are original text, never
copied from a source. Every number and every safety-critical step is checked against a source, preferably a Bulgarian
institution, and recorded in a claims file.

## Files

For a guide with id `own-<topic>`:

- `own-<topic>.md`: the guide. It has a front-matter block, then the Markdown.
- `own-<topic>.claims.csv`: one row for every number or safety-critical statement in the guide.
- A row in `svesht/content/sources.csv`:
  - `publisher` Свещ
  - `license` "Свещ original text"
  - `status` `draft`, then `approved` once a person has read the guide and its claims

### Front matter

```
---
source_id: own-<topic>
written_on: 2026-12-16
written_by: who wrote it
reviewed_by:              (empty until a specialist has read it)
---
```

### The guide

- One topic. Short sections under `##` headings. Steps as lists. Tables kept whole. Polite plural imperative.
- Each safety-critical step stands on its own: the condition goes in the same line as the number ("2–3 капки белина с до 5% хлор на 1 литър"), because Chat may quote that line alone.
- Metric units only. 112 for emergencies, and Bulgarian services by name (РЗИ, ВиК, ГДПБЗН).
- Bulgarian institutions first, after a real search. Where none gives a fact, a European or international public body may (EU bodies, UK NHS/FSA/FSS, German BBK/BfR, WHO, IFRC), and a US institution only when nothing else does, listed for the owner (D11). The page footer lists Bulgarian sources first, then the others, labelled.
- Nothing copied: write it in your own words. Translate a passage only where its licence allows (EU CC BY 4.0, UK Open Government Licence), and note that licence in claims.csv.
- Where the sources disagree or are missing, leave the figure out and list it as an open question in the claims file. Never guess.

### claims.csv

| column | what |
| --- | --- |
| `claim` | number of the claim (c1, c2, …) |
| `value` | the quantity exactly as the guide writes it ("2 капки", "1 минута"), or empty for a safety step without a number |
| `statement` | the sentence it supports, shortened |
| `source_title`, `source_publisher`, `source_url` | where it was checked |
| `checked_on`, `checked_by` | when and by whom |
| `status` | `verified` (a Bulgarian institution says it), `international` (no Bulgarian institution says it after a real search; a European or international public body does, cited on the page, D11), or `unverified` (not found; the figure must not be in the guide), or `unofficial` (D24, the owner's call per guide: no institution says it; a trade or specialist site does, and the page says so under the guide). |
| `note` | anything a reviewer should know |

## What the build checks

`make_library.py --own svesht/content/own` builds a guide only when:
- its register row is `approved`
- every quantity in the guide (read with `numcheck.extract`) appears in the `value` of a `verified`, `international` or `unofficial` claim

A draft is left out. A number with no claim stops the build.

Every page says the text was written by Свещ, whether a specialist has reviewed it, and that it is not medical advice. The
footer lists the sources the numbers were checked against.
