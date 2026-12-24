# Свещ: licensing checklist

This is a working checklist, not legal advice. Before the first public release, have someone qualified read the Gemma terms and the GPL points.

## 1. Lastbook code (MIT)

- [ ] Keep `LICENSE` with "Copyright (c) 2026 Lastbook contributors" in the repo and in every distributed build.
- [ ] Add Свещ's own copyright line for new code; keep it MIT so changes can flow upstream.
- [ ] Do not use the Lastbook name or icon in a way that suggests the Lastbook project endorses Свещ. Say "based on Lastbook" in About and the README.
- [ ] Keep `THIRD_PARTY_NOTICES.md` current with what the builds bundle.

## 2. BgGPT and Gemma (Gemma Terms of Use)

BgGPT 3.0 is distributed under the Gemma Terms of Use (the model page lists `license: gemma`). Redistribution of Gemma and model derivatives is allowed under conditions. As read from the archived April 2024 terms:

- [ ] Include the use restrictions as an enforceable provision in Свещ's own terms of use.
- [ ] Give every recipient a copy of the Gemma Terms of Use.
- [ ] Ship a "Notice" text file with the exact sentence the terms prescribe (section 3.1). Copy it from the live terms page into `NOTICE.gemma.txt`; do not paraphrase it.
- [ ] If you modify model files (for example by converting or quantizing them yourself), mark the modified files prominently as modified. Using INSAIT's official GGUF files unchanged avoids this.
- [ ] Read the Gemma Prohibited Use Policy and check the assistant's behaviour against it, especially anything about claims of expertise in health.
- [ ] Reread the current terms (last modified 1 April 2026) before release. Gemma 4 has a separate licence and does not apply to BgGPT 3.0.

Design choice that keeps this simple: the model is an optional download fetched from Hugging Face at setup, as upstream does. The terms are shown at that step and the app never bundles the weights.

## 3. GPL components in the app bundle

Upstream's builds bundle python-libzim (GPL-3.0-or-later), libzim (GPL-2.0) and Xapian (GPL-2.0-or-later) to read ZIM encyclopedias. Distributing a binary that includes them brings GPL obligations.

- [ ] Find out how upstream meets them (source offer, notices in the installer) and do the same.
- [ ] Include the GPL texts and a clear pointer to the corresponding source for those components.
- [ ] Get advice on whether bundling them affects the licence of the combined app as distributed.

### Speech recognition (program shipped, model an add-on)

Spoken questions (D27, D28) use whisper.cpp (MIT, © The ggml authors) and OpenAI's Whisper `large-v3-turbo` model in whisper.cpp's format (MIT). Since 2026-12-22 the installers carry the recogniser program, built from whisper.cpp's source at tag v1.9.6 by `svesht/packaging/build_hear.sh`, as `voice/svesht-hear`, with whisper.cpp's licence text beside it (`voice/LICENSE-whisper.cpp.txt`) and a row in `THIRD_PARTY_NOTICES.md`. The model is in no repository, download or installer: a person fetches it and puts it in the models folder (or `add_voice.py` copies it in). The model's licence was read from the whisper.cpp and openai/whisper repositories, not from the model page itself.

## 4. Library content

Every document keeps its owner's licence. Translation is a separate right from redistribution.

- [ ] One row per source in `svesht/content/sources.csv`; only `status: approved` rows ship.
- [ ] For Creative Commons sources: credit the author, name the licence with a link, say that the text was translated and by what means. Share-alike (SA) applies to the translation. Non-commercial (NC) is compatible only while Свещ takes no money for it. No-derivatives (ND) forbids translation.
- [ ] For WHO and other IGO licences: add the translation disclaimer the licence prescribes, in Bulgarian and as worded by the publisher.
- [ ] For permissions by email: keep the email in `svesht/content/permissions/` and reference it in the row.
- [ ] Credits page generated from the register, in the app and on the website.

