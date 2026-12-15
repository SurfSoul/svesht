# Свещ: decision log

Newest last. One entry per decision: what, why, and what it rules out. Change a decision by adding a new entry that supersedes it, not by editing history.

## D1. Public-good project, free, no revenue (2026-12-12)

No charge, no ads, no affiliate links, no data collection. Funding, if needed, comes from grants and partners. Rules out the buying guide upstream uses for support.

## D2. Fork Lastbook and use BgGPT (2026-12-12)

Lastbook supplies the app and engine under MIT; BgGPT 3.0 supplies a Bulgarian-tuned open model on the same Gemma family and llama.cpp runtime. Rules out building an app from scratch for version 1.

## D3. Machine translation only, with user reports (2026-12-12)

Documents are translated by a model. No human translation or clinical review in version 1. Every translated page is labelled, links to its original, and has a report button. A deterministic number check gates every section. Volunteer review of first-aid content is the first addition after launch.

## D4. Name: Свещ (2026-12-15)

"Candle": the first thing people reach for in a power cut. Chosen over За черни дни, Ден нула, Кремък and Жар (taken) for a tone that suits ordinary households. Latin form: Svesht. Availability of the domain and trademark is not yet checked.

## D5. Upstream first (proposed 2026-12-15, to confirm after Phase 0)

Contribute to Lastbook whatever is useful there (Bulgarian locale, `BG.json`, Bulgaria map support, wider interface translation coverage) and keep the fork's own changes small and listed in `UPSTREAM.md`. Reason: upstream is actively adding languages and countries, so a hard fork would duplicate that work and fall behind. Open point: whether Свещ should be a separate app or a Bulgarian edition of Lastbook, which depends on the maintainers' view and on how much branding and content independence the project needs.

## D6. Desktop first, phones after launch (2026-12-12)

Version 1 targets Mac, Windows and Linux, as upstream does. Phones matter more in an emergency and BgGPT 4B fits recent ones, so an Android app is the first major item after launch.
