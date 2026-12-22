# Свещ: current state

Updated: 2026-12-21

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
- Bulgarian sources only (D11, 2026-12-16): the five US translations are `test-only` fixtures (`make_library.py --fixtures`, `build/fixture-library`). `~/SveshtData` holds no US pages and is empty for now: Chat refuses everything, with 112.
- Own guides: format in `svesht/content/own/README.md`. The first draft, `own-drinking-water` („Питейна вода при бедствие“), has every number backed in `own-drinking-water.claims.csv` by МЗ/НЦООЗ and БЧК sources. Approved for the local library on 2026-12-16 (owner read; not reviewed by a specialist). Pre-release checks are in `LICENSING.md`: МЗ and БЧК disagree on boiling time and bleach drops, and the bleach strengths on the market are not verified.
- 112 replaces 911 on every page, CDC pages included (D10, decided by Deyan 2026-12-16). Each CDC page footer says the number was adapted; re-vet with CDC before any public release (`LICENSING.md`). `make_library.py` refuses a page that shows 911.
- Quote mode answers life-threatening emergencies (`emergencies.csv`) with 112 first, and quotes only a page about that emergency. Eval: 12 of 50 questions quoted, 38 refused, 5 of those with 112 first.
- Sources and translations are in the repo: `svesht/content/source/`, `svesht/content/translated/` (with `sections/`, the per-section translations), built with `svesht/pipeline/manual_translate.py`.
- Five Bulgarian guides (2026-12-16): EPA water disinfection, CDC emergency water supply, FSIS food safety in emergencies, CDC power outage, CDC hypothermia. All five are approved for the local test only. Translated by hand following the prompt and glossary; numcheck passed on all 59 sections; none left in English. Library `~/SveshtData`: 39 section pages, none over the 3200-character page.
- First Bulgarian guide: EPA emergency water disinfection, in `sources.csv` as approved for the local test only. Its library is `~/SveshtData`, built from the git-ignored `build/` folder.