- [ ] CDC pages (re-vet before any public release): CDC's reuse terms ask not to change substantive content, but Svesht replaces 911 with 112 (D10). Either get CDC's confirmation that localising the emergency number is acceptable, or keep the footer line „Спешният номер е адаптиран за България (112).“ on every CDC page and say the same on the website. The four guides approved on 2026-12-15 are for the local test only; re-vet each row in `sources.csv` before release.

- [ ] Own guide `own-drinking-water` (approved for the local library 2026-12-16, not for release). Before any public release:
  - verify the bleach strengths on real Bulgarian labels (Белизна, ACE, Domestos…) against the guide's "до 5% хлор"
  - find the МЗ originals: the 2005 МЗ/НЦООЗ flood instruction (or a newer one) and the October 2025 post-flood advice (read through a news site)
  - boiling (5–15 min) and bleach (2–3 drops per litre) follow МЗ where БЧК differs (3–5 min; 4 drops per litre for 5,25%); Deyan accepted the draft as written
  - the БЧК leaflets say American Red Cross funded them; accepted for now because the publisher is БЧК; confirm with Deyan before release
  - a specialist review, then fill `reviewed_by`
- [ ] Own guide `own-power-cut` (in the LOCAL library since 2026-12-17, unreviewed, D12; not for release). Before any public release:
  - confirm the UK pages it relies on (Food Standards Scotland, NHS, Scottish Fire and Rescue) are under the Open Government Licence; we use facts only, in our own words
  - find the МЗ original of the 2025 post-flood advice (now read through a news site) and read the ЕРМ Запад outage page in full (now a search excerpt)
  - a specialist review, then fill `reviewed_by`
- [ ] Own guide `own-winter-cold` (LOCAL library, unreviewed, D13). Before any public release:
  - frostbite: БЧК's winter page says rub gently; БЧК's first-aid site and NHS say do not rub. The guide says do not rub
  - severe hypothermia: БЧК allows a hot-water bottle or warm stones (not on the skin); NHS says no hot-water bottles. Left out
  - 18 °C at home and the at-risk groups come from NHS only; no Bulgarian source found
  - a specialist review, then fill `reviewed_by`
- [ ] Own guide `own-food-no-fridge` (LOCAL library, unreviewed, D13). Before any public release:
  - the temperatures (2 hours, 5 °C, 60 °C, 70 °C) come from EFSA only; no Bulgarian consumer page with figures was found (БАБХ, МЗ, РЗИ)
  - reheating home-canned food (toxin destroyed in 10 minutes at 80 °C) is from ЦОРХВ, which calls it „желателно“; the reviewer decides whether lay readers keep it
  - ЦОРХВ gives two bleach ratios for cleaning after a suspicious jar (1:5 in the text, 1:8 in its box); the guide uses 1:5
  - parts of the ЦОРХВ document rely on the USDA home-canning guide; only facts ЦОРХВ states itself are used
  - infant feeding follows the МЗ/НЦООЗ flood instruction (2005, OCR text); formula and rehydration recipes left out. Food that keeps without cooling is left out: no source read yet
  - a specialist review, then fill `reviewed_by`
- [ ] Own guide `own-earthquake` (LOCAL library, unreviewed, D13). All sources Bulgarian (ГДПБЗН, СДПБЗН). Before any public release:
  - СДПБЗН (Sofia) still lists the doorway as a safe place and leaving within about 10 seconds; the national ГДПБЗН page does not. The guide follows ГДПБЗН
  - НИГГГ-БАН has no public advice page that I found; worth asking them to read it
  - a specialist (civil protection) review, then fill `reviewed_by`
- [ ] Own guide `own-flood` (LOCAL library, unreviewed, D13). All sources Bulgarian (ГДПБЗН, МЗ/НЦООЗ). Before any public release:
  - ГДПБЗН allows crossing calm water with a safety rope and driving through water below the axles; the guide leaves both out and adds, from the UK Environment Agency, "do not drive through a flooded road; 30 cm of flowing water can float a car"
  - cleaning a flooded home and disinfecting a well: no Bulgarian step-by-step found; the guide only says a flooded well must be cleaned, disinfected and checked before use
  - a car stuck in water is not covered
  - children's fever: no official Bulgarian lay advice found (only clinics); left out of every guide
  - a specialist (civil protection, РЗИ) review, then fill `reviewed_by`
