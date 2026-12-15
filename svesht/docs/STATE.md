# Свещ: current state

Updated: 2026-12-15

## Where things stand

Phase 0 has not started. The name is chosen, the starter kit exists, and the Lastbook code has been read (not run).

Done:
- Name: Свещ (Svesht)
- Lastbook licence confirmed as MIT in the repo's `LICENSE`
- Official BgGPT 3.0 GGUF repos found for 4B, 12B and 27B
- Upstream mapped in `UPSTREAM.md` at commit `fd72652`
- `translations/desktop/bg.json`: all 171 messages translated; passes `check_catalog.py`; not yet read in the running app or by a second Bulgarian speaker
- `numcheck.py` with tests; `translate.py` and `make_library.py` tested only in dry-run, without a model and without the live engine
- Draft `content/emergency/BG.draft.json` with 112 from an EU source

## Next

1. Phase 0, following `PHASE0.md`: fork, run from source, connect BgGPT as a model server, build a five-guide Bulgarian library, ask the test questions.
2. Record the go or no-go decision in `DECISIONS.md`.

## Open questions

- Fork or upstream language pack? Upstream is building multi-language support (interface locales, per-country emergency numbers, European maps). Ask the maintainers how they see a Bulgarian edition before investing in a hard fork. See D5.
- Which strong model translates the guides, and what does a 150-document run cost with it?
- Does BgGPT 4B hold the citation rules, or is 12B the realistic minimum?
- Is a base map of Bulgaria acceptable for version 1, given upstream's detailed layers are US-only?
- Who owns the project legally: a private person at first, or a Bulgarian non-profit once partners join?
- Domain and GitHub organisation names (check availability and the Bulgarian trademark register for "Свещ" in software).

## Not verified

- The Gemma Terms of Use conditions were read from the archived April 2024 version; the current terms were last modified on 1 April 2026.
- The licence notes in `content/candidates.md` come from general knowledge.
- Whether the legacy numbers 150, 160 and 166 still operate alongside 112.
- Cost and hour estimates.
