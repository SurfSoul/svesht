# Свещ: project brain

Stable facts and reasoning. Moving status lives in `STATE.md`; dated decisions in `DECISIONS.md`.

## What it is

A free desktop app (Mac, Windows, Linux) that gives people in Bulgaria an offline library in Bulgarian:

- about 100 to 150 practical guides (first aid, water, food, power, disasters, communication): Bulgarian institutions' material used with permission, and Свещ's own guides with every number verified (D11); no US institutions
- Bulgarian Wikipedia as an offline encyclopedia
- an offline map of Bulgaria with places that matter in an emergency
- an optional local AI, BgGPT, that answers questions from the library and cites the pages it used

The name is the first thing people reach for when the power goes out. The tone is practical and calm, for every household that has sat through a winter power cut, not only for preppers.

## Why it can exist cheaply

- **Lastbook** already built the app, the offline engine, setup, packaging and the citation-checked assistant, and released the code under MIT.
- **BgGPT 3.0** (INSAIT, on Gemma 3) is an open-weights model tuned for Bulgarian, published in 4B, 12B and 27B sizes with official GGUF files.
- **Bulgarian Wikipedia** and **OpenStreetMap** are open and already packaged for offline use.

What nobody has done is the Bulgarian content, and that is the work.

## Who it is for

1. Households in Bulgaria who want something that works when electricity or internet is out.
2. People in villages and small towns with weak connectivity.
3. Volunteers, scouts, mountain rescuers and teachers who want a reference they can copy to a USB drive.

A user is assumed to be stressed, not technical, and reading on an ordinary laptop.

## Principles

1. **Do no harm first.** A missing guide is acceptable; a wrong dose is not. See the number check.
2. **Honest labelling.** Machine translations say they are machine translations. The assistant says when the library does not cover something.
3. **Free forever.** No charge, no ads, no affiliate links, no data collection.
4. **Small and real over big and promised.** Version 1 is the small tier done properly.
5. **Upstream first.** Anything useful to Lastbook goes there as a pull request; the fork carries only what is specific to Bulgaria.

## Scope of version 1

In:
- Desktop app in Bulgarian for Mac, Windows, Linux
- Small library: translated guides, Bulgarian Wikipedia, Bulgaria base map
- BgGPT 4B as the default optional model, 12B for stronger computers
- Report button, medical disclaimer, 112, credits page with every source and licence

Out:
- Android and iOS (planned after launch; upstream has an iPad preview in `mobile/ipad/`)
- Human translation or clinical review (volunteer review of first-aid content is the first thing to add after launch)
- Videos and the Medium and All tiers
- Street-address search (upstream's address indexes are US-only)

## Architecture in one paragraph

A Python engine serves a plain HTML, CSS and JavaScript interface inside a native window through an in-memory bridge, with no network port. A library is a **data folder**: `library-data/` (documents, pages, ZIM encyclopedias, `catalog.json`, `search.sqlite`) plus `derived/` (indexes, caches, the map set). The engine builds the catalogue and a full-text index from record lists in `library-data/manifests/*.json`. Search is SQLite FTS5 keyword search; an optional meaning-based search uses an English-only embedding model. The assistant retrieves pages, sends them to a local llama.cpp runner (or to a model server the person already runs), and checks that every factual sentence carries a source key. Details and file paths: `UPSTREAM.md`.

## The translation pipeline

```
source PDF or page
  -> extract to Markdown            (by hand or script, keep headings, lists, tables)
  -> translate.py                   (section by section, glossary, strong model)
  -> numcheck.py on every section   (deterministic; retry once; else keep English, marked)
  -> verify prompt on every section (second model pass for negation, order, terms)
  -> <id>.bg.md + <id>.report.json
  -> make_library.py                (HTML pages + manifest; refuses unapproved sources)
  -> engine/library.py build        (upstream: catalogue + search index)
```

Translation uses a strong hosted model, because quality matters most there and it runs once. BgGPT is the model that ships to users; it is not the translator.

## Known hard parts

- **The interface is only partly translatable today.** Upstream's catalogue has 171 messages covering navigation and parts of Setup and Settings. The rest of the interface, including chat headings such as "Not found in the library", is still English in `web/*.js` and `web/*.html`. Upstream is extending coverage; helping them do it is the cheapest route to a fully Bulgarian interface.
- **Search does not know Bulgarian grammar.** FTS5 `unicode61` folds case and handles Cyrillic, but has no stemming, so "вода", "водата" and "води" are different words. The meaning-based search uses an English-only model on Windows only. Options, in order of cost: query expansion with word forms, a Bulgarian stemmer in the index, a multilingual embedding model.
- **Guides point at English documents.** `content/topics/*.json` reference catalogue ids of English PDFs by page. Bulgarian guides need new topic files that point at the translated pages.
- **One pinned model.** `llm_local.py` pins a single GGUF by name, size, hash and revision, and sizes memory for a 17 GB model. Offering 4B and 12B needs either two pins or a small change to that design.
- **Downloads are locked to upstream's host** with pinned TLS roots. Свещ needs its own download host that chains to one of those roots, and its own manifest.
- **GPL components.** The app bundles python-libzim and libzim (GPL). Distributing binaries carries their obligations. See `LICENSING.md`.

## People and partners

- INSAIT (BgGPT): natural partner; a working app is the pitch.
- Bulgarian Red Cross, medical universities: volunteer review of first-aid content.
- Lastbook maintainers: contribute the Bulgarian locale, emergency numbers and Bulgaria map support; ask before using the name in any way that implies endorsement.

## Money

First year about €200 to €700: model translation, Apple developer membership, optional Windows signing certificate, domain, file hosting. Estimates, not quotes.