- [ ] Own guide `own-emergency-kit` (LOCAL library, unreviewed, D13). All sources Bulgarian (МВР/ГДПБЗН leaflet, БЧК leaflet). Before any public release:
  - БЧК checks food every 3 months and the kit once a year; ГДПБЗН checks it twice a year when the clocks change. The guide gives both
  - over-the-counter medicines in the БЧК list (paracetamol, aspirin and others) are left out on purpose: medicines are for the reader's doctor
  - a review, then fill `reviewed_by`
- [ ] Own guide `own-wildfire` (LOCAL library, unreviewed, D13). All sources Bulgarian (ГДПБЗН, ИАГ). Before any public release:
  - a car caught in a wildfire and returning home after one are not covered: no Bulgarian source found
  - the fire-season ban (until November, 100 m) is from a 2019 ИАГ news item; check the current Forests Act wording
  - a specialist (fire service) review, then fill `reviewed_by`
- [ ] Own guide `own-heat` (LOCAL library, unreviewed, D13). Before any public release:
  - heat stroke: РЗИ Кюстендил gives cold sweetened drinks; the guide gives none (the person may be confused); the doctor decides
  - hottest hours: МЗ says 12-16 h, NHS 11-15 h; the guide follows МЗ
  - НИМХ heat warning codes are not explained: only an НЦОЗА interview gives figures; read НИМХ's own page first
  - the first-aid steps for heat exhaustion and heat stroke come from NHS; РЗИ and БЧК say similar things
  - a specialist review, then fill `reviewed_by`
- [ ] Own guide `own-bites` (LOCAL library, unreviewed, D13). Medical: a doctor must read it before any public release.
  - snake-bite "don'ts" (no sucking, cutting, tight bands, aspirin or ibuprofen) come from the NHS; БЧК does not list them
  - the anaphylaxis steps (auto-injector in the outer thigh, second dose after 5 minutes) come from ERC/RCUK 2025; no Bulgarian lay source found
  - washing an animal bite for 15 minutes comes from WHO; no Bulgarian official page found. Bulgaria has declared itself free of rabies in animals (WHO page); the guide still sends every bite to a doctor
  - tick diseases come from a Burgas municipality page citing РЗИ Бургас (2018); ask НЦЗПБ or an РЗИ to confirm. "Fever with bleeding after a tick bite: call 112" is our rule for CCHF
  - ice wrapped in a cloth, and "see a doctor the same day" after a bite, are our readings
- [ ] Own guide `own-diarrhoea` (LOCAL library, unreviewed, D13). Medical: a doctor must read it before any public release.
  - no home rehydration recipe on purpose: БЧК's recipe (½ teaspoon baking soda "и соли", 3 tablespoons sugar per litre) is unclear and in spoons, not metric; the guide sends readers to pharmacy sachets used as labelled
  - the signs of dehydration, the "call 112" signs and the advice for children (no juice, do not dilute formula) come from the NHS; no Bulgarian official lay page found
- [ ] Own guide `own-phone-news` (LOCAL library, unreviewed, D13). Sources Bulgarian (МВР, Directorate 112, ГДПБЗН, СДПБЗН, БЧК), plus the NHS carbon monoxide line.
  - whether 112 works without a SIM card or credit: no Bulgarian official source found; left out
  - saving phone battery and SMS versus calls: no official source found; left out. bg-alert.bg could not be read (site refused the fetch); the BG-ALERT facts come from ГДПБЗН and an МВР news item
- [ ] Own guide `own-toilet-hygiene` (LOCAL library, unreviewed, D13). Thin on purpose.
  - how to set up and use a bucket toilet, how much bleach to add, and how to get rid of the waste and keep it away from water sources: only American county pages describe it; left out (US only as a last resort, and none of these is a national body)
  - water-saving and camping-toilet points come from the German BBK; the kit items from БЧК
