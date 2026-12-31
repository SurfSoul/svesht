# Свещ: website and browser edition

One static site, built by `build_site.py` (standard library only), in the chosen look: retrofuturist on pine green
(palette and faces at the top of `src/style.css`). It is both the project's website and, zipped, the first downloadable
package: guides, search with word-for-word quotes, and 112, in any browser, with no install, no model and no network.

```bash
python3 svesht/site/build_site.py            # preview: every page says "Предварителна версия за преглед"
python3 svesht/site/build_site.py --public   # release: only the guides listed in public-guides.txt
python3 -m unittest svesht/site/test_build_site.py
```

Output goes to `build/site/` (ignored by git): `online/` is the website with `svesht-<version>.zip` and
`SHA256SUMS.txt`; `offline/svesht-<version>/` is what the zip holds. The same sources always give the same zip.

## What decides what ships

- A guide is shown only when its row in `svesht/content/sources.csv` is `approved` and every number stands in a verified
  claim. These are `make_library.py`'s own checks, called from here.
- A release (`--public`) also needs the guide's id in `public-guides.txt`. The file is empty until the owner clears a
  guide, and a release with nothing cleared refuses to build. A release also refuses unfilled placeholders. The contact address comes from `site.json` (`info@svesht.bg`); with none set, the pages leave the contact lines out.
- `download-guides.txt` (D22) is the owner's second list: a guide in it is whole in the zip, and the website only names it
  and points at the download (no page, no search text). A guide may not be in both lists.
- The build stops if any page shows 911 or loads anything from the network.

## Telling a genuine copy from an altered one

Anyone can change a copy before passing it on, zipped or installed. Three things answer that:

- The website's „Проверка на файла“ page shows the zip's version, size and SHA-256, with the one command to check it on
  Windows, macOS and Linux. The same checksum is in `SHA256SUMS.txt`. The same sources always give the same zip, so
  anyone can also rebuild it from this repository and compare.
- The offline copy's own page does not show a checksum (a changed copy could change it too). It says that only the
  official site's copy is genuine, and names the site once `site.json` has `site_url`.
- A signature, once the owner has a key. The private key stays with the owner and never enters this repository or a
  build machine. One time: `minisign -G`, then put the public key in `site.json` as `minisign_public_key`. Each release:
  build with `--public`, run `minisign -Sm build/site/online/SHA256SUMS.txt`, and upload `SHA256SUMS.txt.minisig`
  beside it. With a key set, the page explains the signature and links that file.

## Files

| Path | What |
| --- | --- |
| `site.json` | version, `date` (the day of the upload, shown beside the version; set it at each release), contact address, link to the source code |
| `site.json`, `windows` | the Windows installer the site offers (D35): version, file, address on the project's release page, size in bytes, SHA-256, signer. Without the entry the app is shown as „Очаквайте“. Publish the release on GitHub before uploading a site that has it |
| `site.json`, `os_icons` | `"logos"` puts Microsoft's and Apple's marks on the Windows and Mac buttons (the owner's choice, D39; they are those companies' trademarks). Leave the line out for drawings of our own |
| `release-notes.bg.md` | the text of a GitHub release, filled in by `.github/workflows/svesht-release.yml` |
| `../pipeline/extras-v1.json` | the app's list of add-on files; the build copies it to the hosted site as `extras-v1.json` (never into the zip), where the app's „Добавки“ page asks for a newer copy (D29) |

## The map's download (D30)

The map of Bulgaria is not on the site: it sits in a Cloudflare R2 bucket served at `downloads.svesht.bg`.

1. Build the map into a data folder (`svesht/pipeline/build_map_bg.py`).
2. `python3 svesht/pipeline/pack_map.py --data ~/SveshtData --out ~/Desktop/svesht-map` writes the pieces and `extras-map.json`.
3. Upload the pieces, one at a time, into the bucket's `map/` folder.
4. Replace the `map` item in `svesht/pipeline/extras-v1.json` with the content of `extras-map.json`, set `updated` to today, rebuild the site and upload it. Apps already installed pick the new list up from the site.
| `groups.json` | the library's topics, in order, each with its guides in order; the home page shows a tile per topic and the library page a shelf. The build stops when a guide is in no topic or in two |
| `news.txt` | „Какво е ново“ on the home page, newest first, one `YYYY-MM-DD \| text` per line; the first five show |
| `films.json` | The website's page „Филми“: topics, each with films of Bulgarian institutions on YouTube (`id`, `title`, `publisher`, `length`, `year`). Plain links out, website only (D38). Check that a link still opens the right film before adding or keeping it |
| `src/img/app-*.jpg`, `src/img/search.jpg` | pictures of the app and of the search for the home page; retake them when the look changes |
| `public-guides.txt` | ids cleared for public release |
| `download-guides.txt` | ids cleared for the download only (D22) |
| `src/pages/` | page templates; `base.html` is the frame |
| `src/style.css`, `src/search.js` | the look; search (word handling mirrors `svesht/pipeline/quote.py`, data passed in by the build) |
| `src/fonts/` | Unbounded and Golos Text (SIL OFL 1.1), subset to Latin and Cyrillic from the google/fonts repository |
| `src/img/retro-poster.jpg` | the owner's poster, byte for byte as he made it; a test checks it ships unchanged |

The app carries the same look through `web/svesht.css` (see `svesht/docs/UPSTREAM.md`).

## Not here yet

Wikipedia, the map,
and installers for the app itself.

## Hosting (svesht.bg on Cloudflare Pages)

The owner registered `svesht.bg` at Superhosting.bg on 2026-12-18. Cloudflare's registrar does not take `.bg`, so the name stays registered there and only its nameservers point to Cloudflare, which serves the site from Pages.

- `site.json` has `site_url: https://svesht.bg`; the verification page names it as the only genuine source.
- `python3 svesht/site/build_site.py --public` writes `build/site/online/`. That folder is the upload: Workers & Pages, Create application, Drag and drop your files (limits read 2026-12-18: 1,000 files, 25 MiB a file; the site is under 40 files and 4 MB).
- `online/_headers` sets the response headers on Pages: a content policy that allows the site's own files only, no framing, no referrer. It is not in the zip.
- An apex domain on Pages must be a zone in the same Cloudflare account, so the order is: add `svesht.bg` to Cloudflare, change the nameservers at Superhosting to the two Cloudflare names, wait until the zone is active, then add `svesht.bg` under the Pages project's Custom domains.
- A new release is a new upload of the whole folder to the same project. Publishing is the owner's step; nothing here uploads.

