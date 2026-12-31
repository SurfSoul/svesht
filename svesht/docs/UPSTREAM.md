# Upstream map: Lastbook

Read from `Immortal-Protocols/lastbook` at commit `fd72652e15613b083bf63d1e96d0c347435d93e8` (6 December 2026, app version 1.1.27). Upstream moves fast; re-check a path before relying on it, and update this file when you merge.

## Licence

- Code and docs: MIT, "Copyright (c) 2026 Lastbook contributors". Keep the copyright and licence notice.
- Third-party parts keep their own licences: `THIRD_PARTY_NOTICES.md`. Distributed app bundles include GPL components (python-libzim GPL-3.0-or-later, libzim GPL-2.0, Xapian).
- The library content is not in the repo; each pack carries a Sources and permissions page.

## Where things are

| Area | Path | Notes |
| --- | --- | --- |
| Desktop app | `app/main.py`, `app/bridge.py`, `app/shell_{macos,windows,linux}.py` | Native window, in-memory bridge, no listening port |
| Engine | `server.py`, `assistant.py`, `retrieval.py`, `llm_local.py`, `engine/` | Request handler, assistant and citation checks, search, local AI |
| Interface | `web/` | Plain HTML, CSS, JS; no build step; nothing loaded from the web |
| Curated guides | `content/topics/*.json`, format in `content/SCHEMA.md` | 14 topics; each reading points at a catalogue id and page |
| Emergency numbers | `content/emergency/<CC>.json`, format in its `SCHEMA.md` | Data only so far; the app does not read it yet |
| Interface translations | `translations/desktop/*.json` | English defines 171 keys |
| Packaging | `packaging/` | App builds, installers, pack and map builders, release manifest |
| Pack definition | `derived/packs/pack-spec.json` | What goes in Small, Medium, All |
| iPad preview | `mobile/ipad/` | Source only |
| Website | `website-next/` | Static site |

## Run from source

Needs Python 3.11 or later and a data folder.

```bash
python3 -m venv .venv
.venv/bin/pip install -r packaging/requirements_macos.txt      # Windows: requirements_app.txt
.venv/bin/python app/main.py --data /path/to/Data
```

Linux uses `packaging/linux/requirements_linux.txt` in a venv made with `--system-site-packages`, started through `packaging/linux/run_source_linux.sh`.

A browser version of the same engine: `LASTBOOK_DATA=/path/to/Data python3 server.py`, then open `http://127.0.0.1:8890/`. Useful for quick checks without the native window.

## How a library is built

`engine/library.py` reads every `library-data/manifests/*.json` (a list of records; each needs `path` and `title`, and may set `kind`, `category`, `collection`, `publisher`, `source_url`, `license`, and more), checks the files exist, and writes `catalog.json`. Its `build` command then extracts text and fills `search.sqlite`:

```
LASTBOOK_LIBRARY=/path/to/Data/library-data python3 engine/library.py build
LASTBOOK_LIBRARY=/path/to/Data/library-data python3 engine/library.py search 'вода'
```

Index schema: `fts5(doc_id UNINDEXED, title, collection, category, path UNINDEXED, page UNINDEXED, body, tokenize="unicode61")`.

`svesht/pipeline/make_library.py` writes the manifest and HTML pages this builder expects. It has not yet been run against the live engine; Phase 0 does that.

Data folder layout (from `pack-spec.json`): `library-data/{catalog.json, search.sqlite, summary.json, reader.css, documents/, pages/, courses/, assets/, collections/ (ZIM files), videos/, transcripts/, text/}` and `derived/geo/` for the map set. The folder must be writable. Files must be real files, never hard links or symlinks.

## The local AI

- One model is pinned in `llm_local.py`: `FILE`, `SIZE`, `SHA256`, `NAME`, `SOURCE` (Hugging Face repo and revision), `CTX = 16384`, `RESERVE`. Today that is Gemma 4 26B A4B, Q4_K_M, about 17 GB. Setup offers it only when a measured memory fit passes.
- The runner is upstream's own small program, `packaging/llm/lastbook_llm.cpp`, on llama.cpp tag b12032 (Metal on Mac, Vulkan with CPU fallback elsewhere). It talks JSON lines over standard input and output.
- **Model server option.** Setup can use a model the person already runs with Ollama or llama.cpp's `llama-server`, on loopback only (`engine/model_server.py`). This lets BgGPT be tried with no code change.
- The assistant's system prompt is `SYSTEM` in `assistant.py`. It requires a source key such as `[S2]` on every factual sentence and uses fixed English headings ("Not found in the library:", "Sources disagree:", "My own reasoning (not from the library):") that `web/chat.js` recognises. Translate the prompt and the headings together or the sections stop rendering.

