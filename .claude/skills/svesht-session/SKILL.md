---
name: svesht-session
description: Use when starting, resuming or wrapping up work on Свещ (Svesht), the free Bulgarian offline library forked from Lastbook. Loads the project brain and current state, and records decisions and next steps at the end.
---

# Свещ session

Свещ is a free, offline library in Bulgarian with an optional local AI (BgGPT), forked from Lastbook. The project keeps its memory in the repo, under `svesht/docs/`. This skill loads that memory at the start of a session and writes it back at the end, so no session depends on what a previous one remembered.

## At the start

1. Find the repo. If the working directory has no `svesht/docs/STATE.md`, ask where the Свещ repo is, or whether to work from the starter kit.
2. Read, in this order:
   - `svesht/docs/STATE.md`: where the work stands, what is next, open questions, what is unverified
   - `svesht/docs/PROJECT_BRAIN.md`: what the project is, principles, scope, known hard parts
   - `svesht/docs/DECISIONS.md`: the decision log
   - `CLAUDE.md`: the rules that do not bend
3. Read `svesht/docs/UPSTREAM.md` when the task touches Lastbook's own files, and `svesht/docs/ROADMAP.md` when the task is planning.
4. Run `git status` and `git log --oneline -10` and compare with `STATE.md`. If they disagree, say so and trust the repo.
5. Say in two or three sentences where the project stands and what the next step is, then ask what this session is for, unless the person already said.

## During the session

- Follow the rules in `CLAUDE.md`. The ones that matter most: no translated document ships without a passing number check; no document ships without an approved row in the source register; every machine translation is labelled; the emergency number is 112; the app stays offline.
- Keep Свещ's additions under `svesht/`. When an upstream file must change, add it to the table in `UPSTREAM.md` in the same commit.
- Before committing, run:
  - `python3 -m unittest svesht/pipeline/test_numcheck.py`
  - `python3 svesht/pipeline/check_catalog.py translations/desktop/en.json translations/desktop/bg.json`
- When something turns out differently from what the docs say (a path moved upstream, an estimate was wrong, a script did not work against the live engine), fix the doc in the same session.
- For translating a document use the svesht-translate procedure; for adding a source use svesht-source-vetting. Both are project skills in `.claude/skills/`.

## At the end

1. Update `svesht/docs/STATE.md`:
   - set the date
   - "Where things stand": what is done now, in plain facts
   - "Next": the next one to three concrete steps
   - "Open questions" and "Not verified": add new ones, remove settled ones
2. If a decision was made, add an entry to `svesht/docs/DECISIONS.md`: number, title, date, what, why, what it rules out. Record only what the person decided. A suggestion they did not confirm goes in as "proposed".
3. If the plan changed, tick or edit items in `svesht/docs/ROADMAP.md`.
4. Commit the doc changes with the work, or as `Update project state`.
5. Tell the person in a few lines what was done, what is next, and anything that needs their decision.

## Notes

- `STATE.md` is short on purpose. It holds status, not history; history is in git and `DECISIONS.md`.
- Write the docs in English. User-facing text is Bulgarian, in the voice fixed by `svesht/docs/WORDING.md`.
- Hour and cost figures in the docs are estimates. When real numbers exist (a translation run's cost, a phase's actual hours), replace the estimates.