- [ ] Own guide `own-injuries` (LOCAL library, unreviewed, D13). Medical: a doctor must read it before any public release.
  - nosebleeds come from the NHS only (no Bulgarian source)
  - "rest" and "elevation" for sprains are not in БЧК's page and are left out; cooling (at most 20 minutes) is from БЧК
  - "has lost consciousness → 112" merges two БЧК lists (brief loss of consciousness → doctor); the guide takes the safer reading
- [ ] Own guide `own-drowning` (LOCAL library, unreviewed, D13). Sources БЧК (water rescue service), ERC 2025 for "rescue breaths first".
  - beach flags: the БЧК teachers' book gives green, yellow, red; tourist sites also describe white and black flags. The guide follows БЧК; ask the water rescue service for the current scheme
  - ice on lakes and rivers: no Bulgarian source found; left out
  - "within 8 hours of alcohol" and "1-2 hours after a big meal" are БЧК's figures
- [ ] Own guide `own-mountain` (LOCAL library, unreviewed, D13). All sources Bulgarian (ПСС, ГДПБЗН).
  - ПСС 24-hour post numbers (02 963 2000, 0887 100 237) read on pss-bg.bg on 2026-12-17; the old 1470 is not used. Re-check on the day of release
  - avalanche rescue: "call 112 but do not wait" and "dig out the face first and check breathing" are our readings; ask ПСС to read the section
  - getting lost, fog and mountain huts are not covered: no ПСС or БТС page on them read yet
- [ ] Own guide `own-home-fire` (LOCAL library, unreviewed, D13). All sources Bulgarian (ГДПБЗН on mvr.bg and pojarna.com, its text on a municipal site, БЧК).
  - pan fires: the ГДПБЗН text says switch off if safe, never water, do not fight it, go out and call 112. Covering the pan with a lid or a fire blanket is NOT in it and is left out
  - fire blankets are not covered: no Bulgarian source found
  - high-rise specifics beyond "stairs, not the lift" are not covered
- [ ] Own guide `own-gas-leak` (LOCAL library, unreviewed, D13). Sources Bulgarian (ГДПБЗН, Овергаз Мрежи), plus the NHS line on carbon monoxide.
  - only Овергаз's emergency line (0800 11 211) is given, read on overgas.bg on 2026-12-17; the other licensed distributors' lines (Ситигаз, Аресгаз and others) are not checked yet, so the guide says "its own emergency line or 112". Re-check on the day of release
  - natural gas has an added smell too, but only the LPG garlic smell is stated by a source; the guide says so only for LPG
  - КЕВР and ДАМТН pages were not read; the yearly inspection duty comes from Овергаз's pages
- [ ] Own guide `own-first-aid` (in the LOCAL library since 2026-12-17, unreviewed, D12; not for release). The highest-risk text in the project. Before any public release:
  - it must be read and corrected by a doctor or a БЧК first-aid instructor; put their name in `reviewed_by`
  - aspirin for chest pain: ERC 2025 and Resuscitation Council UK advise it (RCUK: 300 mg, adults, not if allergic); БЧК says never give medicines yourself. Left out; the reviewer decides
  - tourniquet (5–7 cm above the wound): ERC/RCUK 2025 only, not in the БЧК pages; the reviewer decides whether lay readers keep it
  - burns: БЧК says cool more than 10 minutes and until the pain eases; NHS says 20 minutes; ERC 2025 no longer covers burns. The guide follows БЧК
  - CPR depth: the БЧК first-aid site and ERC 2025 say 5–6 cm; an older БЧК page says 4–5 cm. The guide follows 5–6 cm
  - poisoning: the guide gives 112 only. The toxicology number at „Пирогов“ is not confirmed: МОСВ lists +359 2 9154 233 (24/7, free), pirogov.eu shows 02 9154 411 and 02 9154 213; confirm with „Пирогов“ or МЗ before adding one
  - infants under 1 (choking, CPR) are left out on purpose; add only from a source the reviewer approves
  - the БЧК first-aid site shows no date; confirm with БЧК that it is current