- `own-drinking-water` has a section on water from a river, spring or well (WECF's Bulgarian compendium, 2026-12-20). Also sections on rainwater (same guide) and on a pit toilet and the well (`own-toilet-hygiene`). Not yet written: filters, well disinfection, how to build the pit, sewage backing up.
- `own-food-no-fridge` says which home preserves carry the botulism risk and that babies under 1 year get no honey (WHO fact sheet, 2026-12-20). A canning method is not written: no institutional source found.
- `own-potatoes` (growing potatoes; НССЗ library text, 2026-12-20) is the first growing guide, in the download only. НССЗ's library has more crops for later guides.
- `own-onions`, `own-tomatoes`, `own-cucumbers` and `own-green-beans` (НССЗ library texts, 2026-12-20/21) follow the same way, in the download only. Pepper has no usable source yet (НССЗ's text is for field sowing with machines).
- `own-map-compass` (Shumen University textbook), `own-home-plumbing` (Sofiyska Voda page) and `own-solar-power` (trade and specialist sites, said on the page, D24), 2026-12-21, in the download only.
- `own-first-aid` has a section on assessing a casualty or sick person (БЧК book, 2026-12-20). A childbirth guide is not written: no source found.
- New guides ship in the download only (D22, 2026-12-20): `svesht/site/download-guides.txt` holds `own-child-fever`, `own-stress`, `own-teeth`, `own-chronic-care`; the website names them and points at the download. `own-teeth` (NHS sources) and `own-chronic-care` (British Red Cross source) were written the same day.
- Website and browser edition (2026-12-17, `svesht/site/`, see its README): a static site in the chosen pine-green look, built by `build_site.py`. Zipped, it is the first downloadable package: the guides, search with word-for-word quotes (same word handling as Chat's quotes, 112 first for emergencies) and the 112 card, in any browser with no install and no model; 1,5 MB. A preview build marks every page; a release builds only guides listed in `svesht/site/public-guides.txt`, which is empty. Not hosted anywhere and not published.
- The app has the same look (`web/svesht.css`), the star and the name in its frame, and starts in Bulgarian. Checked in the browser version only (`server.py`), not in the native window. Most of its screens and all of upstream's topic cards are still English and US-centred; the beige ink drawings remain.

- Read aloud (2026-12-21, D26): the „Четене на глас“ button on a guide page reads with the computer's own Bulgarian voice and goes on through the guide's sections; with no Bulgarian voice it shows how to add one. Checked in the browser version with a stand-in voice only: the text handed to the voice, the voice picked (local Bulgarian, never an online one), the page turns. Not yet heard: no real voice has read a guide, on a Mac or on Windows. Listen for how numbers and units are read (1,5 л, 25 °C, 112) before telling people about it. Chat's answers have the same button (2026-12-22), beside „Копиране“; the source markers are not spoken, because a marker is a bare number after a quantity.

- Spoken questions (2026-12-22, D27): with the add-on in place, a microphone button in Chat's box and in the search box turns speech into text in the box; the person corrects it and sends it. Engine side `svesht/pipeline/hear.py` (tests `test_hear.py`), page side `web/svesht-hear.js`, model put in by `svesht/pipeline/add_voice.py`. Checked in the browser version only, with Chromium's stand-in microphone and a stand-in recogniser: recording, the sound's format (16 kHz, 16-bit, mono), the text landing in the box unsent, Escape, no request leaving the computer. Not yet done by anyone: a real question spoken to a real model. 2026-12-22, later: the owner ran it from Terminal on his Mac; the button showed (so WKWebView does give the page `navigator.mediaDevices`) but voice search "does not seem to work", with no detail yet. Likely cause, not confirmed: run from source, the program is Python's own with no microphone line in its Info.plist, and WebKit refuses the page; `app/shell_macos.py` now adds the line at start. Since then the button is also in the large search box of a page, it shows even without the add-on (pressing it says what is missing and where the model file goes), and every failure is said in a panel that stays and in the engine's log (`hear: …`). The installers carry no recogniser program yet: there, pressing the button says so. Same day, after the owner's second try (it records and writes; „Наводнение“ came out as „Навунени.“; he had to press again to stop): recording now ends by itself 1,4 s after the person falls silent (7 s if nobody speaks), the recogniser is given the guides' names to lean on (`hear.hint()`, whisper's `--prompt`), and a search box drops the final full stop. Whether the names help with single words is not measured: no model can be run where this was written. Not done: suggesting the closest library word when a search finds nothing.

## Next

0. Content gaps against Lastbook (D18, 2026-12-20). Batch 1 is written: `own-radiation`, `own-chemical-accident`, `own-landslide`, `own-storm`, `own-evacuation`; batch 2 is `own-apartment-block` (25 guides; the five of batch 1 are cleared for public release, D19; `own-apartment-block` too, D20). Batch 3 so far: a shock section in `own-first-aid`, `own-stress` (local library only) and `own-child-fever` (local library only; Chat quotes it only for a child's fever, D21. Chat has triggers for radiation, a toxic-gas accident and a landslide. Still to write, in order: an explosion nearby (no source yet); health beyond first aid (assessing a sick person, chronic illness, teeth, birth, care of older people); water sources and storage, outdoor toilet, sewage; long-term skills (growing, preserving, repairs, power, radio, map and compass); then Bulgarian Wikipedia and videos.

Release target: as soon as possible (Deyan, 2026-12-17; not 3 March).

1. Local library (`~/SveshtData`): nineteen own guides, all unreviewed (D12, D13): drinking water, power cut, first aid, winter cold, food without a fridge, earthquake, flood, emergency bag, wildfire, heat, bites and stings, diarrhoea and dehydration, phone and news, toilet and hygiene, fractures and injuries, drowning and water safety, mountain safety, fire at home, gas leak at home. 50-question eval: 42 answered with quotes, 8 refused (none of the 8 has a page); emergency and topic checks in `svesht/eval/emergency_checks.txt`; everyday wordings in `svesht/eval/everyday.bg.txt` (173 of 217) and `must_refuse.bg.txt` (0 of 41), all run with `svesht/eval/run_eval.py` (D17). Questions about which medicine or dose to take are always refused.
2. Before any public release: each guide's open items in LICENSING.md section 4, and a specialist read. First aid must be read by a doctor or first-aid instructor. Volunteers check the guides once there is a product.
3. Permission letters and the release build/design are handled in other threads.
4. Next guide topics: a car stuck in water and children's fever (no acceptable source yet), getting lost and fog in the mountains, ice on lakes, other gas distributors' emergency lines.
- App in Bulgarian (2026-12-17, `web/svesht.js`, `web/svesht.css`): the app opens on Свещ's own guides page (112 card, one card per guide), Chat starts with Bulgarian questions and answers in quotes with no model, About is Свещ's. Upstream's US pages (topic routes, sources, ink drawings) are closed, and Videos and Map stay hidden until the library has videos or a map set. English strings upstream has not made translatable are translated by a dictionary in `svesht.js`; a new upstream string shows in English until added there. Library pages are pine green and no longer show the `[ИМЕЙЛ]` placeholder. Checked in the browser version only; the native Mac window is not yet seen with these changes. Not done: Setup and update screens (still upstream's flow and wording).
- Map of Bulgaria (2026-12-17, owner asked for it): `svesht/pipeline/build_map_bg.py` builds it from the Geofabrik Bulgaria extract, which a person downloads (the script uses no network). 2,0 million features, 39 048 help points, 8 800 places from the 16 Dec 2026 extract. The Map page opens on Bulgaria, in Bulgarian, in metres and kilometres, with the OpenStreetMap credit. The map files are not in the repository (480 MB); build them into the data folder. Not there: relief and contour lines, address search, a sea/coast layer of its own (the world outline draws the Black Sea). The Map stays hidden when the data folder has no map.

- Bulgarian Wikipedia (2026-12-21, D23): the app reads Kiwix's `wikipedia_bg_*` ZIM file from `library-data/collections/`. `svesht/pipeline/add_wikipedia.py <file> --data <data folder>` checks and copies a file a person downloaded from download.kiwix.org/zim/wikipedia/ (October 2026: `all_maxi` 4,6 GB with pictures, `all_nopic` 1,6 GB, `all_mini` 0,6 GB). With a file in, the sidebar has „Уикипедия“, its page has search, the front page and the licence (CC BY-SA 4.0), the guides page has a banner, About has a paragraph, and the top search lists articles under the guides. Chat does not answer from Wikipedia. Checked in the browser version with a real Kiwix file (`wikipedia_bg_top_mini_2026-10.zim`, 117 MB): the front page, search, articles with scripts off, links between articles, no request leaves the computer. Not yet seen in the native Mac window or with a file that has pictures. Wikipedia is an add-on: it is not in the download or the repository, and the owner is wary of size (2026-12-21), so the suggested file is `all_nopic` (1,6 GB), with `top_nopic` (0,4 GB) for small disks. Not done: a download from inside the app, word forms in Wikipedia's search, a note on the website.

## Before the first public release

1. Done 2026-12-18 (D15): Deyan cleared all nineteen guides, unreviewed, behind the notice that Свещ is not a medical body and to always see a doctor. `build_site.py --public` now builds (19 guides, 135 sections, 1,6 MB zip). He will look for doctors to review after release.
2. Done 2026-12-18 (D16): the contact address is `info@svesht.bg` (`svesht/site/site.json`, read by the site builder and by `make_library.py`; also on the app's About page). The owner sets up Cloudflare Email Routing to forward it to his own inbox; do not upload the site before a test message arrives.
3. Hosting chosen 2026-12-18: `svesht.bg` (registered at Superhosting.bg) served by Cloudflare Pages; steps in `svesht/site/README.md`. The owner creates the Cloudflare account, changes the nameservers and uploads. Not published yet.
4. Done 2026-12-18 (D16): Свещ's own guide texts are CC BY 4.0, stated on every guide page, the sources page, the English page, the package's readme and the app's About page. Code stays MIT.
5. App installers (2026-12-21, D25): `svesht/packaging/` builds `Svesht-<version>-mac-arm64.dmg` and `Svesht-<version>-Setup.exe` with the guides inside; `.github/workflows/svesht-installers.yml` runs both on GitHub's machines and starts each built app once on a clean account (guides copied and opened, no error; Windows also installs and uninstalls). Both passed on 2026-12-21 (26 MB and 44 MB). Unsigned: macOS and Windows warn on opening. Not yet seen by a person in the packaged window on either system. Not done: signing (owner's decision and accounts), an Intel Mac build, the Mac's Edit, View and Window menus in Bulgarian, the map and Wikipedia from inside the app, a Linux package, a download link on the website.

## Open questions


- Fork or upstream language pack? Upstream is building multi-language support (interface locales, per-country emergency numbers, European maps). Ask the maintainers how they see a Bulgarian edition before investing in a hard fork. See D5.
- Which strong model translates the guides, and what does a 150-document run cost with it? (`translate.py` has not yet been run against a live model.)
- Signing: which of Apple Developer ID, Certum or SignPath, and under whose name (D25)?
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
- Read aloud in the native windows: whether WKWebView lists the Mac's Bulgarian voice (Safari is said to hide voices that were downloaded), and whether WebView2 lists „Ivan“ once added.
