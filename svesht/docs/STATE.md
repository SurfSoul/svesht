# Свещ: current state

Updated: 2026-12-15

## Where things stand

Phase 0 ran on 2026-12-15 and is not passed yet (D7). The pipeline works end to end. BgGPT 4B is not yet acceptable as the answerer.

Done:
- Name: Свещ (Svesht)
- Lastbook licence confirmed as MIT in the repo's `LICENSE`
- Official BgGPT 3.0 GGUF repos found for 4B, 12B and 27B
- Upstream mapped in `UPSTREAM.md` at commit `fd72652`
- `translations/desktop/bg.json`: all 171 messages translated; passes `check_catalog.py`. Not yet shown in the running app, because Bulgarian is not in upstream's language list.
- `numcheck.py` with tests
- `make_library.py` checked against the live engine: its records are accepted unchanged
- Draft `content/emergency/BG.draft.json` with 112 from an EU source
- Lastbook runs from source on macOS (Python 3.13 `.venv`), on branch `svesht` at `~/projects/svesht`
- BgGPT 4B Q4_K_M runs under llama-server with `svesht/llama/gemma3-merge-turns.jinja`
- Answer check (`svesht/pipeline/answercheck.py`), the refusal when nothing matches, and the Bulgarian prompt, wired into `assistant.py` (see `UPSTREAM.md`)
- First Bulgarian guide: EPA emergency water disinfection, in `sources.csv` as approved for the local test only. Its library is `~/SveshtData`, built from the git-ignored `build/` folder.

## Next

1. Retest on BgGPT 4B with the answer check, the refusal, the whole-page change and the Bulgarian prompt in place (all wired in on 2026-12-15, not yet run with a model). Run it only when the owner is ready; the Mac runs hot.
2. Keep the bleach table whole for the model: the 3200-character page cap cuts it.
3. Compare against BgGPT 12B (7.3 GB) when the disk space and the Mac's heat allow it.
4. Then finish step 4 with the other four guides and record Go or Rethink.

## Open questions

- Fork or upstream language pack? Upstream is building multi-language support (interface locales, per-country emergency numbers, European maps). Ask the maintainers how they see a Bulgarian edition before investing in a hard fork. See D5.
- Which strong model translates the guides, and what does a 150-document run cost with it? (`translate.py` has not yet been run against a live model.)
- Why does the New chat button do nothing in the Mac window? Raise it upstream.
- 4B does not hold the citation rules (D7). Is 12B enough, or is an answer-side check needed whatever the model?
- Is a base map of Bulgaria acceptable for version 1, given upstream's detailed layers are US-only?
- Who owns the project legally: a private person at first, or a Bulgarian non-profit once partners join?
- Domain and GitHub organisation names (check availability and the Bulgarian trademark register for "Свещ" in software).

## Not verified

- The Gemma Terms of Use conditions were read from the archived April 2024 version; the current terms were last modified on 1 April 2026.
- The licence notes in `content/candidates.md` come from general knowledge.
- Whether the legacy numbers 150, 160 and 166 still operate alongside 112.
- Cost and hour estimates.
