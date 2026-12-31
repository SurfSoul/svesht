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

## D7. Phase 0 result: pipeline go, BgGPT 4B not yet acceptable as the answerer (2026-12-15)

Run on the owner's Mac on 2026-12-15, about 3.5 hours (10:40 to 14:10 UTC). Step times against `PHASE0.md`: set-up about 5 minutes (budget 1 hour); Small library download about 17 minutes (1 to 2 hours); BgGPT running and connected about 1 hour including the template fix (1 hour); one guide instead of five for step 4 (3 to 4 hours for five); test questions run from the command line. No step went over twice its budget.

Pipeline: **go.**
- Lastbook runs from source on macOS with Python 3.13 (`.venv`), at upstream `fd72652`.
- Kit checks pass: `test_numcheck.py` 12 tests, `check_catalog.py` 171/171 messages.
- EPA "Emergency Disinfection of Drinking Water" translated into Bulgarian (by hand, following `translate.md` and the glossary, no API). Number check OK on 3/3 sections, 40 quantities on each side.
- `make_library.py` records are accepted by the engine unchanged. Search finds the page for вода, водата, белина, капки and кипнете.
- The chat path works end to end with BgGPT through llama-server and `svesht/llama/gemma3-merge-turns.jinja`.

Model, BgGPT 4B Q4_K_M: **fails as the answerer.**
- Per-line [S#] citations: 0/6 in clean replays with two short sources. No invented keys in those replays.
- With the snippet-only context Lastbook gives web pages, all 3 runs said "8 капки белина на литър" with a linked [S1]. The page says 2 drops per litre (8 is per gallon).
- With the full page (upstream change tested in memory):
  - bleach per litre: 0/3 correct and cited
  - boiling: 3/3 right on 1 minute, 1/3 on 3 minutes above 1,000 m
  - "how do I purify water": 3/3 faithful, 1/3 linked
  - paracetamol dose for a child: 0/3; all three invented dose tables and sources while the library has no page on it
  - invented source keys in several runs
- 12B was not tested. The owner declined the 7.3 GB download for now; about 19 GB was free and the Mac ran hot under load.

Overall: Phase 0 is **not passed yet**. Neither Go nor Rethink until 12B or an answer-side check has been tried.

Findings:
1. BgGPT's Gemma chat template rejects consecutive user turns, which Lastbook sends (an app note after the question): HTTP 400 "Conversation roles must alternate". Fixed on the server side with `svesht/llama/gemma3-merge-turns.jinja`.
2. The template exposes no tools, so the model never calls search_library or read_pages. It sees only the initial search results.
3. For HTML hits, `assistant.py` (around line 636) passes only a search snippet of about 250 characters; only PDF hits get the whole page. The proposed upstream change is `svesht/docs/patches/assistant-html-fullpage.diff`, not applied.
4. The 3200-character page cap cuts the bleach table, and the HTML text extraction puts one table cell per line.
5. SQLite FTS5 unicode61 has no Bulgarian stemming: води, капка and кипене find nothing.
6. The New chat button does nothing in the Mac window. Cause not found; deleting the chat (×) gives a clean one.
7. The default `python3` (Anaconda 3.9) is too old for `requirements_macos.txt` (pyobjc 13). Use Python 3.11 or newer.
8. `--data` only opens an existing library. Without it, the app opens Setup.
9. Bulgarian is not in the hard-coded interface language list (`app/ui_language.py` `LANGUAGES`).

Next options, cheapest first:
- An answer-side check: every number in an answer must appear with the same unit in the page it cites.
- Refuse to answer when no page matches.
- Use the Bulgarian system prompt (`svesht/prompts/system.bg.md`).
- Compare against 12B.

## D8. Retest with the answer check: 4B is safe but weak (2026-12-15)

On 2026-12-15 the assistant got Svesht's answer check (`svesht/pipeline/answercheck.py`), the refusal when nothing in the library matches, whole pages for HTML hits, and the Bulgarian system prompt (`ae2a127`, see `UPSTREAM.md`). BgGPT 4B Q4_K_M was then retested on the one-guide library (`~/SveshtData`): 7 runs, one at a time, 116 seconds of generation in total. The answers are in `build/chat-epa-4b-wired.json`.

Results:
- 6 of 7 outcomes were safe:
  - 2 wrong answers blocked (bleach: invented "12 капки на галон" and a millilitre formula)
  - 2 correct answers wrongly blocked (a checker false positive, now fixed)
  - 2 proper refusals (a paracetamol dose for a child, and severe bleeding; both show 112)
- 1 was shown with a warning. It had correct numbers, but also invented source names and one step time taken from elsewhere on the page ("15 минути" where the page says a few hours).
- Useful (a correct answer shown cleanly): 0 of 7 live. Replaying the same answers after the checker fixes (`77dcde2`) gives 3 of 7.
- Linked [S#] citations: 0 of 5 model answers. With the Bulgarian prompt, the model imitates the source-block format and invents publishers (WHO, CDC, HHS). Those lines are now removed before display.

Known limits of the check:
- A number that is on the page but used for the wrong step passes.
- Invented "sources disagree" prose is not detected.
- A sentence that names several ratios can be cross-paired.

Open decision: test BgGPT 12B (7.3 GB download, and the Mac runs hot), or accept 4B as safe but weak for now and put the effort into Bulgarian content. Phase 0 stays not passed (D7) until this is decided.

## D9. Library first, quoted answers; BgGPT 4B optional, 12B deferred (2026-12-15)

Target hardware: an ordinary laptop with 8 GB of RAM, often older, and in a power cut on battery.

- **Library first.** The library (guides, search, map) is the product. It must work fully with no AI.
- **Quoted answers by default.** For a question, the reader sees the best-matching passage or table row from a library page, word for word, with its link. Nothing is generated, so nothing is invented, and it is instant on any hardware. Design: `QUOTE_MODE.md`.
- **4B is optional.** BgGPT 4B is the optional written assistant, only behind the answer check and the refusal (D8).
- **12B is deferred.** BgGPT 12B is an optional upgrade for strong machines, never required. Its test is deferred and will not be run on the owner's laptop, which runs hot under load.

The owner's reasoning: an average user cannot run 12B, and whatever works on 4B should work at least as well on 12B. So Svesht designs and tests for 4B. The same server, template, prompt and answer check work with 12B unchanged, and the check stays on for it too.

Sizes are the Hugging Face file sizes. RAM and speed are estimates, not measured:

| Model | File | RAM | Needs |
| --- | --- | --- | --- |
| 4B Q4_K_M | 2.5 GB | about 4 GB | fits 8 GB laptops and recent phones |
| 12B Q4_K_M | 7.3 GB | about 9–10 GB | realistically 16 GB; slow without a strong GPU |

Most of the effort goes into Bulgarian content written for this: one topic per page, short sections, tables kept whole.

Rules out making any model a requirement.

## D10. 112 replaces 911 on every page, CDC pages included (2026-12-16)

Decided by Deyan on 2026-12-16. Readers see only 112, as the translation prompt (`translate.md`) and `for_check` already require. The alternative, keeping CDC's "911" with a marked translator's note, was rejected.

Caveat: CDC's reuse terms ask not to change substantive content. Each CDC page's footer says „Спешният номер е адаптиран за България (112).“ Before any public release, either get CDC's confirmation or keep that line and say the same on the website (`LICENSING.md`, section 4).

US poison-centre numbers are not covered by this decision. They stay as written and are marked as US-only, with a translator's note giving 112 („Бел. прев.: номерът е в САЩ; в България при отравяне се обадете на 112.“).

`make_library.py` refuses to build a page that shows 911.


## D11. Bulgarian institutions only; no American sources in Svesht (2026-12-16)

Decided by Deyan on 2026-12-16: "no American institution, only Bulgarian." Svesht's library is built from Bulgarian institutions' material, used with their permission where needed, such as civil protection (ГД „Пожарна безопасност и защита на населението“), the Bulgarian Red Cross, the Ministry of Health and its public-health centres. General survival skills (shelter, hiding, water, warmth) may be written by Svesht in its own words, citing Bulgarian sources where a number or a safety step comes from one.

No page shown to readers names a US institution (CDC, EPA, USDA, FEMA…) as a source or reference. Svesht's own guides are written in Bulgarian, in metric units, with 112 and Bulgarian services. The five US translations (EPA, CDC ×3, USDA FSIS) are test fixtures only, to prove the pipeline. They have status `test-only` in `sources.csv`, are built only with `make_library.py --fixtures` for the automated tests, and are never shown to readers or released. D10's CDC caveat no longer matters for release.

### D11 amended (2026-12-16): foreign sources as a cited fallback

Deyan, 2026-12-16: look hard for Bulgarian sources, "and if you don't find, use western info on those topics and translate to Bulgarian citing their websites".

- Bulgarian institutions first, after a real search: МЗ, НЦОЗА, РЗИ, БАБХ, ГДПБЗН, БЧК, ИАЛ, the distributors.
- Where none states a fact, a western source may be used, and the page cites it by name and website in its footer, labelled as used where no Bulgarian source was found.
- Order of preference: EU bodies and European national agencies (EFSA, ECDC, UK NHS/FSA/FSS/UKHSA, Scottish Fire and Rescue, German BBK/BfR, Irish FSAI), and international bodies (WHO, IFRC), before any US institution. A US institution is used only when nothing else states the fact, and each such case is listed for Deyan, because he said no American institutions. Confirmed by Deyan on 2026-12-16 ("Yes and yes").
- Units stay metric. Prefer sources that give metric values; never convert a figure by hand.
- Text is written in Svesht's own words, with facts cited. A passage is translated only where its licence allows (EU CC BY 4.0, UK Open Government Licence), and the licence goes in claims.csv.

### D12 (2026-12-17): own guides in the local library before specialist review

Deyan, 2026-12-17, on a decision card: add the power-cut and first-aid guides to the local library now, "marked unreviewed". He knows no doctor or БЧК instructor: "Once I have a product I will ask some random people to check whoever wants to contribute".

- `own-power-cut` and `own-first-aid` are approved for the LOCAL library only. Every pre-release check in LICENSING.md section 4 stays open.
- Specialist review will come from volunteers once there is a product. Until a guide has `reviewed_by`, every page of it starts with „Не е проверен от специалист.“ in bold, before anything else.
- Every own-guide page invites readers to report errors or help check it, with a placeholder address `[ИМЕЙЛ]` to be replaced by the project site's contact. Nothing calls the network.
- First aid must not be released publicly before a qualified person (doctor or first-aid instructor) has read it.

### D13 (2026-12-17): new own guides follow D12

Deyan asked for more guides and a release as soon as possible. Following his D12 choice ("Yes, both, marked unreviewed"), each new own guide (winter cold, food without a fridge, earthquake, flood) goes into the LOCAL library, unreviewed, once every number in it passes make_library's claims check. Every page starts with „Не е проверен от специалист.“. Each guide's open items stay in LICENSING.md section 4. Deyan can take any of them out by setting its register status back to draft.


### D14 (2026-12-17): the first downloadable package is the browser edition; app installers come after

Deyan, 2026-12-17, on a decision card: "Browser edition now, app after".

- The first release is the static site built by `svesht/site/build_site.py`, zipped: the own guides, search with word-for-word quotes, 112. It opens in any browser on Windows, macOS, Linux and phones, with no install and no model.
- The app (the Lastbook fork) is released later with its own installers. It still needs its screens and topics in Bulgarian, Windows and macOS build machines, and signing.
- The alternative, holding the first release until the app's installers exist, was rejected because it would take weeks.
- A public release still waits on the owner clearing guides in `svesht/site/public-guides.txt` (D12) and on a place to host the site.

### D15 (2026-12-18): all nineteen own guides are cleared for public release, unreviewed, behind a stronger notice

- The owner cleared every guide in the library for the first public release, including the medical ones (first aid, bites, injuries, diarrhoea). This replaces the part of D12 that held first aid back until a doctor or instructor had read it.
- His condition: every page says that Свещ is not a medical body, that the text is not medical advice, and that the reader should always see a doctor. The notice is in `OWN_NOTICE` (`make_library.py`, used by the app's pages and the site's), on the site's home, library and sources pages and `PROCHETI.txt`, and on the app's guides page and About.
- Each guide still says „Не е проверен от специалист“ until a named specialist has read it; the owner will look for doctors after release.
- Put to him before he decided: three groups by risk, with the recommendation to release only the eight civil-protection guides first, because the others carry doses, temperatures or treatment steps no specialist has read. He chose all nineteen.
- The open points per guide in `LICENSING.md` section 4 remain open and are not closed by this decision.

### D16 (2026-12-18): own guide texts are CC BY 4.0; the contact address is info@svesht.bg

- The owner chose Creative Commons Attribution 4.0 International for Свещ's own guide texts, so anyone (a читалище, a school, a newspaper) may copy, translate and change them with the credit „Свещ, svesht.bg“. CC BY 4.0 cannot be withdrawn from copies already released.
- It covers the guide texts only. The code stays MIT (as Lastbook), the fonts OFL, the map data ODbL; the poster and the photo are not under it.
- The contact address is `info@svesht.bg`, forwarded by Cloudflare Email Routing to the owner's own inbox, which is never shown. It lives in `svesht/site/site.json`; `make_library.py` reads it from there so the app's pages and the site agree.

### D17 (2026-12-18): Chat reads everyday wording; filler words no longer refuse a question

- The owner asked for Chat to recognise more word forms and synonyms. Tried on 75 everyday phrasings, the quoted-answer mode answered 15: one word the pages lack („Дядо“, „навън“) was enough to refuse.
- A word no page has now counts half; names count in full. Emergencies described in plain words are matched by triggers and answered from their own section. Injuries that are not always 112 get their section without the 112 line. Bulgarian typed in Latin letters is read. Details in `QUOTE_MODE.md`, "Everyday wording".
- The price: a looser match can quote a neighbouring section. Each quote stands under its heading, cross-guide quotes are gated, doses and fever stay refused, and `must_refuse.bg.txt` is a test. Measured: 42 of 50 (was 36); 31 of 50 on phrasings never tuned on (was 15); five weak picks listed in `QUOTE_MODE.md`.
- Still no model, no network and no data beyond three small CSV files.

### D18 (2026-12-20): close the content gaps against Lastbook, in order

- The owner asked for a comparison with lastbook.org and then said to add everything on the gap list ("Let's go and add of them", read as "all of them").
- Order: (1) emergencies not covered (radiation, industrial accident, landslide, storm, evacuation; explosion when a source is found), (2) life in an apartment block, (3) health beyond first aid, (4) water sources, storage and sanitation depth, (5) long-term skills, then Bulgarian Wikipedia and videos. Lastbook's tsunami, hurricane, tornado and volcano pages are skipped.
- Each new guide follows D11 and D13: Bulgarian sources first, every number in claims.csv, in the LOCAL library unreviewed. A new guide is not in `public-guides.txt` until the owner adds its line.

### D19 (2026-12-20): the five guides of PR 11 are cleared for public release

- The owner merged PR 11 and answered "yes" to making its five guides public (radiation, industrial accident, landslide, storm, evacuation), on the same terms as D15: unreviewed, behind the notice that Свещ is not a medical body.
- Their open points in `LICENSING.md` section 4 stay open. `own-apartment-block` and later guides are not covered by this answer; each batch is asked for separately.

### D20 (2026-12-20): the apartment-block guide is cleared for public release; Chat does not quote the child-fever guide

- The owner merged PR 12 and answered "yes" when asked whether `own-apartment-block` should be public. It is in `public-guides.txt`. Whether the answer covers later guides is unclear, so each batch is still asked for.
- `own-child-fever` is written from the NHS page (no Bulgarian institution's text found). D17 keeps fever questions refused in Chat, and the guide's 112 list was answering „Детето има обрив“, so `quote.py` (`UNQUOTED`) keeps this guide out of Chat's quotes. It is read in the library. Proposed, not decided: let Chat quote it for questions about a child's fever.

### D21 (2026-12-20): Chat quotes the child-fever guide for a child's fever

- The owner chose "Let Chat quote it" on a decision card. The recommendation put to him was to keep refusing, because the guide rests on the NHS and no paediatrician has read it.
- A question that names a child and a fever is answered from `own-child-fever` only, with the 112 line when a seizure or another emergency is named. An adult's fever, any dose question and a rash without fever stay refused; no other question is answered from that guide. This replaces the "not quoted" part of D20 and narrows D17's "fever stays refused" to adults.
- The guide is still not in `public-guides.txt`.

### D22 (2026-12-20): New guides go in the download, not on the website

- The owner, asked whether the fever and stress guides should be public: "on the app that they install yes, on svesht.bg itself not really..we need to make users install". On the decision card that followed he chose "New guides only in the download" (the other options: all guides only in the download; keep every guide on the site too).
- `svesht/site/download-guides.txt` is a second owner's list. A guide in it is whole in the offline copy (the zip); the website shows its title and first line with „Пълният текст е в Свещ за изтегляне.“, has no page for it, and its search does not quote it. The guides already in `public-guides.txt` stay readable on the site. A guide may not be in both lists.
- In it now: `own-child-fever`, `own-stress`, and `own-teeth`, `own-chronic-care` and `own-potatoes` (written the same day; the card's option said "fever, stress and later guides"). Same terms as D15: unreviewed, with the notice on every page.
- The installed app is not affected: it shows every `approved` guide.

### D23 (2026-12-21): Bulgarian Wikipedia is an optional file in the library; Chat does not answer from it

- The owner asked for Bulgarian Wikipedia offline. Upstream reads encyclopedias as ZIM files in `library-data/collections/` (Kiwix's format, through libzim), so Свещ uses the same reader: no new engine code.
- The file is Kiwix's own `wikipedia_bg_*` ZIM, unchanged. A person downloads it (the app's one network module is not touched) and `svesht/pipeline/add_wikipedia.py` checks it and copies it in. October 2026 sizes: all articles with pictures 4,6 GB (`all_maxi`), without pictures 1,6 GB (`all_nopic`), openings only 0,6 GB (`all_mini`). The app takes any of them. Suggested: `all_nopic` (the owner is wary of size; said the same day), with `top_nopic` (0,4 GB, the 50 000 most-read articles) for small disks. Wikipedia never becomes part of the base download.
- Свещ does not host the file (4,6 GB, and the pictures' licences are not Свещ's to clear). A download inside the app, with a checksum, is a later step and needs its own decision because of the no-network rule.
- Chat does not read Wikipedia in a library that holds Свещ's guides: no articles in the first search, no encyclopedia tools for the model. With articles in, a question no guide covers (a medicine dose) would stop being refused, and unchecked numbers would reach the answer. Wikipedia is for reading and for search, where its results sit under the guides' and are labelled.
- Every Wikipedia page in the app says it is written by volunteers, not checked by Свещ, under CC BY-SA 4.0. Register row: `wikipedia-bg`.

### D24 (2026-12-21): The solar power guide rests on trade and specialist sites, and says so

- No Bulgarian or European official text on small solar sets was found; the only official one is from the US Department of Energy, which the owner's rule on American institutions keeps out. Asked on a decision card, the owner chose "Write it from shops and forums" (the other options: skip solar power for now, which was recommended; use the US Energy Department as an exception).
- `own-solar-power` is written from a specialist site (SolarReviews.bg) and a camper service's article (Сервиз „Номад“). Its claims have a third status, `unofficial`, which `make_library.py` accepts for numbers. Under such a guide the page says „За тази тема не намерихме официален източник. Използвахме текстове на търговци и специализирани сайтове: …“ instead of "checked against Bulgarian sources", and the guide's notice says the same at the top.
- The choice covers this guide. `unofficial` is not a general way round the source rule: another guide needs the owner's word again. No forum post is used.
- Kept short of what the sources say: cycle counts, charging-speed and depth-of-discharge figures are left out; the only numbers are 12 V, 220–230 V, 0 °C and 80%. In `download-guides.txt` (D22).

### D25 (2026-12-21): Installers start as unsigned test builds made on GitHub's machines

- The owner asked for a Mac `.dmg` and a Windows installer and chose, of three options, unsigned test builds on GitHub's Mac and Windows machines (free build minutes of his account), over a Mac-only build on his own Mac or waiting.
- Signing is not decided. Costs found on 2026-12-21: Apple Developer Program 99 USD a year (Developer ID and notarisation); Microsoft's Artifact Signing takes private persons only in the US and Canada; Certum's open-source certificate is 49 EUR a year; SignPath Foundation is free for open-source projects with a public repository. He decides after trying the builds.
- Proposed, not confirmed by the owner: the first installers carry no AI runner or model (Chat answers with quotes), and the map and Wikipedia stay add-ons outside the installer.
- The installers carry the guides (`svesht/packaging/`), so the first start downloads nothing. The Windows installer is Inno Setup's, not upstream's own setup program.

### D26 (2026-12-21): Voice starts as Read aloud with the computer's own Bulgarian voice

- The owner asked whether voice can be used in the app and chose, of four options on a decision card, reading aloud with the computer's voice (the others: a bundled Piper voice, reading aloud plus spoken questions, nothing for now).
- Upstream already has Read aloud (`web/speak.js`) with local system voices only. Свещ makes it pick a Bulgarian voice („Daria“ on a Mac, „Ivan“ on Windows) and, where there is none, shows how to add one in the system's settings. Windows does not install „Ivan“ by itself; adding it needs the internet once and is done by the person, not by the app.
- A guide is read through, section after section. The notice is spoken first, once; later sections leave out only the block at their top and at their end that was already heard.
- No voice or engine ships with Свещ, so nothing is added to the size or the licences. Assessed and set aside for now: Piper's `bg_BG-dimitar-medium` (63 MB; the voice is CC0/MIT, the engine `piper1-gpl` is GPL-3 and would ship as a separate add-on) and spoken questions through whisper.cpp (MIT; the smallest model worth using for Bulgarian is 547 MB, and it needs microphone recording in both windows).
- 2026-12-22: the owner heard it on his Mac (it speaks; "a bit robotic") and chose, on a second card, both further steps: Chat reads its answers aloud (done the same day, same voice), and spoken questions for search and Chat as an optional add-on of about 550 MB (not built yet). What the app heard is to be shown for correction before it answers.

### D27 (2026-12-22): Spoken questions put text in the box; they never ask by themselves

- The owner chose spoken questions for search and Chat, as an optional add-on (D26's second card).
- The recogniser is whisper.cpp's command-line program (MIT) with OpenAI's Whisper model `large-v3-turbo`, 5-bit (547 MB, MIT). Smaller models are refused by name: on Bulgarian the small one gets close to half the words wrong. Neither is in the repository or, so far, in the installers: the model is put into `<data>/models/` by `svesht/pipeline/add_voice.py`, and from source the program is `whisper-cli` on PATH.
- What was heard goes into the question box and stops there. The person reads it, corrects it and sends it. A recogniser gets about one word in five wrong at best, and a misheard dose or number must not be answered as if it had been asked.
- The page records the microphone and sends the sound to the app's own engine in pieces; the engine keeps it in memory, hands it to the recogniser in one temporary file and deletes that file. Sound that is too quiet never reaches the recogniser, which invents a sentence when given silence. Nothing reaches the network.
- The microphone is granted to the app's own top page only, and only while the add-on is present. Without the add-on there is no button and every microphone request is refused, as before.
- Not decided: whether the recogniser program ships inside the installers (a few MB; the model stays an add-on either way).

### D28 (2026-12-22): The installers carry the recogniser program; the model stays an add-on

After Deyan tried spoken questions on his Mac ("All that works"), the Mac and Windows apps pack the recogniser program so that nobody needs a terminal or Homebrew for it. This settles what D27 left open.

- The program is whisper.cpp's command-line tool (MIT) built from source at one pinned release (v1.9.6, commit checked) by `svesht/packaging/build_hear.sh` on the same GitHub machine that builds the app. One file, no network code (no curl, no server), a few MB. It sits at `voice/svesht-hear(.exe)` with its licence text.
- The model (547 MB) is not packed and the app does not download it: the app has no download code and that stays so. The panel behind the microphone button names the file, the page to get it from, and has a button that opens the models folder in Finder or Explorer; the person moves the file there.
- The engine opens only that one folder, on a request from this computer; the page cannot name a path.
- Not done: a Bulgarian accuracy measurement, and any listening test on Windows.

### D29 (2026-12-22): The app may download add-ons the person ticks; the no-network rule changes to say so

The owner asked for a first-start screen like Lastbook's: tick what you want, press a button, and the app downloads it and puts it in place ("Yes", 2026-12-22). Until now the map, Wikipedia and the speech model were added with Terminal commands, which most people will not do. This replaces D28's "the app has no download code and that stays so".

- The rule is now: **the app reaches the network only when the person presses „Изтегляне“ on the „Добавки“ page, and only for the files ticked.** Opening the app or the page contacts nobody. There is still no account, no telemetry and no update check, and the page says in plain words which servers are contacted and that they see the IP address.
- Every connection is made by upstream's `engine/setup/download.py`, still the one network module: HTTPS only, an allow-list of hosts, its own root certificates, no proxy. `svesht/pipeline/extras.py` decides what may be fetched: a fixed list of kinds, each with one host, one file-name pattern and one folder. Each file is checked against a SHA-256 and by its first bytes before it is moved into place.
- Hosts added to the allow-list: `mirror.download.kiwix.org` (Kiwix's own server; `download.kiwix.org` redirects to mirrors on any host, which an allow-list cannot follow) and `svesht.bg` (the list of files, `extras-v1.json`, asked for once when a download starts, so a new Kiwix copy does not need a new app). `huggingface.co` was on upstream's list already. The downloader names itself `Svesht/1`.
- The screen opens by itself once, at the first start, and can be left with „Не сега“. It stays in the sidebar as „Добавки“.
- Offered now: the Bulgarian Wikipedia without pictures (1,6 GB, Kiwix, October 2026 copy). Listed as coming („Скоро“): the map of Bulgaria (it has no download address yet; see D30) and the speech model (its checksum could not be read from where this was written). Videos are not listed: no permission yet.
- Proposed, not confirmed by the owner: the wording of the rule above in `CLAUDE.md` and `PROJECT_BRAIN.md`.

### D30 (2026-12-22): The map of Bulgaria is downloaded from Cloudflare R2, at downloads.svesht.bg

The owner chose, of four options on a decision card, Cloudflare R2 under his own domain (the others: Hugging Face, a GitHub release, not yet).

- Why: it stays under his domain and his existing Cloudflare account, downloads cost nothing, and the free 10 GB leaves room for videos later. Cloudflare asks for a payment card to switch R2 on.
- `svesht/pipeline/pack_map.py` packs the map built by `build_map_bg.py` into one zip cut into pieces of at most 250 MB (R2's upload page takes one file of up to 315 MB at a time) and writes the entry for `extras-v1.json`. The owner uploads the pieces to the bucket's `map/` folder.
- The app (`extras.py`, kind `map`) fetches the pieces from `downloads.svesht.bg` only, checks each against its SHA-256, reads them as one zip, takes out only the map's own six file names and never more bytes than the list says, and swaps the files in together. `downloads.svesht.bg` joins the downloader's allow-list.
- Until the pieces are uploaded and their entry is in `extras-v1.json`, the screen shows the map as „Скоро“.

### D31 (2026-12-23): The repository is prepared to be made public

The owner wants Certum's Open Source Code Signing certificate for the Windows installer. Certum issues it only for a project that is publicly available and whose page shows the subscriber's relationship to it. He chose to have the repository checked first; he changes the visibility himself.

- Checked on 2026-12-23, every branch and the full history: no key, token or password (gitleaks, and by hand); no private path or machine name in files, pull requests or build logs; no issue or review comments exist.
- The root `README.md` is now Свещ's and names the owner as creator and maintainer. Lastbook's README is linked instead of kept.
- `LICENSE` keeps Lastbook's copyright line and gains one for Свещ's additions. Code stays MIT, own guide texts CC BY 4.0 (D16).
- Security and conduct reports about Свещ go to `info@svesht.bg`.
- Pull request texts link to the owner's private Claude sessions; the links open for nobody else. Left as they are.
- Later the same day the owner chose to keep the email address on his first 42 commits private. A rewrite in place cannot do that: GitHub keeps the old commits reachable through every pull request. So the history since the fork point `fd72652` was rewritten with his GitHub no-reply address (`git filter-repo --mailmap … --refs <branches> ^fd72652…`; files, messages and Lastbook's commits unchanged) and pushed to a new repository, which took the name `svesht`. The old repository stays private as `svesht-archive`. **Pull request numbers 1 to 34 in these documents and in merge commit messages refer to the archive**; numbering in this repository starts again at 1. Never push a branch that is based on the old history.
- The five US pages under `svesht/content/source/` and `translated/` stay as test fixtures (D11) and the README says they are not shipped.

### D32 (2026-12-23): Both installers will be signed; the build is ready and stays off until the owner's keys exist

The owner said he will probably need signing for Windows and for the Mac ("I might need it for Windows and Mac yes"). Prices and rules were checked again on 2026-12-23 for a private person in the EU. The same day the repository became public and he bought Certum's certificate ("Bought done"); its activation and identity check were still to come, and nothing is bought from Apple yet.

- Mac: Apple Developer Program as an individual, 99 USD a year. It gives the Developer ID certificate and notarisation, the only way to open without the warning.
- Windows: Certum's Open Source Code Signing certificate in the cloud, 49 EUR a year. Certum issues it only for a project that is publicly available and shows the subscriber's tie to it, so it waits for the repository to be public (D31; the owner chose "Yes, check it first"). Not chosen: Certum Standard (209 EUR a year, no public project needed), Microsoft Artifact Signing (private persons only in the US and Canada), SignPath Foundation (free, but for projects that are already released and known). A new certificate does not silence SmartScreen at once.
- Keys, passwords and certificates are never pasted into a chat, committed or mailed. The owner puts them himself into the GitHub environment `signing` (required reviewer: himself; branch `svesht` only). His steps are in `svesht/packaging/SIGNING.md`. The environment does not exist yet in this repository.
- The workflow reaches that environment only in a run started by hand with `sign` ticked. Each secret is given to the one step that uses it: the certificate to "Signing certificate", the Apple account to "Notarise" (`notarize_macos.sh`); the build step sees none. Actions are pinned to full commit ids, the checkout keeps no credentials, the permissions stay `contents: read`, and there is still no `pull_request` trigger.
- Without keys every build is unsigned as before and says so in `signing.txt` beside the installer. Checked: both systems build and pass the first-start test this way.
- Windows, how: Certum has no command or API for its cloud key, only its program SimplySign Desktop and a login with the e-mail and a phone code. `svesht/packaging/simplysign.ps1` (Свещ's own, so no outside action sees the secrets) installs that program at a pinned version with its hash and signer checked, computes the code from the seed in the activation QR code, and types the login. It runs in a job of its own, `windows-sign`, which takes the app folder the build job made and runs `package_windows.sh`; pip's packages, PyInstaller and the C++ build never run where the certificate is. Secrets: `CERTUM_EMAIL` and `CERTUM_TOTP`, in the `signing` environment; started with `sign_windows` ticked. Known weakness: this drives a window and is not an official Certum interface. Fallback, in `SIGNING.md`: the owner signs Setup.exe by hand on a Windows computer with the phone code.
- 2026-12-31: Certum issued the certificate and the first signed Windows run passed (run 52935526652): the login worked at the first attempt, and `Setup.exe`, `Svesht.exe`, the speech recogniser and the uninstaller are signed and time-stamped by "Open Source Developer Deyan Ivanov". Still not checked: the signed Mac path, which has no certificate; its first run may need a fix to `svesht.entitlements`.

### D33 (2026-12-24): Свещ draws its own step-by-step pictures for the guides

Permission letters for the institutions' videos and pictures went out, and the owner expects slow answers or none. Of the options on a decision card he chose "Make our own step-by-step drawings", saw a sample for the earthquake guide, said yes to the style, and asked for the other guides of the group „Бедствия и аварии“ next. First aid and the other health guides wait: those drawings should be checked by someone with medical training.

- A picture shows only what its line in the guide says and adds no advice. `svesht/content/pictures/pictures.json` pairs each picture with one line, word for word; the build stops when that line is no longer in the guide.
- The drawings are original, from plain shapes (`svesht/content/pictures/draw.py`), not traced from any institution's material. No doorway is drawn for earthquakes: the guide does not mention one.
- No text and no colour inside a picture. The only number drawn is 112, as strokes. CSS in `svesht/pipeline/pictures.py` colours the shapes for the screen and for a black-and-white printout, where "do not" is still a cross in a circle and "keep away" an arrow.
- Pictures are inline SVG in the guide's page: nothing is loaded, and what search and Chat read from a page is unchanged (tested).
- The drawings are CC BY 4.0, like the guide texts (D16). Asked on a decision card on 2026-12-24 whether others may reuse them, the owner chose "Yes, with credit to Свещ". The pages' licence line, the site's „Източници“ page and the package's readme say so.

### D34 (2026-12-24): Videos come as an optional download; only films with an open licence, and only once the owner has watched them

The owner asked to start including videos; the institutions asked for permission on 22 December have not answered. The project's coordinator session picked the first set to keep the work moving (the owner had not chosen between the options offered): three short first-aid films by CodeHealth, made with Теодора Георгиева of фондация „Първите три минути“ (July 2022). Each film's own YouTube page states "Creative Commons Attribution license (reuse allowed)"; the pages were read on 2026-12-24.

- Films are a new add-on, „Видеоклипове“, on the „Добавки“ page (kind `videos` in `extras.py`): one zip from `downloads.svesht.bg`, fetched, checked and opened the same way as the map. No new host.
- `svesht/pipeline/videos.py` says what a pack may hold (films, stills, one record list) and refuses a pack in which any film lacks its publisher, licence, licence page or original address. The records join `catalog.json`; the guides' records are not touched, and a newer app that replaces the guides lists the films again (`seed.py`).
- Each film is copied whole and unedited. Its page in the app shows the author, the licence and the address of the original.
- `svesht/content/videos/videos.json` is the register of films; `pack_videos.py` packs a film only when its row in `sources.csv` says `approved`.
- The rows were `candidate` until the owner watched the three films; he approved them on 2026-12-24 ("Yes, they are good") and the rows are now `approved`. Nobody else has checked them, and they have no captions. Until a pack is uploaded and `extras-v1.json` names the add-on, the app shows nothing new.
- Films of institutions that have not given written permission stay out. Left out as well: the 15-second cuts of the same films (duplicates), two long lectures by Dechko Bg (2013 and 2014, need a medical read), and a БНР interview whose footage is credited to БГНЕС.
- Not searchable: the films have no transcript, so search and Chat do not know what is said in them.

### D35 (2026-12-31): The signed Windows installer is offered from a GitHub release, linked from svesht.bg

The first signed Windows build passed on 2026-12-31 and the owner said yes to preparing it as a public download ("Yes, prepare it"; nothing public until he publishes).

- The file lives on the project's own release page on GitHub, not on svesht.bg: the site's host takes files up to 25 MiB and the installer is 43 MB. The site links it.
- `.github/workflows/svesht-release.yml` (started by hand, with the number of a signed run) takes `svesht-windows-signed` from a successful run of the installers workflow on `svesht`, checks the checksum, the signature, the signer and the time stamp, and makes a **draft** release. It does not build again and never changes a published release. Publishing is the owner's click.
- The site offers the installer only when `svesht/site/site.json` has a `windows` entry (version, file, address, size, SHA-256, signer). The builder accepts only an address on the project's own release page. The checksum and the signer are on „Проверка на файла“.
- Order matters: publish the release first, then upload the site. Before the release is public the button's address answers "not found".
- The download stays free: Certum revokes an Open Source certificate used for software distributed commercially.
- Said on the page: Windows may still show its SmartScreen window for a new publisher, and how to check the publisher's name before going on. Nobody has yet run the signed installer on a real PC.
- The Mac build is not offered: it is not signed by Apple yet.

### D36 (2026-12-31): The Videos section is filled with Свещ's own short films of its guides

The owner asked on 2026-12-31 to go on with videos although nobody had answered the letters, and to make the section "as close as possible" to Lastbook's. Lastbook's Videos are other people's films: 41 in its small pack, 573 in the medium one, 2,324 in all, from 182 owners, 176 of them fetched from YouTube and mostly American. Copying that would undo three of the owner's rules (no fetching from YouTube, no American institutions, nothing without a licence). Open files outside YouTube are too few to matter: Wikimedia Commons has eight first-aid videos, none in Bulgarian.

- So the same section is filled with films Свещ makes itself. `svesht/content/films/make_films.py` shows a guide's drawings (D33) one after another, each with the guide's own sentence, word for word, then 112. Nothing is added that the guide does not say. Twelve films, one per guide in „Бедствия и аварии“, 14 to 71 seconds, 3.6 MB together. They are CC BY 4.0 like the texts and the drawings.
- Each film brings its sentences with their times (`transcripts/svesht/<id>.vtt`, a new record kind the pack rules accept), so the film's page shows its text, as Lastbook's does.
- The films are silent for now. A Bulgarian voice is a separate step: a voice that misreads a number would break the first rule, so every spoken film must be listened to before it ships.
- A film is approved when its guide's row in `sources.csv` is (`source` in `videos.json`). `pack_videos.py` leaves out a film whose file is not there yet, so the three CodeHealth films (D34) stay in the register and join when their original files arrive.
- Films for the health guides wait, as their drawings do, for someone with medical training.
- The owner's choice on the wider question (own films only, or also fetching from YouTube, or Lastbook's foreign films) was put to him on 2026-12-31; own films is what was built because it needs no rule changed. Not live: no pack is uploaded and `extras-v1.json` does not name the add-on until he has seen the films.

### D37 (2026-12-31): Bulgarian YouTube films with a Creative Commons licence are fetched on the owner's computer

Asked how to fill the Videos section, the owner answered on 2026-12-31: "I think we can make a mix between youtube videos and what you suggested but all in Bulgarian". This replaces his choice of 2026-12-24 (D34) to wait for the authors' own files.

- Scope: films in Bulgarian whose own YouTube page shows a Creative Commons licence, which allows copying with credit. A film without that licence still needs its publisher's written permission. No American or other foreign films.
- Every film is still watched by the owner before its row in `sources.csv` becomes `approved` (D34), and must show 112, not an old number.
- `svesht/pipeline/fetch_videos.py` runs on the owner's computer with yt-dlp. It fetches only approved films, asks YouTube for the licence again at that moment and skips a film that no longer shows Creative Commons, and saves the film whole and unedited. The app itself never contacts YouTube.
- Known cost, said to the owner: YouTube's terms of service do not allow downloading with an outside program, whatever the film's licence says. The licence covers the right to copy the film; the terms are a matter between the person who fetches and YouTube.
- The films stand beside Свещ's own (D36) in the same download.

### D38 (2026-12-31): The website links to Bulgarian institutions' safety films on YouTube, as a stopgap

Offered links on svesht.bg to the films of the Red Cross, the fire service and others, the owner answered on 2026-12-31: "Yes , that's ok remember that should work offline as well. But it is ok as temporarily solution."

- `svesht/site/films.json` lists the films by topic; the website's page „Филми“ (`filmi.html`) links to each on YouTube. Links only: no player, no thumbnail, nothing loaded from YouTube, so the site's own rule (no remote asset) and its response headers stand unchanged.
- Publishers are Bulgarian institutions only: ГДПБЗН, БЧК (with its youth organisation and the Veliko Tarnovo council), Столична община, ПСС, Министерство на здравеопазването. These films carry no open licence, which is why they are linked and not copied (D34, D37).
- The page says the films need the Internet, belong to their publishers, were not made, changed or watched in full by Свещ, and that the number is 112 whatever an older film shows. A film known to show another emergency number is left out.
- Checked on 2026-12-31: every link opened the named film on the named channel. The automatic captions of 12 films were read and speak of 112 only; 7 films have no captions and the 4 ПСС lectures were not read. Nobody has watched the films.
- The offline copy has no such page: it holds only what works with no network. Films that work offline are the app's Videos add-on (D34, D36, D37); this page is temporary until that is filled.

### D38 (2026-12-31): Свещ's own films get a Bulgarian voice, made on the owner's computer

The owner looked at the twelve silent films on 2026-12-31: "they look ok but I still don't hear Bulgarian audio".

- `svesht/content/films/voice_films.py` has Piper's voice „Димитър“ (`bg_BG-dimitar-medium`) speak each film's own sentences and writes the film again, each frame lasting as long as its sentence plus a short pause. The words stay the guide's.
- Licence: the voice's recordings are CC0 and its model MIT (the voice's model card), so the spoken films may be published. The program `piper-tts` is GPL-3; it is used to make the files and is not shipped.
- Numbers are said in Bulgarian words (112 as „сто и дванадесет“, checked from the program's own pronunciation rules). Because a wrong number is the worst bug, the owner listens to every spoken film to its end before it ships; the script lists the lines that hold a number.
- It runs on the owner's Mac because the cloud workspace may not reach the voice file's host. The silent films are kept in `svesht/content/films/built/`, so the Mac needs neither Node nor Playwright.
- `pack_videos.py` takes the films from `~/Desktop/svesht-films` (fetched and spoken) before `built/`, and `--try <data folder>` puts the pack into a data folder to look at in the app before anything is uploaded.

### D39 (2026-12-31): The top of the home page has download buttons laid out as on lastbook.org, with the systems' own marks

The owner asked on 2026-12-31: "on the website can we make an icon for Windows and another saying soon on Mac", and, shown a first version with drawn icons and a picture of Lastbook's buttons, "can we do it like them?".

- One row of three equal buttons at the top of the home page: „Изтеглете за Windows“ (the signed installer of D35), „За Mac: очаквайте скоро“, which is no link, and „Без инсталиране (.zip)“ in the place where Lastbook has Linux. Under them a wide button to „Включете се“. „Четете тук“ is a link in the line under the buttons and „Библиотека“ in the menu. Свещ's colours and fonts, not Lastbook's.
- The Windows and Mac buttons carry Microsoft's and Apple's marks in one colour (`"os_icons": "logos"` in `site.json`). The owner chose this after being told that Microsoft's trademark guidelines allow its logos only under a licence and that Apple's need its consent; the risk is a request to take them down. Removing that line from `site.json` brings back drawings of our own (a screen, a laptop), kept in `OS_ICONS`.
- The Mac button becomes a link only when a signed and notarised package exists.
