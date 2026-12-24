# Свещ's installers

Upstream's `packaging/` builds Lastbook, whose first start downloads Lastbook's library. Свещ's builds live here and
carry the guides inside, so the app opens on them with no download.

| File | What it is |
| --- | --- |
| `build_seed.py` | Builds the library that ships inside the app: `make_library.py` with all its checks, then upstream's index builder. Writes `svesht-seed.json` (version, number of guides, an id made from the pages). |
| `seed.py` | Runs in the app. First start: copies the bundled library to the app's own data folder. A newer app: replaces the guides an older one put there, and nothing the person added (Wikipedia, the map, notes). Never touches a folder named with `--data`. |
| `test_seed.py` | `python3 -m unittest svesht/packaging/test_seed.py` |
| `svesht_macos.spec`, `build_macos.sh` | The Mac app and its `.dmg` (Apple Silicon, macOS 14 or later). Needs `uv`. Output in `derived/svesht-build/mac/<date-time>/`. |
| `build_windows.sh`, `svesht_windows.iss` | The Windows app and `Svesht-<version>-Setup.exe` (64-bit; Inno Setup 6, per-user, in Bulgarian). Run in Git Bash on Windows. Output in `derived/svesht-build/win/`. |
| `smoke_macos.sh`, `smoke_windows.ps1` | Start a built app once on a clean account and check the first start: guides copied, library opened, no error in the log. The Windows one installs and uninstalls too. |
| `SIGNING.md`, `svesht.entitlements` | How signing is turned on (secrets, costs, the owner's steps) and what the signed Mac app asks of macOS. Off until the secrets exist. |
| `package_windows.sh` | The last part of the Windows build: signs when a certificate is named, then packs Setup.exe. `build_windows.sh` runs it; the signing job runs it alone. |
| `simplysign.ps1` | Logs Certum's SimplySign Desktop in on the build machine so `signtool` can use the cloud certificate. Used only by the signing job; its `-SelfTest` runs in every build. |
| `make_icons.py`, `icon/` | The app icon: the pixel star on a pine-green tile. The files in `icon/` are committed; rerun the script only when the star changes. |

`.github/workflows/svesht-installers.yml` runs the builds on GitHub's machines and attaches the results to the run.

## What the builds are not, yet

- Not signed. The Mac app is ad-hoc signed by the build tool only, so macOS refuses it until the person allows it in
  System Settings, Privacy & Security. Signing needs an Apple Developer account (Developer ID and notarisation).
  Windows shows its "unknown publisher" warning for the installer; signing needs a code-signing certificate.
- No local AI: no runner and no model. Chat answers with quotes from the guides.
- No map and no Wikipedia inside: both are added to the data folder by hand (`svesht/pipeline/build_map_bg.py`,
  `svesht/pipeline/add_wikipedia.py`). The app's own data folder is `Svesht/LastbookData` under
  `~/Library/Application Support` (Mac) or `%LOCALAPPDATA%` (Windows).
- No update check. A new version is a new download from svesht.bg.

## Speech recogniser

`build_hear.sh <folder>` builds the program for spoken questions (whisper.cpp at a pinned release, MIT) on the system the app
is built for, checks that it starts and knows the options `svesht/pipeline/hear.py` passes, and, when the smallest check model
can be fetched, that it writes the words of whisper.cpp's own sample. Build the app with `SVESHT_HEAR=<folder>` and the program
is packed as `voice/svesht-hear(.exe)` with its licence text; without the variable the app is built without it. No model is
ever packed: a person adds it (the app's panel names the file and opens the folder).