## Search

- Keyword search over FTS5, tokenizer `unicode61`: case-folds Cyrillic, no stemming.
- Meaning-based search: `BAAI/bge-small-en-v1.5` through onnxruntime, Windows only, English only. Packs ship no vectors.
- `retrieval.py` has an English common-word list (`COMMON`) used to judge whether extracted text is readable; Bulgarian text may be misjudged by it.

## Interface languages

- Catalogues: `translations/desktop/<locale>.json`. Locales today: `en`, `es-419`, `zh-Hans`, `de`, `nl`, `vi`.
- After editing: `python3 -B packaging/i18n_catalogs.py`, commit the generated `web/i18n-en.js` and `web/i18n-locales.js`.
- To expose a locale: `LOCALES` in `web/i18n-app.js`, `LANGUAGES` in `app/ui_language.py`, the selector in `web/setup.html`. Wording notes per locale and tests: `docs/i18n.md`, `app/tests/test_i18n_catalogs.py`.
- Coverage is a slice: navigation, search controls, appearance, parts of Setup and Settings. Everything else is still English strings in `web/`.

## Maps

- `packaging/build_packs.py map eu-<iso>` builds a European country's map set from its Geofabrik extract. Bulgaria is in `packaging/europe-countries.json` (`"iso": "BG"`, extract `bulgaria`).
- Publishing a country is opt-in through `packaging/country-publication.json`, which is empty: `packaging/state_maps.py` refuses a country whose set lacks detailed roads, help and water points, terrain, buildings, crops or place names, and those detail layers are US-only today.
- Address indexes are US-only.
- How the map is put together: `docs/MAPS.md`.
- Свещ's own map of Bulgaria: `svesht/pipeline/build_map_bg.py <bulgaria.osm.pbf> --data <data folder> --as-of <date>` reads the raw Geofabrik extract with pyosmium and writes the region files the server already reads (`derived/geo/national.sqlite`, `places.sqlite`, an empty `map.sqlite`, `map-set.json`), using upstream's own packing and schema from `tools/build_map.py`. About 2.5 minutes and 480 MB for the 16 Dec 2026 extract. Upstream's builders need Geofabrik's GeoPackage instead. The map's Bulgarian wording is in `web/svesht.js`.

## Network and trust

- Only `engine/setup/download.py` opens connections: HTTPS on 443, allow-listed hosts (`downloads.lastbook.org`, `huggingface.co`; Свещ adds `mirror.download.kiwix.org`, `svesht.bg` and `downloads.svesht.bg`, D29 and D30), no system proxy. In Свещ it runs only for a download a person starts on the „Добавки“ page (`svesht/pipeline/extras.py`, list of files in `svesht/pipeline/extras-v1.json`, tests in `test_extras.py`).
- Trust is pinned to `engine/setup/roots.pem`; `packaging/check_tls_roots.py` fails the build if the roots stop covering the allowed hosts.
- Hosts and addresses to change for Свещ: `engine/setup/download.py` (allow-list), `engine/setup/manifest.py` (`REMOTE`, `LIBRARY_HOSTS`, `MODEL_HOSTS`), `engine/update.py` (`METADATA`, `HOST`, `WEBSITE`).
- Every download is checked against a SHA-256 in the manifest written by `packaging/release_manifest.py`.
- Builds run a package scan that rejects test code, network calls outside the downloader, web addresses in the app's own pages, and words from a private list.

## Builds

- macOS: Apple Silicon, macOS 14 or later; needs `uv`; CPython 3.11.18 exactly. `bash packaging/llm/build_llm_macos.sh`, then `bash packaging/build_app_macos.sh`. Output is ad-hoc signed; Developer ID signing and notarisation are a separate release step with keys kept outside the repo.
- Свещ's own Mac build: `bash svesht/packaging/build_macos.sh` makes `Svesht.app` and `Svesht-<version>-mac-arm64.dmg` (`svesht/packaging/svesht_macos.spec`, a copy of upstream's spec with the guides inside and no AI runner, setup manifest or Sparkle; keep it in step with upstream's). `.github/workflows/svesht-installers.yml` runs it on GitHub's Mac machines.
- Свещ's own Windows build: `svesht/packaging/build_windows.sh` makes `Svesht.exe` (upstream's PyInstaller command with the guides inside, no AI runner or setup manifest) and an Inno Setup installer (`svesht_windows.iss`) instead of upstream's own setup program.
- Releases (D35): `.github/workflows/svesht-release.yml`, started by hand with a signed installers run's number, puts that run's signed `Setup.exe` into a draft GitHub release after checking its checksum and signature. Свещ's own file; upstream has none like it.
- Windows: 64-bit, in Git Bash; CPython 3.14; WebView2 files from NuGet; per-user installer; signing through SignTool with Azure Artifact Signing.
- Linux: Ubuntu 24.04 or 26.04, or Debian 13; `.deb` packages built per release.