- [ ] Own guide `own-radiation` (LOCAL library, unreviewed, D13/D18; not in `public-guides.txt`). Sources Bulgarian: the two leaflets ГДПБЗН links from its radiation page (its own, and АЕЦ „Козлодуй“'s emergency-readiness instruction).
  - both leaflets are undated and old (they name „Хоризонт“ and „Канал 1“); confirm with ГДПБЗН and АЕЦ „Козлодуй“ that the shelter, iodine and evacuation steps and the monthly siren test (third Tuesday, 11:00) still stand
  - no iodine dose is given, on purpose; the guide says only "after an order of the Ministry of Health, by the scheme given"
  - left out: gas masks, the meat-soaking recipe, the list of "safer" foods, the evacuation pass for private cars in the 30 km zone
- [ ] Own guide `own-chemical-accident` (LOCAL library, unreviewed, D13/D18; not in `public-guides.txt`). Sources Bulgarian: ГДПБЗН's page, and Община Брезник's rules for the vehicle and after-the-accident lines.
  - left out until a specialist reads them: which floor to go to (chlorine sinks, ammonia rises), cloths soaked in soda or citric acid, first aid for chlorine or ammonia poisoning
- [ ] Own guide `own-landslide` (LOCAL library, unreviewed, D13/D18; not in `public-guides.txt`). Source: the MVR text on landslides (ОДМВР Благоевград; the same text in municipal rules).
  - the warning signs of a moving slope and sudden mudflows or rockfalls are not in any Bulgarian source read; left out. Ask МРРБ's geoprotection companies („Геозащита“) for a public text
- [ ] Own guide `own-storm` (LOCAL library, unreviewed, D13/D18; not in `public-guides.txt`). Source: ГДПБЗН „При други опасности“, two details from Община Брезник.
  - "switch off mobile phones" is in the ГДПБЗН text and left out; hail is not covered; the line on a person struck by lightning points to the first-aid guide and needs an instructor's read
- [ ] Own guide `own-evacuation` (LOCAL library, unreviewed, D13/D18; not in `public-guides.txt`). Sources: the Kozloduy instruction and ГДПБЗН leaflet, Община Брезник.
  - the steps are generalised from the Kozloduy and flood rules; helping neighbours, calling 112 when one cannot leave, and not returning until allowed are our own lines. Ask ГДПБЗН how people who cannot walk are evacuated
  - an explosion nearby (Lastbook has a page) is not covered: no Bulgarian source read yet
- [ ] Own guide `own-apartment-block` (LOCAL library, unreviewed, D13/D18; not in `public-guides.txt`). Sources Bulgarian: РДПБЗН Велико Търново, ГДПБЗН, ДАМТН's lift instruction, and a newspaper report quoting the Българска асансьорна асоциация.
  - the stuck-lift steps rest on a 2018 press report, not an institution's page; ask ДАМТН or the association for a public text
  - water on upper floors in a power cut is written as a condition ("if your block uses a pump"); no ВиК source read
  - heating (топлофикация) failures and heat on upper floors are not covered yet
- [ ] Own guide `own-child-fever` (unreviewed, D13/D18; in `download-guides.txt`, D22: in the download, not on the website; quoted by Chat only for a child's fever, D21). Source: NHS „High temperature (fever) in children“ (Open Government Licence); no Bulgarian institution's page found.
  - a paediatrician must read it before release: the age limits for paracetamol and ibuprofen, and "GP or out-of-hours practice the same day" as the Bulgarian reading of NHS 111
  - no dose is given, on purpose
- [ ] Own guide `own-stress` (unreviewed, D13/D18; in `download-guides.txt`, D22: in the download, not on the website). Sources: NHS leaflet „Coping with stress following a major incident“ (Open Government Licence) and БЧК's news page for the support line 0800 11 466.
  - confirm with БЧК that the line is permanent and its hours; re-check the number on the day of release
  - the line on someone who may take their own life (112, do not leave them alone) is ours; a psychologist should read the guide

- [ ] Own guide `own-teeth` (unreviewed, D13/D18; in `download-guides.txt`, D22: in the download, not on the website). Sources: NHS pages on toothache, dental abscess and a knocked-out tooth (Open Government Licence).
  - no Bulgarian institution's text was found; ask Българският зъболекарски съюз whether they have or would review one
  - names paracetamol and ibuprofen with no dose; a dentist should read the guide

- [ ] Own guide `own-chronic-care` (unreviewed, D13/D18; in `download-guides.txt`, D22: in the download, not on the website). Source: the British Red Cross page on preparing a household for 72 hours (its site terms were not checked for reuse; facts only, own wording).
  - nothing illness-specific (diabetes, dialysis, oxygen, heart) is in it: no source was read for those; a doctor should say what to add
  - the 112 line for a person whose life depends on a powered device is ours

- [ ] `own-first-aid`, section „Как да прецените състоянието на пострадал или болен човек“ (added 2026-12-20, D18): from БЧК's training book (consciousness, breathing check, normal rates). The book dates from the 2008 programme; an instructor should confirm the rates and the advice not to look for a pulse.
- [ ] Childbirth before help arrives: NOT written. No Bulgarian institution's text and no European institutional page was found (searched МЗ, БЧК, NHS, British Red Cross, St John Ambulance); needs a source from a midwife or obstetric body.

- [ ] `own-drinking-water`, section „Вода от река, извор или кладенец“ (added 2026-12-20, D18): from WECF's Bulgarian compendium, module Б1. Rainwater, filters and how to disinfect a well are NOT covered: modules Б2 and Б8 of the same compendium were not read yet, and РЗИ should be asked for its well-disinfection instructions.

- [ ] `own-drinking-water` „Дъждовна вода…“ and `own-toilet-hygiene` „Външна тоалетна с яма…“ (added 2026-12-20, D18): from WECF's Bulgarian compendium. РЗИ should confirm the 10 m and 1,5 m figures against Bulgarian rules for pit toilets and wells. How to build the pit, sewage backing up in a house, filters and well disinfection are NOT covered: no source read.

- [ ] `own-food-no-fridge`, sections „Кои домашни консерви носят риск от ботулизъм“ and „Мед за бебе под 1 година“ (added 2026-12-20, D18): from the WHO fact sheet on botulism. A canning method (sterilising times and temperatures for jars) is NOT written: no institutional source was found; ask НЦЗПБ or БАБХ.

- [ ] `own-mountain`, section „Ако се загубите в планината“ (added 2026-12-20, D18): from a 2016 press report quoting ПСС's director; ask ПСС to confirm it and whether they have a text on finding the way with map and compass (none was found, so none is written).

- [ ] Own guide `own-potatoes` (unreviewed, D13/D18; in `download-guides.txt`, D22). Source: НССЗ's library text on growing potatoes (the site asks that the source be named; facts only, own wording).
  - the source is written for farms; fertiliser rates and plant-protection products are left out on purpose; an agronomist should read the guide
  - НССЗ's library (naas.government.bg/biblioteka) also has onions, tomatoes, cucumbers, pepper and beans: the next growing guides can come from it

- [ ] Own guides `own-onions` and `own-tomatoes` (unreviewed, D13/D18; in `download-guides.txt`, D22). Sources: НССЗ's library texts „Отглеждане на лук“ (2017) and „Средно-ранно полско производство на домати“ (2016); the site asks that the source be named; facts only, own wording.
  - both sources are written for farms; fertiliser rates, seed rates, herbicides and irrigation rates are left out on purpose; an agronomist should read the guides
  - the tomato source describes sowing straight from seed for processing tomatoes; the guide gives it as a short option

- [ ] Own guide `own-cucumbers` (unreviewed, D13/D18; in `download-guides.txt`, D22). Source: НССЗ's library text „Полско производство на краставици“ (2016); the site asks that the source be named; facts only, own wording.
  - fertiliser, seed and irrigation rates, varieties and yields are left out on purpose; an agronomist should read the guide
  - not written: pepper. НССЗ's only pepper text in that section („Безразсадово отглеждане на пипер“) is about field sowing with precision seeders and herbicides and has nothing for a garden

- [ ] Own guide `own-green-beans` (unreviewed, D13/D18; in `download-guides.txt`, D22). Source: НССЗ's library text „Технология на отглеждане на зелен фасул като втора култура“ (Montana office, 2011); the site asks that the source be named; facts only, own wording.
  - seed rate, machine sowing scheme and all products are left out; the text covers green beans sown in summer only, not dry beans

- [ ] Own guide `own-map-compass` (unreviewed, D13/D18; in `download-guides.txt`, D22). Source: the Shumen University textbook „Туризъм, алпинизъм, ориентиране“ (Малчев, Сотиров, Базелков; Фабер, 2011), chapter 14, on the university's site. The book is under copyright: facts only, own wording, nothing copied.
  - the source's direction signs from moss, tree rings, bark and anthills are left out as unreliable; magnetic declination is left out
  - one evident slip in the source (when to subtract 180° for the way back) is corrected and noted in the claims file
  - a mountain guide or orienteering instructor should read the guide

- [ ] Own guide `own-home-plumbing` (unreviewed, D13/D18; in `download-guides.txt`, D22). Source: Sofiyska Voda's guidance page on the indoor installation (the water operator of Sofia); facts only, own wording.
  - covers who keeps which pipes, long absence and winter, brown or white tap water, chlorine smell, filters; it is NOT a repair manual: no source was found for fixing a leak or a burst pipe

- [ ] Own guide `own-solar-power` (unreviewed, D13/D18; in `download-guides.txt`, D22). NO official source (D24): SolarReviews.bg's guide and a camper service's article (Сервиз „Номад“); claims have status `unofficial` and the page says so. Facts only, own wording.
  - an electrician should read the guide before anything else is added to it
  - the camper article calls lead-acid batteries „оловно-цинкови“; the guide uses „оловни“

## 5. Data

- [x] Bulgarian Wikipedia (register row `wikipedia-bg`, D23): text is CC BY-SA 4.0 and GFDL (Wikimedia Terms of Use, read 2026-12-21). The Kiwix ZIM file is used unchanged. The app's Уикипедия page and About page name the licence, the authors (Wikipedia's contributors), bg.wikipedia.org for each page's history, and Kiwix as the maker of the copy; the line above every article names the licence.
  - Свещ does not host or pass on the ZIM file: a person downloads it from Kiwix. If Свещ ever ships the file inside a package, check the pictures first: the maxi file's images keep their own licences, and the Terms of Use except fair-use content from free reuse. The nopic file has no pictures.
  - No Wikipedia logo or wordmark in the app's own pages (Wikimedia trademark policy); the name „Уикипедия“ is used to say what the file is.
- [ ] OpenStreetMap (ODbL): the attribution text on the map and credits page; share-alike for derived databases.
- [ ] Geofabrik extracts: follow their terms for the download.

## 6. Свещ's own texts and the translations

- [x] Свещ's own guide texts are licensed CC BY 4.0 (owner, 2026-12-18, D16): reuse and changes are allowed, commercial too, with the credit „Свещ, svesht.bg“, the licence named and changes marked. Stated by `OWN_LICENSE_HTML` in `make_library.py` on every guide page, on the site's sources page and in the register's `own-*` rows. The licence covers the guide texts only: code is MIT, fonts are OFL, the poster and photo are not under it, map data is ODbL.
- [x] Свещ's step-by-step drawings (`svesht/content/pictures/`) are licensed CC BY 4.0 too (owner, 2026-12-24, D33), with the same credit. They are original work drawn from plain shapes, with no institution's material and no protected emblem. Stated in the same places as the text licence.

- [ ] Decide and state the licence of Свещ's translations. Where the source is share-alike, the translation takes the same licence. Elsewhere, CC BY-SA 4.0 keeps them open and reusable.
- [ ] State on every translated page: machine-translated, not reviewed by a specialist, with the original linked.

## 7. Disclaimers

- [ ] Medical: the content is not clinically reviewed and does not replace trained care; in an emergency call 112.
- [ ] No warranty, in Bulgarian, in the app's terms and on the website.
