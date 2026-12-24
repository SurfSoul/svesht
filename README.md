# Свещ (Svesht)

**Свещ е безплатна офлайн библиотека на български за хората в България: практични наръчници за бедствия и трудни дни, Уикипедия на български, карта на България и незадължителен местен ИИ. Работи без интернет, без регистрация и без проследяване.**

Свещ ("candle") is a free, offline library in Bulgarian for people in Bulgaria. It puts practical guides (water, power cuts, first aid, earthquake, flood, winter, food and more), an optional offline Bulgarian Wikipedia, an offline map of Bulgaria and an optional local AI on one computer. The emergency number it shows is 112. There are no accounts, no telemetry and no charge.

- Website and downloads: <https://svesht.bg>
- Contact: info@svesht.bg

## Who makes it

Свещ is created and maintained by **Deyan Ivanov** ([@SurfSoul](https://github.com/SurfSoul)), a private person, as a non-commercial public-good project. He owns this repository and the `svesht.bg` domain, and he publishes the builds. Nothing here is sold, and there is no company behind it.

## Based on Lastbook

Свещ is a fork of [Lastbook](https://github.com/Immortal-Protocols/lastbook) (MIT), forked at commit `fd72652` (app version 1.1.27). The engine, the desktop app and most of the code in this repository are Lastbook's work. Свещ is not affiliated with or endorsed by the Lastbook project. Everything Свещ adds lives under [`svesht/`](svesht/), plus the Bulgarian interface catalogue `translations/desktop/bg.json`; the upstream files it changes are listed in [`svesht/docs/UPSTREAM.md`](svesht/docs/UPSTREAM.md). For how the Lastbook engine itself works, read [Lastbook's README](https://github.com/Immortal-Protocols/lastbook#readme).

## What is in it

| Part | Where | Notes |
| --- | --- | --- |
| Guides in Bulgarian | `svesht/content/own/` | Свещ's own texts. Every number is backed by a named source in the guide's `claims.csv`. The guides are **not yet reviewed by a specialist** and say so on every page. Свещ is not a medical body: in an emergency call 112, and for health questions ask a doctor. |
| Website and browser edition | `svesht/site/` | Builds <https://svesht.bg> and a zip that opens from a folder in any browser. |
| Desktop app | `app/`, `web/`, `svesht/packaging/` | Lastbook's app with Свещ's look and Bulgarian interface; Mac and Windows installers. |
| Chat | `assistant.py`, `svesht/pipeline/quote.py` | Answers with word-for-word quotes from the library and links to the page. It refuses when the library has no answer, and it never gives a medicine or a dose. |
| Add-ons | `svesht/pipeline/extras.py` | Bulgarian Wikipedia (Kiwix), the map (OpenStreetMap data) and the speech model are optional downloads. The app reaches the network only when a person presses „Изтегляне“ on the „Добавки“ page, for the files they ticked. |

Where the work stands: [`svesht/docs/STATE.md`](svesht/docs/STATE.md). Why things are the way they are: [`svesht/docs/DECISIONS.md`](svesht/docs/DECISIONS.md).

## Run from source

Needs Python 3.11 or later.

```bash
python3 -m venv .venv
.venv/bin/pip install -r packaging/requirements_macos.txt      # Windows: requirements_app.txt
.venv/bin/python svesht/pipeline/make_library.py --own svesht/content/own --sources svesht/content/sources.csv --data ~/SveshtData
LASTBOOK_LIBRARY=~/SveshtData/library-data .venv/bin/python engine/library.py build
.venv/bin/python app/main.py --data ~/SveshtData
```

Details, Linux and the browser version are in [`svesht/docs/UPSTREAM.md`](svesht/docs/UPSTREAM.md); the installers are in [`svesht/packaging/README.md`](svesht/packaging/README.md).

Checks to run before a change:

```bash
python3 -m unittest svesht/pipeline/test_numcheck.py
python3 svesht/pipeline/check_catalog.py translations/desktop/en.json translations/desktop/bg.json
```

## Licences

- **Code:** [MIT](LICENSE). Copyright (c) 2026 Lastbook contributors; Свещ's additions copyright (c) 2026 Deyan Ivanov and Свещ contributors.
- **Свещ's own guide texts** (`svesht/content/own/`) and its step-by-step drawings (`svesht/content/pictures/`): [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- **Third-party software, fonts and data** keep their own licences: [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md). The fonts Unbounded and Golos Text are under the SIL Open Font License. Bulgarian Wikipedia is CC BY-SA 4.0; the map uses OpenStreetMap data (ODbL, © OpenStreetMap contributors). Neither is stored in this repository.
- **Sources:** every document has a row in [`svesht/content/sources.csv`](svesht/content/sources.csv); nothing goes into the library without an approved row. The working checklist is [`svesht/docs/LICENSING.md`](svesht/docs/LICENSING.md).
- The files under `svesht/content/source/` and `svesht/content/translated/` are test fixtures from US government pages (EPA, CDC, USDA FSIS). They are machine-assisted translations used to test the pipeline and are **not** part of the library Свещ ships.

## Contributing and reporting problems

Corrections to a guide are the most useful help, above all from doctors, first-aid instructors, firefighters and civil-protection specialists. Write to info@svesht.bg or open an issue. For a security or privacy problem, see [`SECURITY.md`](SECURITY.md). Changes that are not specific to Bulgaria are better sent to [Lastbook](https://github.com/Immortal-Protocols/lastbook) itself.