## What Свещ changes in upstream files

Keep this list complete. Each entry: file, what, why, and whether it could go upstream.

| File | Change | Upstreamable |
| --- | --- | --- |
| `.gitignore` | Signing certificates, private keys and credential files are ignored (`*.p12`, `*.pfx`, `*.p8`, `*.key` and a few names), so one saved in the folder by mistake is not committed. | Yes |
| `README.md` | Replaced with Свещ's own: what it is, who maintains it (the owner, by name), that it is a fork of Lastbook, licences. Lastbook's README is linked, not copied. On a merge from upstream keep ours (D31). | No |
| `LICENSE` | One line added under Lastbook's copyright line for Свещ's additions; Lastbook's line and the MIT text are unchanged (D31). | No |
| `SECURITY.md`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `.github/ISSUE_TEMPLATE/config.yml` | Reports about Свещ go to `info@svesht.bg`, not to Lastbook's address (D31). The pull request template still links Lastbook's `CONTRIBUTING.md`: `app/tests/test_test_list.py` pins that link. | No |
| `translations/desktop/bg.json` | New Bulgarian catalogue (171 messages) | Yes |
| `web/i18n-app.js`, `app/ui_language.py`, `web/setup.html`, `web/i18n-locales.js` | Expose `bg`: added to `LOCALES`, `LANGUAGES` and the selector („Български“); `i18n-locales.js` regenerated with `python3 -B packaging/i18n_catalogs.py` (2026-12-16) | Yes |
| `content/emergency/BG.json` | Bulgaria's emergency numbers (planned; the draft is `svesht/content/emergency/BG.draft.json`) | Yes |
| `assistant.py` | Top HTML hits get their whole page (up to 3200 characters), as PDF hits do. Before, only a ~250-character snippet reached the model, so it guessed the numbers (D7). | Yes |
| `assistant.py` | Answer check: after `validate_citations()`, `svesht/pipeline/answercheck.py` checks every number in the answer against the pages the model was given this turn. "block" replaces the model's text with the check's Bulgarian messages, and the pages are listed as consulted. "flag" adds a warning line. Imported in `try`/`except`: without `svesht/`, upstream behaviour is unchanged. | Maybe, as an optional check |
| `assistant.py` | No library match: answers „Няма го в библиотеката“ without calling the model. Only when the Svesht check is present. | Maybe |
| `assistant.py` | Bulgarian system prompt from `svesht/prompts/system.bg.md`, used when the open library has `manifests/svesht.json` or `SVESHT_PROMPT` names a file (`SVESHT_PROMPT=0` turns it off). It is not used if the file's rules or the two text-only phrases are missing. | No; upstream would want per-language prompts |
| `server.py` | Bulgarian function and question words added to the search stopwords (`STOP`). Otherwise "на", "за" and "да" matched any Bulgarian page, so the refusal never applied (the paracetamol question matched the EPA water page). | Yes |
| `assistant.py` | Quoted answers (`svesht/pipeline/quote.py`, D9): for a question, the best passages of Svesht's pages (sentences, list items, table rows with their header), word for word, each with its page's key. With no model, they are the answer. With a model, they come first and the model's text follows only when the answer check passes it. All of Svesht's pages are scored, not only the search hits, so word forms the keyword search misses ("води") still find their page. `model_status()` adds `quotes: true` when there is no model but Svesht pages exist. | No (depends on D9) |
| `web/chat.js` | With `quotes` in the status, Chat sends the question even with no model, the status line says „Отговори с цитати от библиотеката — без ИИ модел“, and the "Add the local AI (17 GB)" card is not shown | No |
| `web/chat.js` | Recognises the three Bulgarian section headings („Няма го в библиотеката:“, „Източниците си противоречат:“, „Мое собствено разсъждение…“) alongside the English ones | Yes |
| `web/svesht.css`, `web/svesht-Unbounded.woff2`, `web/svesht-GolosText.woff2`, `web/svesht-fonts-OFL.txt`, `web/svesht-icon.svg` | New files: the chosen look (pine green, Unbounded and Golos Text, the pixel star) as an overlay that only sets upstream's CSS tokens for dark and light (2026-12-17) | No |
| `web/index.html`, `web/setup.html` | Link `svesht.css` after upstream's stylesheets; the star in place of the Lastbook mark; the name „Свещ“ in the title and the three brand labels. Lastbook's name is still in `web/*.js` strings (setup, update) | No |
| `web/i18n-app.js` | The interface starts in Bulgarian until the person chooses another language (`saved || 'bg'`) | No |
| `web/index.html` | Loads `web/svesht.js` (new, Свещ's own) before `chat.js`; the brand links open `#/guides` | No |
| `web/app.js` | The first page is `#/guides`, not `#/videos` (`here()`, `route()`, `NAV_OF`). Three one-line hooks into `svesht.js`: `route()` sends closed pages (upstream's US topic routes, the map with no map set, videos with no videos) to the guides; `home()` and `about()` hand over to Свещ's own Bulgarian pages. Each hook acts only on a strict `true`, so upstream's test stand-ins pass through | No |
| `web/chat.js` | `homeMore()` shows Свещ's own Bulgarian starter questions when `svesht.js` gives them | No |
| `server.py` | `/api/chat` answers with quotes when there is no model (`not st['online'] and not st.get('quotes')`); before, the no-model app refused the question although quote mode needs no model | No |
| `server.py` | `map_info()`: a region map built straight into the data folder (no `pack.json`) reports its own layers, bounds and dataset list from the `datasets` row of its `meta` table, so the map opens on its own area and lists no US data | Yes |
| `web/map.js` | Distances and the scale bar are metric only (м, км; no feet or miles); the place finder's zoom also knows the Bulgarian kind names (град, село, квартал, махала) | No (upstream would want a per-locale unit) |
| `web/map.js` | A remembered view (last position or home area) outside the map's own bounds no longer wins on a bare `#/map`: the map opens on its whole area. A data folder that once showed the US base map opened a Bulgaria map on the US | Yes |
| `translations/desktop/bg.json`, `web/i18n-locales.js` | The name Свещ in place of Lastbook in the Bulgarian messages; regenerated | No |
| `THIRD_PARTY_NOTICES.md` | One row for Unbounded and Golos Text; one row for whisper.cpp, the recogniser packed into Свещ's apps (D28) | No |
| `web/app.js` | Two more one-line hooks into `svesht.js` (D23): `zimLabel()` asks it for an encyclopedia's Bulgarian name, and `encyclopedias()` hands over to Свещ's Уикипедия page. Upstream's page lists four English files by exact name (`ZIMS`), so any other file shows as "no encyclopedias" | Maybe: listing whatever files `/api/library` reports would be the upstream fix |
| `engine/encyclopedias.py` | `LABELS`: `wikipedia_bg` is „Уикипедия на български“, ahead of the plain `wikipedia` prefix that would call it "Wikipedia (text only)" in search results | Yes, as per-language labels |
| `assistant.py` | In a library with Свещ's pages, Chat gets no encyclopedia articles in its first search and the model gets no `search_encyclopedia` / `read_encyclopedia` tools (D23). Other libraries behave as upstream | No |
| `app/main.py` | Installers (2026-12-21): `APP_DIR = 'Svesht'` names the app's settings and data folders (was `Lastbook`), so Свещ and a Lastbook on the same computer never open each other's library; the folder inside is still `LastbookData`, which `engine/setup/install.py` expects. `svesht_seed()` and four lines in `main()`: with no library found, the guides bundled in the package are copied to the app's own data folder and opened (`svesht/packaging/seed.py`), so Setup and its downloads from Lastbook's server never show; a newer app refreshes those guides. A run from source has no bundled guides and behaves as upstream. Start-up error messages are in Bulgarian | No |
| `app/shell_macos.py`, `app/shell_windows.py` | The window title, the alert title and the Mac app menu say „Свещ“; the Mac menu has no "Check for Updates…" (`engine/update.py` asks Lastbook's server). The other Mac menus are still English. The Windows window's own error messages are in Bulgarian | No |
| `app/tests/test_data_folder.py` | Expects the `Svesht` folders and the Bulgarian "not a library" message | No |
| `packaging/scan_package_macos.py` | Reads the program's name from the bundle's `CFBundleExecutable` instead of assuming `Lastbook` | Yes |
| `packaging/scan_app_package.py` | `--exe` names the program (default `Lastbook.exe`); `--no-llm` drops the requirement for the AI runner and the setup manifest, for a build without them | Yes |
| `web/speak.js` | Read aloud (2026-12-21, D26): `voice()` asks `Svesht.voiceLang()` for the language of the voice (Bulgarian for Свещ's guides, whatever language the system is in), and `attach()` calls `Svesht.noVoice()` when the computer has no local voice for it, which shows the steps for adding one. Still local voices only (`localService`) | No |
| `web/app.js` | `reader()`: two more hooks into `svesht.js` for Read aloud. `Svesht.readText()` leaves out the notice and the licence block a section shares with the one read just before it; `Svesht.readOn()` goes on to the guide's next section when one is finished, as upstream does between the pages of a PDF | No |
| `server.py` | Spoken questions (2026-12-22, D27): `/api/svesht/hear` (GET and POST) is handed to `svesht/pipeline/hear.py`, two lines each | No |
| `app/shell_macos.py`, `app/shell_windows.py` | Spoken questions: the window grants the microphone, and nothing else, to the app's own top page, and only while `hear.status()` says the recogniser and a model are on the computer (`webView_requestMediaCapturePermissionForOrigin…` on the Mac, `on_permission` on Windows). Before, every such request was refused. Run from source, the Mac shell also puts `NSMicrophoneUsageDescription` into the running program's own Info dictionary (`build()`), which the packaged app has in its Info.plist | No |
| `web/index.html` | Loads `web/svesht-hear.js` (new, Свещ's own): the microphone button in Chat's box and the search box | No |
| `engine/setup/download.py` | Add-ons (2026-12-22, D29): `ALLOWED_HOSTS` gains `mirror.download.kiwix.org`, `svesht.bg` and `downloads.svesht.bg` (D30); `USER_AGENT` is `Svesht/1`; a certificate that is not accepted raises its `Failed` with `intercepted=True`, so the page can say that the network interferes. Nothing else in the downloader changes; `svesht/pipeline/extras.py` is its only caller in Свещ | No |
| `packaging/scan_app_package.py` | The Windows package scan pins the downloader's hosts: `SETUP_HOSTS` gains the same three, and `TLDS` gains `bg`, so a `.bg` host in the code is seen as a host (D29, D30) | No |
| `server.py` | `/api/svesht/extras` (GET and POST) is handed to `svesht/pipeline/extras.py`, three lines each | No |
| (none for videos) | Videos (2026-12-24, D34) change no upstream file: a downloaded pack's records are merged into `library-data/catalog.json` by `svesht/pipeline/videos.py`, and upstream's own Videos page shows them; its English text is translated in `web/svesht.js` | n/a |
| `server.py` | Свещ's own films (2026-12-31, D36): one more row in `VROWS`, `disaster` („Бедствия и аварии“ through `web/svesht.js`), and in `videos_home()` the row „Picked for the guides“ is left out when it is empty and the library holds a Свещ video pack (its films are not tied to upstream's guide routes) | No |
| `web/index.html`, `web/app.js` | Loads `web/svesht-extras.js` (new, Свещ's own); `route()` gets one line that opens its page at `#/extras` | No |
| `web/svesht.css` | Hides the sidebar's Settings link (`#sideSettings`): upstream's "Library and local AI" page offers Lastbook's packs, its 17 GB model and its update notices | No |

Svesht's own tests for these changes: `svesht/pipeline/test_answercheck.py` (any Python 3) and `svesht/pipeline/test_assistant_svesht.py` (the app's `.venv`; its Wikipedia cases need libzim and are skipped without it).

## Encyclopedias (Bulgarian Wikipedia)

- Upstream reads every `*.zim` in `library-data/collections/` (`engine/encyclopedias.py`, `/zim/<file>/<article>` in `engine/library.py`, full-text search through the file's own Xapian index at `/api/collection-search`). Articles are served with scripts off (`ZIM_CSP` in `server.py`). `/api/library` lists the files as `zims`.
- `svesht/pipeline/add_wikipedia.py <file> --data <data folder>` checks a downloaded `wikipedia_bg_*.zim` and copies it there (no network; `--replace` swaps an older copy; `--sha256` compares with Kiwix's published checksum).
- `web/svesht.js` adds the Уикипедия sidebar row, the page with the licence, the banner on the guides page and the paragraph in About, only when `zims` is not empty. Without a file the pages stay closed.
- Search inside the file probably matches whole words only: in a test file built with libzim, „планини“ did not find „планина“. Not checked with a real Kiwix file. The app's top search shows Wikipedia's results under the guides', headed „В Уикипедия“.

## Merging from upstream

```bash
git remote add upstream https://github.com/Immortal-Protocols/lastbook.git
git fetch upstream
git merge upstream/main
```

After a merge: rerun both checks in `CLAUDE.md`, rerun upstream's tests, compare `translations/desktop/en.json` against `bg.json` for new keys, and update the commit at the top of this file.
