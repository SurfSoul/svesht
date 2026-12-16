# Phase 0 runbook: proof of concept

Goal: BgGPT answers a Bulgarian question from a Bulgarian guide inside the app, with a citation. Budget: one weekend. Write down how long each step takes and what broke; that record decides whether the roadmap holds.

Commands assume macOS or Linux. Paths and versions come from the Lastbook README at the commit named in `UPSTREAM.md`; check them against the current README if something fails.

## 1. Fork and set up (1 hour)

1. Fork `Immortal-Protocols/lastbook` on GitHub into your account or a new organisation.
2. Clone it and add upstream:
   ```bash
   git clone git@github.com:<you>/svesht.git && cd svesht
   git remote add upstream https://github.com/Immortal-Protocols/lastbook.git
   git checkout -b svesht
   ```
3. Unzip the starter kit into the repo root. It adds `CLAUDE.md`, `NOTICE.gemma.txt`, `.claude/skills/`, `svesht/` and `translations/desktop/bg.json`, and overwrites nothing upstream.
4. Run the kit's checks:
   ```bash
   python3 -m unittest svesht/pipeline/test_numcheck.py
   python3 svesht/pipeline/check_catalog.py translations/desktop/en.json translations/desktop/bg.json
   ```
5. Commit: `Add Свещ starter kit`.

## 2. Run Lastbook as it is (1 to 2 hours, mostly download)

```bash
python3 -m venv .venv
.venv/bin/pip install -r packaging/requirements_macos.txt     # Windows: packaging/requirements_app.txt
.venv/bin/python app/main.py
```

Let Setup download the **Small** library (about 7.7 GB). Skip the local AI: its model is about 17 GB and is not the one Свещ will use. Note the data folder Setup chose; the steps below call it `$LB`.

Check: guides open, search works, the map shows.

## 3. Run BgGPT and point the app at it (1 hour)

INSAIT publishes official GGUF files: `INSAIT-Institute/BgGPT-Gemma-3-4B-IT-GGUF` and the 12B equivalent. Check the repo's file list for the exact file name; the 27B repo uses the pattern `BgGPT-Gemma-3-27B-IT-Q4_K_M.gguf`.

With llama.cpp:

```bash
llama-server -hf INSAIT-Institute/BgGPT-Gemma-3-4B-IT-GGUF:Q4_K_M --port 8080 --ctx-size 16384
```

Or with Ollama: `ollama run hf.co/INSAIT-Institute/BgGPT-Gemma-3-4B-IT-GGUF:Q4_K_M` (serves on port 11434).

In the app: Settings, Library and local AI, **Use a model server on this computer**, enter `127.0.0.1:8080` (or `:11434`), choose the model.

Ask in Chat, in Bulgarian, against the English library:

- Как да пречистя вода за пиене?
- Какво да правя при силно кървене?
- Как да съхранявам храна без хладилник?

Record for each: did it answer in Bulgarian, did it cite sources, was the answer faithful to the cited page, how long did it take. Expect retrieval to be weak here, because a Bulgarian question shares no keywords with English pages. That is the reason for step 4.

If the 4B model ignores the citation rules or mixes languages, try 12B before concluding anything.

## 4. Build a small Bulgarian library (3 to 4 hours)

1. Pick five short guides whose licence clearly allows translation (US government publications are the simplest start). Add each to `svesht/content/sources.csv` with `status: approved` after the vetting procedure.
2. Extract each to Markdown in `svesht/content/source/<id>.md`. Keep headings, lists and tables.
3. Translate:
   ```bash
   export SVESHT_API_BASE=... SVESHT_API_KEY=... SVESHT_MODEL=...
   for f in svesht/content/source/*.md; do
     id=$(basename "$f" .md)
     python3 svesht/pipeline/translate.py "$f" --out svesht/content/translated --source-id "$id"
   done
   ```
   Read each `svesht/content/translated/<id>.report.json`. A section listed under `failed` stayed in English; find out why before moving on.
4. Build the library and index:
   ```bash
   python3 svesht/pipeline/make_library.py --translated svesht/content/translated \
       --sources svesht/content/sources.csv --data ~/SveshtData
   LASTBOOK_LIBRARY=~/SveshtData/library-data .venv/bin/python engine/library.py build
   LASTBOOK_LIBRARY=~/SveshtData/library-data .venv/bin/python engine/library.py search 'вода'
   ```
5. Open it: `.venv/bin/python app/main.py --data ~/SveshtData`

`make_library.py` was written from reading `engine/library.py` and has not been run against the live engine. If the builder rejects the manifest or the pages do not show, fix the script first and note what the engine needed.

## 5. Ask the test questions (1 to 2 hours)

Use the first ten questions in `svesht/eval/questions.bg.jsonl` that your five guides can answer. For each, record:

| Question | Right page retrieved | Answer correct | Cited | Bulgarian is natural | Seconds |
| --- | --- | --- | --- | --- | --- |

Try word forms on purpose ("вода", "водата", "води") to see how much the missing stemmer costs.

## 6. Decide (30 minutes)

Write the result in `svesht/docs/DECISIONS.md` and update `STATE.md`.

Go, if: the app runs from source, BgGPT answers in Bulgarian with citations from Bulgarian pages, and nothing took more than twice its budget.

Rethink, if: the fork is too entangled to adapt, the 4B and 12B models both fail the citation rules, or the library builder cannot take outside content without deep changes. The fallback is to keep the content pipeline and ship the translated library in a simpler reader, or as a Lastbook language pack contributed upstream.
