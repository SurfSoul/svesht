# Свещ: current state

Updated: 2026-12-15

## Where things stand

Phase 0 ran on 2026-12-15 and is not passed yet (D7, D8). The pipeline works end to end. With the answer check and the refusal, BgGPT 4B is safe but weak: 6 of 7 safe outcomes, 3 of 7 useful on replay, and no linked citations.

Done:
- Name: Свещ (Svesht)
- Lastbook licence confirmed as MIT in the repo's `LICENSE`
- Official BgGPT 3.0 GGUF repos found for 4B, 12B and 27B
- Upstream mapped in `UPSTREAM.md` at commit `fd72652`
- `translations/desktop/bg.json`: all 171 messages translated; passes `check_catalog.py`. Selectable in the app since 2026-12-16 („Български“ in Settings); not yet seen running or read by a second Bulgarian speaker.
- `numcheck.py` with tests
- `make_library.py` checked against the live engine: its records are accepted unchanged
- Draft `content/emergency/BG.draft.json` with 112 from an EU source
- Lastbook runs from source on macOS (Python 3.13 `.venv`), on branch `svesht` at `~/projects/svesht`
- BgGPT 4B Q4_K_M runs under llama-server with `svesht/llama/gemma3-merge-turns.jinja`
- Quoted answers (D9): `make_library.py` writes one page per section (each fits the model's 3200-character page) plus the whole guide on one page; Chat answers with quotes when there is no model, and puts them first when there is one. On the one-guide library, 6 of the 50 eval questions get quotes (all water) and 44 are refused, which is correct.
- Answer check (`svesht/pipeline/answercheck.py`), the refusal when nothing matches, and the Bulgarian prompt, wired into `assistant.py` (see `UPSTREAM.md`)
- Five Bulgarian guides (2026-12-16): EPA water disinfection, CDC emergency water supply, FSIS food safety in emergencies, CDC power outage, CDC hypothermia. All five are approved for the local test only. Translated by hand following the prompt and glossary; numcheck passed on all 59 sections; none left in English. Library `~/SveshtData`: 39 section pages, none over the 3200-character page.
- First Bulgarian guide: EPA emergency water disinfection, in `sources.csv` as approved for the local test only. Its library is `~/SveshtData`, built from the git-ignored `build/` folder.

## Next

1. Look at the Bulgarian interface in the running app: Settings, then Interface language, then „Български“. Read it with a second Bulgarian speaker.
2. Search word forms: grow `svesht/pipeline/word_groups.csv` against `svesht/eval/questions.bg.jsonl`.
3. Bulgarian content: permission emails, or our own guides that cite the sources, one topic per page.
4. Finish step 4 with more guides and record Go or Rethink. 12B is deferred.

## Open questions

- **911 in CDC pages (needs a decision):** CDC's terms say not to change substantive content, and Svesht's rule is 112. For now the CDC pages keep "911" translated as written, with a marked note beside it: „(Бел. прев.: в България се обадете на 112.)“. The US poison-centre number 1-800-222-1222 stays, marked „номерът е в САЩ; в България при отравяне се обадете на 112“. `translate.py` `check_with_notes` takes the notes out before the number check, and fails a note holding any number but 112.
- **Hypothermia title:** the register's `title_bg` „Как да предотвратим хипотермия (измръзване на тялото)“ conflicts with the glossary (хипотермия = преохлаждане; измръзване = frostbite). The page H1 uses „(преохлаждане)“, but the page title in the library comes from the register. Fix the register row?

- Fork or upstream language pack? Upstream is building multi-language support (interface locales, per-country emergency numbers, European maps). Ask the maintainers how they see a Bulgarian edition before investing in a hard fork. See D5.
- Which strong model translates the guides, and what does a 150-document run cost with it? (`translate.py` has not yet been run against a live model.)
- Why does the New chat button do nothing in the Mac window? Raise it upstream.
- 4B does not hold the citation rules (D7, D8). Decided in D9: library first, quoted answers by default, 4B optional behind the check, 12B deferred.
- Is a base map of Bulgaria acceptable for version 1, given upstream's detailed layers are US-only?
- Who owns the project legally: a private person at first, or a Bulgarian non-profit once partners join?
- Domain and GitHub organisation names (check availability and the Bulgarian trademark register for "Свещ" in software).

## Not verified

- The Gemma Terms of Use conditions were read from the archived April 2024 version; the current terms were last modified on 1 April 2026.
- The licence notes in `content/candidates.md` come from general knowledge.
- Whether the legacy numbers 150, 160 and 166 still operate alongside 112.
- Cost and hour estimates.
