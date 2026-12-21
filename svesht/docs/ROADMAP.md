# Свещ: roadmap

Start: 15 December 2026. Target launch: 3 March 2027 (Liberation Day), with a week of slack before it. About 130 to 220 hours at 15 to 20 hours a week. Dates are targets, not commitments; `STATE.md` says where the work really is.

The estimate is higher than the first plan (100 to 175 hours) because reading the Lastbook code showed two things: the interface is only partly translatable today, and search has no Bulgarian stemming. Both are in Phase 1 and Phase 3 below.

| Phase | Target dates | Hours | Done when |
| --- | --- | --- | --- |
| 0. Proof of concept | 15 to 20 Dec 2026 | 8 to 12 | BgGPT answers a Bulgarian question from a Bulgarian guide inside the app, with a citation |
| 1. Foundations | 21 Dec to 10 Jan 2027 | 35 to 55 | The fork runs in Bulgarian with BgGPT as the model and its own download host |
| 2. Content | 11 to 31 Jan 2027 | 35 to 55 | 100 or more approved, number-checked guides from Bulgarian institutions or written by Свещ (D11), and Bulgarian topic files |
| 3. Wikipedia, map, search | 1 to 14 Feb 2027 | 25 to 45 | A person finds things in Bulgarian by keyword and on a map of Bulgaria, offline |
| 4. Packaging and launch | 15 Feb to 3 Mar 2027 | 25 to 45 | Signed installers, website, public repo, ten test users |

## Phase 0: proof of concept (this week)

Runbook: `PHASE0.md`. One question: does the fork run with BgGPT answering in Bulgarian from Bulgarian documents?

- [x] Fork Lastbook, clone, add the `upstream` remote, copy this kit in (local clone on branch `svesht`; no GitHub fork yet)
- [x] Run the app from source with the Small pack as the data folder (2026-12-15)
- [x] Start BgGPT 4B with `llama-server` or Ollama and select it in Setup as a model server (2026-12-15, D7)
- [x] Ask five questions in Bulgarian against the English library; note what the model does (D7, D8)
- [ ] Translate five short guides with `translate.py`; build a Bulgarian data folder with `make_library.py` and `engine/library.py build`
- [ ] Ask ten Bulgarian questions from `svesht/eval/questions.bg.jsonl`; record answers and citations
- [ ] Write the go or no-go decision in `DECISIONS.md`

**Decision at the end:** continue with the fork, or keep only the content pipeline and build a slimmer reader.

## Phase 1: foundations

- [ ] Register the domain; create the GitHub organisation and public repo
- [ ] Write to the Lastbook maintainers: introduce Свещ, offer the Bulgarian locale, `BG.json` and Bulgaria map work as pull requests
- [ ] Expose `bg` in the interface (three files, see `UPSTREAM.md`), regenerate catalogues, run upstream's i18n tests
- [ ] Have a second Bulgarian speaker read `bg.json` in the running app; fix wording in `WORDING.md` first, then the catalogue
- [ ] List the English strings still outside the catalogue (`web/*.js`, `web/*.html`); decide with upstream how to extend coverage; translate the chat headings together with the assistant prompt
- [ ] Rebrand: name, icon, window title, About page; keep upstream's copyright and licence notices
- [ ] Model: pin BgGPT 4B (default, optional) in `llm_local.py`; 12B only as an optional upgrade for strong machines, untested (D9); adjust the memory fit check and `CTX`; update `engine/setup/manifest.py`
- [ ] Assistant: install `svesht/prompts/system.bg.md` as the system prompt; keep the citation rules
- [ ] Downloads: own host, own manifest, TLS roots check passing; update the three network files
- [ ] Verify and finish `content/emergency/BG.json` from Bulgarian government sources (112, and whether 150, 160 and 166 still operate)
- [ ] Licence files: NOTICE for Gemma, copy of the Gemma Terms of Use shown at model download, clause in the app's terms; reread the Gemma Prohibited Use Policy
- [ ] Remove or localise US-only parts: buying guide, US state picker, NOAA references

## Phase 2: content

- [ ] Download the Small pack and read its Sources and permissions page; shortlist sources whose licences allow translation
- [ ] Vet each source (`.claude/skills/svesht-source-vetting/SKILL.md`); fill `sources.csv`
- [ ] Email Bulgarian institutions for permission to include their existing Bulgarian material (Red Cross, civil protection)
- [ ] Extract sources to Markdown; keep headings, lists, tables
- [ ] Translate in batches of ten; read every `report.json`; fix causes, not symptoms
- [ ] Run the verify prompt on every section of first-aid, medicine, water treatment and electrical content
- [ ] Grow `glossary.csv` from what the reports and readers flag
- [ ] Write Bulgarian topic files in `content/topics/` that point at the translated pages; run `tools/validate_topics.py`
- [ ] Add Bulgaria-specific topics: earthquakes, floods, winter power cuts, wildfires, mountain safety
- [ ] Build the credits page from `sources.csv`
- [ ] Add the report button (GitHub issue or a simple form)

## Phase 3: Wikipedia, map, search

- [x] Add Bulgarian Wikipedia as a ZIM file in `library-data/collections/` (D23, `svesht/pipeline/add_wikipedia.py`); upstream lists encyclopedias by exact file name in `web/app.js`, so Свещ's page is in `web/svesht.js`
- [ ] Build the Bulgaria map set (`build_packs.py map eu-bg`); find out what the coverage check needs and whether the base map alone is acceptable for version 1
- [ ] Place layers that matter: hospitals, pharmacies, water, fire stations, shelters
- [ ] Search: measure keyword recall on the 50-question set; then try, in order, query expansion with word forms, a Bulgarian stemmer, a multilingual embedding model
- [ ] Replace or extend the English common-word list in `retrieval.py` so Bulgarian text is judged readable
- [ ] Quoted answers (`QUOTE_MODE.md`) as the default answer mode, with no model needed (D9); the model is an optional layer on top

## Phase 4: packaging and launch

- [ ] Apple Developer Program; sign and notarise the Mac build
- [ ] Decide on Windows signing; build the installer
- [ ] Build Linux packages
- [ ] Meet the GPL obligations for bundled libzim components (`LICENSING.md`)
- [ ] Website in Bulgarian: what it is, downloads, disclaimer, credits, how to report errors
- [ ] Clean install on one machine of each system, then again with the internet off
- [ ] Five to ten people in Bulgaria install it; watch where they get stuck
- [ ] Publish; announce in Bulgarian tech communities; send to INSAIT and the Bulgarian Red Cross

## After launch

- Volunteer review of first-aid content, recorded in each document's `reviewed_by`
- Monthly merge from upstream
- Android app with the small library and BgGPT 4B
- Medium tier: more guides, selected videos with Bulgarian subtitles
