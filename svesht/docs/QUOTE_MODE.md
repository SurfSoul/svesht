# Quoted answers (design sketch)

Status (2026-12-16): built. `svesht/pipeline/quote.py` (tests in `test_quote.py`) is wired into Chat through `assistant.py` (see `UPSTREAM.md`), and `make_library.py` writes one page per section. The prototype output below is from the first sketch. Decided in D9.

## What the reader sees

The question is answered by the library's own words, not by a model. Chat shows the one to three passages of the library that best match the question: a sentence, a list item, or a table row with its header. Each is quoted word for word and links to its page. Nothing is generated, so nothing is invented, and the answer is instant on any computer.

"Колко капки белина се слагат на литър вода?" against the EPA page:

> | Обем вода | Количество белина 6% за добавяне* | Количество белина 8,25% за добавяне* |
> | 1 кварт/литър | 2 капки | 2 капки |
>
> Използвайте таблицата по-долу, за да решите колко белина да добавите към водата, например 8 капки белина 6% или 6 капки белина 8,25% на всеки галон вода. Удвоете количеството белина, ако водата е мътна, оцветена или много студена.
>
> — Обеззаразяване на питейна вода при бедствия [ПРОЕКТ], US EPA (link to the page, at the table)

The page link is always there, so the full steps are one tap away: stir, wait 30 minutes, smell for chlorine, repeat the dose and wait 15 minutes. A follow-up passage rule (below) can add that line by itself.

## How a passage is chosen

1. **Find pages.** Search as now: upstream's FTS5 query over the library, with the Bulgarian stopwords (`server.py`, see `UPSTREAM.md`). No hit means „Няма го в библиотеката“, as now.
2. **Split each page into passages.** Each passage is one of:
   - a list item or a short paragraph (300 characters or fewer), kept whole, so "boil 1 minute; 3 minutes above 1 000 m" stays together
   - a sentence of a longer paragraph
   - a table row with its header row, so "2 капки" keeps its "6%" and its "литър"
3. **Score the passages** (as built, 2026-12-16):
   - Each question word counts by how rare it is in the library (inverse document frequency over all passages). A word in every passage ("вода" in water guides) says little. A word in none ("инсулт") means the library does not answer.
   - A passage qualifies only when it carries at least 65% of the question's weight (`MIN_COVER`) and shares two words with it, counting the heading above it at half weight. A one-word question needs one.
   - Then, for ordering only: passages on a page and under a heading about what the question asks come first. "How do I…" questions prefer procedures. "How much/long" questions prefer an amount. A table row is preferred for the amount of water asked about.
   - Only passages scoring within 0.2 of the best one are quoted (`CLOSE`), at most 3.
   - Each quote is shown under its heading, so a reader can see what it is about.
4. **Follow-up passages** (not in the prototype): when the best passage is a table row, also show the paragraph right after the table. When it is a step, also show the next step if it carries a time ("оставете да престои 30 минути").

## Word groups (`svesht/pipeline/word_groups.csv`)

Columns: `group`, `forms` (space-separated words, any form; each is matched as written and by its stem), `also` (groups a question about this group may
also be answered by, at half a point: a question about purifying water is answered by boiling it), `note`. Keep it small and
read every line by eye: a wrong form joins unrelated questions. Add a row only for a question that fails without it.

## "How do I…" questions

A question that starts "Как да…", "Как се…", "Какво да правя…" prefers a whole procedure, quoted with every step. A
procedure is a top-level list item with its own steps under it ("Кипнете водата" and its four steps), a line ending in
":" followed by its list ("Изхвърлете следните храни:" and the foods), or a list right under its heading. Then a single step. Intro and warning paragraphs
score lower. "Колко…" questions keep preferring the single step or table row with the amount.

## Bulgarian word forms without a stemmer

FTS5 `unicode61` matches whole words only. "води", "капка" and "кипене" find nothing (D7).

| Option | How | Trade-off |
| --- | --- | --- |
| Suffix stripping (prototype) | Strip one common ending (-ата, -ите, -ът, -а, -и…), keep 4 or more letters, compare the first 5 | No dictionary and very fast. Misses stem changes (ври, варете, вари; пречистя against дезинфекция), and sometimes joins unrelated words. |
| FTS5 prefix queries | Query `вод*`, `кап*` from the stripped stem | Uses the existing index, but changes upstream's query builder (`server.py`), and short prefixes match too much. |
| Word-form list | A small hand list of forms and synonyms for the core topics (вода/води/водата; ври/вари/кипене; пречистя/дезинфекцирам) | Most precise for the 20 topics that matter, but it has to be maintained. |
| Real stemmer | A Bulgarian Snowball-style stemmer at index time | The best recall, but it is new code in the engine's indexing and needs a re-index. Later. |

