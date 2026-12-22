# Свещ (Svesht)

Свещ ("candle") is a free, offline library in Bulgarian for people in Bulgaria: practical guides, Bulgarian Wikipedia, an offline map of Bulgaria, and an optional local AI (BgGPT) that answers from the library and links to its sources. It is a fork of [Lastbook](https://github.com/Immortal-Protocols/lastbook) (MIT). No accounts, no telemetry, no charge.

Owner: Deyan Ivanov. Public-good project, no revenue.

## Read first, every session

1. `svesht/docs/STATE.md`: where the work stands and what is next. Trust it over this file when they disagree.
2. `svesht/docs/PROJECT_BRAIN.md`: what the project is, the decisions that shape it, and the rules below in full.
3. `svesht/docs/UPSTREAM.md`: where things are in the Lastbook code and what Свещ changes.

At the end of a session, update `STATE.md` and add any decision to `svesht/docs/DECISIONS.md`. The procedure is in `.claude/skills/svesht-session/SKILL.md`.

## Rules that do not bend

- **A wrong number is the worst bug.** No translated document ships unless `svesht/pipeline/numcheck.py` passed on every section. A section that fails stays in English, marked. Never edit a number in a translation by hand to make the check pass; fix the cause.
- **Nothing ships without a licence.** A document goes into the library only when its row in `svesht/content/sources.csv` has `status: approved`. `make_library.py` enforces this. Unclear means no.
- **Every machine translation says so.** The notice, the source link and the licence stay on every translated page.
- **112.** The emergency number shown to users is 112. Any 911 left in user-facing text is a bug.
- **The app stays offline and private.** Upstream opens no listening port, has one module that may use the network (`engine/setup/download.py`), and scans builds for anything else. That module runs only when a person presses „Изтегляне“ on the „Добавки“ page, for the files they ticked (D29). Do not add network calls, analytics, or remote assets.
- **The AI answers from the library.** Do not loosen the citation rules in `assistant.py`. The assistant is not a doctor and says so.

## Working in this repo

- Everything Свещ adds lives under `svesht/`, plus `translations/desktop/bg.json`. Change upstream files as little as possible and list every changed upstream file in `svesht/docs/UPSTREAM.md`, so merges from upstream stay cheap.
- Prefer contributing a change upstream (Bulgarian locale, `content/emergency/BG.json`, Bulgaria map support) over carrying it in the fork.
- Upstream code style is dense and heavily commented with reasons. Match it in upstream files. Code under `svesht/` uses the standard library only unless there is a strong reason.
- Run before committing:
  - `python3 -m unittest svesht/pipeline/test_numcheck.py`
  - `python3 svesht/pipeline/check_catalog.py translations/desktop/en.json translations/desktop/bg.json`
  - upstream's own tests when you touched upstream files (see `CONTRIBUTING.md`)
- Bulgarian wording: polite plural imperative (Изберете, Опитайте отново), no capitalised "Вие", "ИИ" for AI, „…“ for quotes. Terms are fixed in `svesht/docs/WORDING.md` and `svesht/pipeline/glossary.csv`.
- Write docs and commit messages in English. User-facing text is Bulgarian.

## Procedures

- Start, resume or wrap up a session: `.claude/skills/svesht-session/SKILL.md`
- Translate a source document: `.claude/skills/svesht-translate/SKILL.md`
- Vet a source's licence and add it to the register: `.claude/skills/svesht-source-vetting/SKILL.md`
