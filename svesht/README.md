# Свещ starter kit

Everything needed to start Свещ (Svesht): a free, offline library in Bulgarian with an optional local AI, forked from [Lastbook](https://github.com/Immortal-Protocols/lastbook).

Prepared on 15 December 2026 from Lastbook at commit `fd72652` (app version 1.1.27). The kit adds files and overwrites nothing upstream.

## How to use it

1. Fork and clone Lastbook (see `svesht/docs/PHASE0.md`, step 1).
2. Unzip this kit into the repo root.
3. Run the checks:
   ```bash
   python3 -m unittest svesht/pipeline/test_numcheck.py
   python3 svesht/pipeline/check_catalog.py translations/desktop/en.json translations/desktop/bg.json
   ```
4. Follow `svesht/docs/PHASE0.md`.

## What is in it

| Path | What it is |
| --- | --- |
| `CLAUDE.md` | Project context and rules for AI coding sessions |
| `svesht/docs/STATE.md` | Where the work stands and what is next |
| `svesht/docs/PROJECT_BRAIN.md` | What the project is, principles, scope, hard parts |
| `svesht/docs/DECISIONS.md` | Decision log |
| `svesht/docs/ROADMAP.md` | Phases, dates, checklists |
| `svesht/docs/PHASE0.md` | Runbook for the first weekend |
| `svesht/docs/UPSTREAM.md` | Map of the Lastbook code and what Свещ changes |
| `svesht/docs/LICENSING.md` | MIT, Gemma terms, GPL components, content licences |
| `svesht/docs/WORDING.md` | Bulgarian voice and fixed terms |
| `.claude/skills/` | Three project skills that load only in this repository: session, translate, source vetting |
| `svesht/prompts/` | Translation prompt, verification prompt, Bulgarian assistant prompt |
| `svesht/pipeline/numcheck.py` | Compares numbers and units between source and translation; tested |
| `svesht/pipeline/translate.py` | Translates a document section by section and gates it on the number check |
| `svesht/pipeline/make_library.py` | Turns translations into a library folder the engine can index |
| `svesht/pipeline/check_catalog.py` | Checks `bg.json` against `en.json` |
| `svesht/pipeline/pictures.py` | Puts the step-by-step drawings under their lines in a guide's page; their colours for screen and print |
| `svesht/content/pictures/` | The drawings: `draw.py` draws them, `pictures.json` pairs each with one line of a guide (see its README) |
| `svesht/pipeline/add_wikipedia.py` | Puts a downloaded Bulgarian Wikipedia file (Kiwix ZIM) into the library; no network |
| `svesht/pipeline/glossary.csv` | English to Bulgarian terms for translation |
| `svesht/content/sources.csv` | Source register (one example row) |
| `svesht/content/candidates.md` | Sources worth vetting first |
| `svesht/content/emergency/BG.draft.json` | Draft emergency numbers in upstream's format |
| `svesht/eval/questions.bg.jsonl` | 50 Bulgarian test questions |
| `svesht/eval/everyday.bg.txt`, `must_refuse.bg.txt` | Everyday wordings Chat should answer, and questions it must refuse |
| `svesht/eval/run_eval.py` | Runs the quoted-answer mode over any of these lists, with no model |
| `svesht/pipeline/word_groups.csv`, `phrases.csv`, `emergencies.csv` | Word forms and synonyms, everyday phrases, and emergency triggers for Chat |
| `translations/desktop/bg.json` | Bulgarian interface catalogue, all 171 messages |
| `NOTICE.gemma.txt` | Placeholder for the notice the Gemma terms require |

## What has and has not been tested

- `numcheck.py`: unit tests pass.
- `bg.json`: same keys and placeholders as upstream's `en.json`. Not yet seen in the running app, and not yet read by a second Bulgarian speaker.
- `translate.py`: run in `--dry-run` and with a simulated wrong dose. Not run against a real model.
- `make_library.py`: written from reading `engine/library.py`. Not run against the live engine.
- Upstream facts in `UPSTREAM.md`: read from the code, not from running it.