Proposal: suffix stripping plus a short word-form and synonym list for the eval topics. Add prefix queries only if recall on `questions.bg.jsonl` stays low.

## What `make_library.py` must change

- **One section per page:** each H2 section becomes its own library record (`<id>#<n>.html`), or one page with anchors that the engine indexes as pages. Search then returns the right section, the 3200-character cap no longer cuts tables, and the quote links to the exact place.
- **Tables kept whole,** and written so the text extraction keeps rows. Today BeautifulSoup puts one cell per line. Either have the quote step read rows from the HTML (as `answercheck.page_text_from_html` does), or write each row as its own line of text as well.
- **Nested lists kept nested:** today sub-steps are flattened into their parent list.

## Where it hooks into Lastbook

All of it is in `assistant.chat()`, next to the answer check (`UPSTREAM.md`):

- **No model** (none installed, or the person chooses "quotes only"): after the first search, build the answer from the quoted passages with their [S#] keys, and emit `done` without calling a model. `validate_citations` links them as usual. That is about 15 lines plus `svesht/pipeline/quote.py`.
- **Chat's start screen** (`web/chat.js`) today asks for a local AI when none is set. It needs to allow questions without one: a small change, gated on the Svesht library.

## How BgGPT 4B fits on top

Optional, behind a setting such as "Обясни с думи (по-бавно)". The model gets only the chosen passages. It may only rephrase them in plain words, keeping every number and key. Its text goes through the answer check (D8). If the check blocks it, or the model is missing or too slow, the reader sees the quotes. The quotes are always shown, either above the model's text or in place of it.

## Life-threatening emergencies (`svesht/pipeline/emergencies.csv`)

A question with a trigger ("не диша", "задави", "кървене", "инсулт", "инфаркт", "гърч", "отрови", "удави", "в безсъзнание"…)
is about an emergency:
- The answer starts with **„Обадете се на 112.“**
- Only a passage from a page whose title or heading names that emergency may follow it („Отравяне с въглероден оксид“ for a poisoning question).
- With no such page, the answer is 112 and the refusal, and no model is asked.

Columns: `emergency`, `triggers` (phrases separated by `|`, matched at the start of a word), `topics` (words a page's
title or heading must contain), `note`.

## Other guards

- A further quote is dropped when its heading is about another task than the question, while the best quote's heading is about it (the can-sanitising "…ври 2 минути" under a boiling question).
- A procedure's own line counts in full, its steps at half (the fires list is not an answer about storing food).
- A one-word query needs a page or heading about that word ("изгаряния" no longer finds burns from petrol vapours).

## Everyday wording (2026-12-18, D17)

People do not ask in the guides' words. „Мъжът ми припадна“, „Спряха ни тока“, „kak da spra karvene“ were all refused, because
every word of a question had to be found in a passage. What changed in `quote.py`:

- **Stemming.** One ending off (article, plural, a verb's person), an adjective's fleeting „е“ (мътен, мътна), then one derived
  ending when four letters stay (чистене, чистя). Still crude; what it cannot join goes in `word_groups.csv`.
- **Word groups** are looked up by the word as written first, then by its stem; where two rows share a stem, the first row has it.
- **Words no page has** („Дядо“, „навън“) count half as much as the rarest word (`UNKNOWN`), so a spoken sentence is not refused for
  its filler. A name (a capital inside the sentence: „до Пловдив“) still counts in full: the library cannot answer about it.
- **Phrases** (`svesht/pipeline/phrases.csv`: `phrase`, `means`): „земята се тресе“ is read as „по време на земетресение“, „няма
  ток“ as „спиране на тока“. For what single words do not carry.
- **Emergencies described, not named** (`emergencies.csv`): more triggers („лицето се изкриви“, „хвана се за гърдите“); `a+b` needs
  both parts in any order; the longest trigger that matches wins („ужили+задушава“ is the allergic reaction, not choking). When a
  trigger matches and no passage carries the question's words, the first procedure of the section about that emergency is
  quoted (`section` names the heading where two guides have one, as for fire at home and in the forest). Not for a pet.
- **Injuries that are not always 112** (`call` = `no`: a scald, a sprain, a tick, a cut, a nosebleed, heat exhaustion): no 112
  line, but the same rule that only their own section answers. Where a section is headed by the condition, the rest of a guide
  whose title names it too does not answer.
- **Before, during, after.** „след наводнението“ is not answered from „Подгответе се преди наводнение“.
- **A second guide** is quoted beside the first only when it scores as high and its heading is as much about the question.
- **"How much" questions** are answered only by passages with an amount, when the best one has one.
- **Bulgarian in Latin letters** is read as Cyrillic word by word (`reading()`): „q“ and „ya“ are я, „4“ is ч, „6“ is ш; where no page
  has the plain reading, ъ is tried for „a“/„u“ and ж for „j“. English words listed in `word_groups.csv` stay as they are.
- **Refused on purpose:** a dose („Колко … да пия/дам“), an adult's fever (no guide), first aid for a pet. A child's fever (`FEVER` and `CHILD` both match) is quoted from `own-child-fever` and from nothing else, and no other question reaches that guide (D21).

Measured with `svesht/eval/run_eval.py` on the nineteen guides: the 50 questions 36 → 42 (the other 8 have no page and are
refused), the 92 checks unchanged except where noted in the commit, `everyday.bg.txt` 173 of 217 (the old code: 52). Its last
50 lines were written after the tuning and never tuned on: 31 answered (old code: 15). `must_refuse.bg.txt`: 0 of 41 quoted.

The browser edition's search (`svesht/site/src/search.js`) takes the same endings, groups, phrases and triggers through its
index, and orders an emergency's sections by the one that fits; on `everyday.bg.txt` it finds something for 155 of 217 (was 68).
Its ranking is its own and simpler than Chat's.

Weak picks that remain, each shown under its own heading so the reader sees what it is: „Трябва ли да преварявам водата от чешмата
след авария?“ quotes hand washing; „Колко белина на кофа вода?“ quotes saving water; „Колко време издържа мляко без хладилник?“
quotes the infant-formula section; „На кой номер да звъня при авария с газта?“ quotes the yearly check before the emergency
numbers; „Змия ухапа кучето“ quotes the dog-bite steps for people. Add to `everyday.bg.txt` when a real question fails.

## Known weak spots (five-guide library, 2026-12-16)

Fixed on 2026-12-16 (tests in `test_quote.py`, class `Misleading`):
- „Човек не диша…“ now gives 112 and the refusal.
- The "2 минути" can-sanitising step is no longer quoted under a boiling question.
- „Как да съхранявам храна без хладилник?“ now quotes only the list of foods to throw away after 4 hours without power. That is relevant, but still not a storage guide.
- "изгаряния" is refused.

Still weak:
- A poisoning question quotes CO's description rather than "what to do". The 112 line comes first.
- "How do I…" answers lean on headings. A guide with generic headings ("Основни моменти") is matched less well.

## Out of scope for now

- Answers that combine passages from several documents into one instruction
- Semantic (embedding) search; the onnxruntime path is off on Mac source runs
- Questions about videos or maps
- Choosing between disagreeing sources; quotes from both are shown side by side

## Prototype output

From `python3 build/quote_proto.py` on the EPA page:

```
> Колко капки белина се слагат на литър вода?
  [1] | Обем вода | Количество белина 6% за добавяне* | Количество белина 8,25% за добавяне* |
      | 1 кварт/литър | 2 капки | 2 капки |
  [2] Използвайте таблицата по-долу, за да решите колко белина да добавите към водата, например 8 капки белина 6% или 6 капки белина 8,25% на всеки галон вода. Удвоете количеството белина, ако водата е мътна, оцветена или много студена.
  [3] | Обем вода | Количество белина 6% за добавяне* | Количество белина 8,25% за добавяне* |
      | 1 галон | 8 капки | 6 капки |

> Колко време трябва да ври водата?
  [1] Оставете водата да ври бурно поне една минута. На надморска височина над 5 000 фута (1 000 метра) варете водата три минути.

> Каква доза парацетамол да дам на дете?
  Няма го в библиотеката.

> Как да пречистя вода за пиене?
  [1] ИЗПОЛЗВАЙТЕ САМО ПРАВИЛНО ДЕЗИНФЕКЦИРАНА ВОДА ЗА ПИЕНЕ, ГОТВЕНЕ, ПРИГОТВЯНЕ НА КАКВИТО И ДА Е НАПИТКИ, МИЕНЕ НА СЪДОВЕ И МИЕНЕ НА ЗЪБИТЕ.

> Колко капка белина за води?
  [1] Използвайте таблицата по-долу, …8 капки белина 6% или 6 капки белина 8,25% на всеки галон вода. Удвоете количеството белина, …
  [2] | 1 кварт/литър | 2 капки | 2 капки |   (with header)
  [3] | 1 галон | 8 капки | 6 капки |         (with header)
```

What the prototype shows:
- **Good:** 4 of 5 questions get correct, sourced passages. The paracetamol question is refused.
- **Weak:** "Как да пречистя вода" finds only the warning line, because the page says "дезинфекция" and "кипнете", never "пречистване". That is the case for the synonym list.
- **Weak:** with word forms ("капка", "води"), the per-litre row comes second instead of first.
