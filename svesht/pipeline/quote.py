#!/usr/bin/env python3
"""Quoted answers: the library's own words for a question, with no model (svesht/docs/QUOTE_MODE.md, D9).

A page is split into passages: a list item or short paragraph kept whole, a sentence of a longer paragraph, a table row
with the table's header row. Each passage is scored against the question's content words. The best ones are quoted word
for word, each with the key of its page, so Chat links them as it links a model's citations. Nothing is reworded; a
passage is never cut except a long paragraph, at a sentence end.

    from quote import choose, render
    picks = choose(question, [("S1", page_html), ("S2", other_html)])   # [(key, kind, text, steps)]
    answer = render(picks)          # Markdown for Chat; NOT_FOUND when nothing scores

Bulgarian word forms are joined by a crude suffix stripping (вода/водата/води) and by word_groups.csv for forms it cannot
join (ври/вари/кипене; пречистя/дезинфекция). Only the standard library is used.
"""
import csv
import html
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from html.parser import HTMLParser  # noqa: E402
from answercheck import quantities, normalise, WATER, SPELLING  # noqa: E402

NOT_FOUND = 'Няма го в библиотеката: не е намерена страница, която да отговаря на въпроса. При спешен случай се обадете на 112.'
INTRO = '**От библиотеката (дословни цитати):**'
EMERGENCY_FIRST = '**Обадете се на 112.** При опасност за живота първо се обадете на 112.'
EMERGENCY_NOT_FOUND = 'Няма го в библиотеката: тук няма наръчник за това спешно състояние. Не губете време в търсене.'
# Function and question words: they say nothing about what a passage is about.
STOP = set('а аз ако би бе в във го да дали до е за и или им как каква какво какъв какви кога коя кое кои кой колко къде към ли '
           'ме ми може мога моля му на не нещо ни ние но от по при с са се си сме сте със съм те ти то тук тя той трябва че ще я '
           'дам правя направя слагат слагам сложа нужно време много малко когато където тогава след преди само още вече '
           'имам нямам има няма моят мой моя някой някого някоя нещо през без себе свой своя искам ако издържа издържи трае '
           'получи получил получила получих стана случи случило използвам използва използваме можем можете можеш наоколо наблизо правим правят мисля мислим тече стане баба дядо мама татко боли приятел приятеля приятелят приятелка приятелката '
           'ръка ръката ръце ръцете пръст пръста пръстът пръсти пръстите '   # „Изгорих си ръката“ is about the burn, not the hand
           'a an and are can do does for how i in is it many much of on the to what when which with'.split())
# Words common to many guides whatever the question ("използвайте", "безопасно", "спешни случаи"): half a point each, so
# two of them alone do not make a passage relevant.
GENERIC_WORDS = 'използвайте безопасно спешни случаи приготвите нужда човек дома вкъщи начин метод село селото града квартала пикник река реката морето язовира'
SUFFIXES = sorted('ата ята ите ове ета ото ете ът ят та то те ия ии а я и е о у'.split(), key=len, reverse=True)
SHORT = 300          # a list item or paragraph up to this long is quoted whole
SHORT_PROC = 700     # characters: a procedure this short is quoted whole rather than one of its steps
CLOSE = 0.2
CLOSE_HOW = 0.4           # a further passage is quoted only when it scores within this of the best one
MIN_COVER = 0.65     # a passage must carry this share of what the question is about (rarity-weighted) to be quoted


def stem(word):
    """Strip one common Bulgarian ending, keeping at least 3 letters; compare on the first 6 (5 joined издържа/издърпване)."""
    w = word.lower()
    for s in SUFFIXES:
        if w.endswith(s) and len(w) - len(s) >= 3:
            w = w[:-len(s)]
            break
    return w[:6]


def _groups():
    """word_groups.csv: {stem: '#group'} for the forms, and {'#group': {'#other', ...}} for what a question about a group
    may also be answered by (a question about purifying water is answered by boiling it)."""
    forms, also = {}, {}
    path = Path(__file__).resolve().parent / 'word_groups.csv'
    if path.exists():
        with open(path, encoding='utf-8', newline='') as f:
            for row in csv.DictReader(f):
                group = '#' + row['group'].strip()
                for form in (row.get('forms') or '').split():
                    forms[stem(form)] = group
                also[group] = {'#' + g for g in (row.get('also') or '').split()}
    return forms, also


GROUPS, ALSO = _groups()
GENERIC = {stem(w) for w in GENERIC_WORDS.split()} | {'#child', '#home'}   # „Детето изпи белина“ is about the bleach, not the child


def _emergencies():
    """emergencies.csv: [(name, [trigger phrases], {topic stems})]. A question with a trigger is about a life-threatening
    emergency: the answer starts with 112, and only a page whose title or heading is about that emergency may be quoted."""
    out = []
    path = Path(__file__).resolve().parent / 'emergencies.csv'
    if path.exists():
        with open(path, encoding='utf-8', newline='') as f:
            for row in csv.DictReader(f):
                out.append((row['emergency'], [t.strip().lower() for t in row['triggers'].split('|') if t.strip()],
                            words(row['topics'])))
    return out


def emergency(question):
    """(name, topic stems) of the life-threatening emergency a question is about, or None."""
    q = question.lower()
    for name, triggers, topics in EMERGENCIES:
        if any(re.search(r'(?<![^\W\d_])' + re.escape(t), q) for t in triggers):
            return name, topics
    return None
MEDICINE = re.compile(r'(какво|какви|кое|кои)\s+лекарств\w*\s+(да|за)|каква\s+доза|колко\s+(таблетки|хапчета|мг)', re.I)
HOW = re.compile(r'\s*(как да|как се|как мога|какво да (правя|направя|има|сложа|взема|имам)|какво трябва да|какви запаси|how (do|to|can|should)|what (do|should))\b', re.I)


def words(text):
    """The stems a text is about: content words only, word forms joined, each word group as one."""
    out = set()
    for w in re.findall(r'[^\W\d_]{2,}', text.lower()):
        if w in STOP or len(w) < 3:
            continue
        st = stem(w)
        out.add(GROUPS.get(st, st))
    return out


EMERGENCIES = _emergencies()


class _Blocks(HTMLParser):
    """A library page as blocks (kind, text, steps, heading):
      para  a paragraph, or a sentence of a long one
      row   a table row under its header row
      step  a list item
      proc  a procedure: a list item with its own list under it ("Кипнете водата" and its steps), or a line ending in ":"
            and the list right after it ("Изхвърлете следните храни:" and the foods)
    heading is the nearest heading above the block. The page's title, the notice, the section links and the footer are
    never blocks."""
    HEAD = {'h1', 'h2', 'h3', 'h4', 'h5', 'h6'}
    SKIP = {'title', 'nav', 'blockquote', 'script', 'style'}

    def __init__(self):
        super().__init__()
        self.out, self.skip, self.meta, self.text, self.li, self.table, self.cell = [], 0, 0, [], [], None, None
        self.heading, self.head_text, self.top_items, self.intro, self.fresh = '', None, [], None, False

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        elif tag == 'div' and ('class', 'meta') in attrs or self.meta and tag == 'div':
            self.meta += 1
        elif tag in self.HEAD:
            self._para()
            self.head_text = []
        elif tag == 'li':
            self._para()
            self.li.append({'text': [], 'steps': []})
        elif tag in ('ul', 'ol'):
            if self.li:
                self.li[-1]['own'] = ' '.join(''.join(self.li[-1]['text']).split())
            else:
                self._para()
                last = self.out[-1] if self.out else None
                self.intro = last[1] if last and last[0] == 'para' and last[1].endswith(':') and last[3] == self.heading else None
                if self.intro is None and self.heading and self.fresh:   # a list right under its heading: the heading leads it
                    self.intro = self.heading
                self.top_items = []
        elif tag == 'table':
            self._para()
            self.table = []
        elif tag == 'tr' and self.table is not None:
            self.table.append([])
        elif tag in ('td', 'th') and self.table is not None:
            self.cell = []
        elif tag in ('p', 'br'):
            self._para()

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self.skip -= 1
        elif self.meta and tag == 'div':
            self.meta -= 1
        elif tag in self.HEAD and self.head_text is not None:
            self.heading = ' '.join(''.join(self.head_text).split())
            self.head_text = None
            self.fresh = True
        elif tag == 'li' and self.li:
            item = self.li.pop()
            own = item.get('own') or ' '.join(''.join(item['text']).split())
            if item['steps'] and not self.li:     # a procedure is a top-level item; a nested one is part of its parent
                self._emit('proc', own, item['steps'])
            if item['steps']:
                self._emit('step', own)
                for st in item['steps']:
                    self._emit('step', st)
            if self.li:
                self.li[-1]['steps'].append(own)
                if item['steps']:
                    self.li[-1]['steps'] += item['steps']
            else:
                self.top_items.append(own)
                if not item['steps']:
                    self._emit('step', own)
        elif tag in ('ul', 'ol') and not self.li:
            if self.intro and self.top_items:
                # the intro line is quoted as the procedure's first line, not again on its own
                self.out = [b for b in self.out if not (b[0] == 'para' and b[1] == self.intro)]
                self._emit('proc', self.intro, list(self.top_items))
            self.intro, self.top_items = None, []
        elif tag in ('td', 'th') and self.cell is not None and self.table:
            self.table[-1].append(' '.join(''.join(self.cell).split()))
            self.cell = None
        elif tag == 'table' and self.table is not None:
            rows = ['| ' + ' | '.join(r) + ' |' for r in self.table if r]
            for r in rows[1:]:
                self._emit('row', rows[0] + '\n' + r)
            self.table = None
        elif tag == 'p':
            self._para()

    def handle_data(self, data):
        if self.skip or self.meta:
            return
        if self.head_text is not None:
            self.head_text.append(data)
        elif self.cell is not None:
            self.cell.append(data)
        elif self.li:
            if 'own' not in self.li[-1]:
                self.li[-1]['text'].append(data)
        else:
            self.text.append(data)

    def _emit(self, kind, text, steps=()):
        self.out.append((kind, text, list(steps), self.heading))
        self.fresh = False

    def _para(self):
        t = ' '.join(''.join(self.text).split())
        self.text = []
        if len(t) <= SHORT:
            if len(t) > 15:
                self._emit('para', t)
        else:
            for x in re.split(r'(?<=[.!?])\s+', t):
                if len(x) > 15:
                    self._emit('para', x)


def passages(page_html):
    """[(kind, text, steps, heading)] of a library page in page order (see _Blocks)."""
    p = _Blocks()
    p.feed(page_html)
    p.close()
    p._para()
    return [b for b in p.out if len(b[1]) > 15]


def _water(text):
    """Amounts of water named in a text, as units: 'на литър' -> {'l'}."""
    found = {u for _, u in quantities(normalise(text)) if u in WATER}
    for w in re.findall(r'[^\W\d_]+', text.lower()):
        if SPELLING.get(w) in WATER:
            found.add(SPELLING[w])
    return found


def choose(question, pages, top=3):
    """[(key, kind, text, steps, heading)] for the question, best first, at most top. pages: [(key, page_html)].

    Each question word counts by how rare it is in these pages (a word in every passage, such as "вода" in a water guide,
    says little; a word in none, such as "инсулт", means the library does not answer). A passage is quoted only when it
    carries at least MIN_COVER of the question's weight and shares two words with it, or one word that is the whole
    question. Then "how do I" questions prefer whole procedures and steps, "how much/long" questions an amount, and a table
    row the amount of water asked about: those only order the passages that already qualify."""
    q = words(question)
    if not q or MEDICINE.search(question):
        return []   # which medicine or dose to take is for a doctor; Svesht quotes no answer to it
    urgent = emergency(question)
    extra = set().union(*(ALSO.get(w, set()) for w in q)) - q
    how = bool(HOW.match(question))
    lists_first = how or bool(urgent)   # in an emergency the reader needs what to do
    topic = urgent[1] if urgent else set()   # the emergency's own words: a heading about it is about the question
    asks_amount = bool(re.match(r'\s*(колко|каква доза|how (much|many|long))', question, re.I))
    q_water = _water(question)
    items = []
    for key, page in pages:
        title = re.search(r'(?is)<title>(.*?)</title>', page)
        title = html.unescape(title.group(1)) if title else ''
        for kind, text, steps, heading in passages(page):
            led = text == heading       # a heading-led list: the heading is context and the items are its content
            lead = words(' '.join(steps)) if led else words(text)
            rest = set() if led else words(' '.join(steps)) - lead   # a procedure's steps count half: its first line says what it is
            items.append((key, kind, text, steps, heading, lead | rest, words(title + ' ' + heading), rest))
    n = len(items) or 1
    df = {}
    for *_, w, _, _ in items:
        for x in w:
            df[x] = df.get(x, 0) + 1

    def weight(x):
        return math.log((n + 1) / (df.get(x, 0) + 0.5)) * (0.5 if x in GENERIC else 1)   # a word in every passage still counts a little
    total = sum(weight(x) for x in q) or 1
    scored = []
    for i, (key, kind, text, steps, heading, w, ctx, rest) in enumerate(items):
        if urgent and not urgent[1] & ctx:
            continue          # an emergency is answered only from a page about it („не диша“ is not „Тежка хипотермия“)
        if len(q) == 1 and (q & GENERIC or not q & ctx):
            continue          # a one-word query needs a page or heading about that word, not the word in passing
        shared = q & w
        context = (q & ctx) - shared          # what the page's title and the heading above say, at half weight
        core = q - GENERIC
        if not shared or not (len(shared | context) >= 2 or len(q) == 1
                              or len(core) == 1 and core <= shared and core <= ctx):   # „генератор безопасно“: one real word, on a page about it
            continue
        cover = (sum(weight(x) for x in shared - rest) + 0.5 * sum(weight(x) for x in context | (extra & w) | (shared & rest))) / total
        if kind == 'proc' and q <= w:
            cover = max(cover, MIN_COVER)   # a procedure with every word of the question in it is about the question
        cover = min(cover, 1.0)
        if cover < MIN_COVER:
            continue
        score = cover + 0.3 * len(q & ctx) / len(q)   # on a page and under a heading about what the question asks
        if lists_first:
            score += 0.3 if kind == 'proc' else 0.1 if kind == 'step' else -0.1
        if asks_amount and any(u for _, u in quantities(normalise(text))):   # an amount with a unit, not a year
            score += 0.2
        if kind == 'row' and q_water and q_water & _water(text.split('\n')[-1].split('|')[1]):
            score += 0.3     # the row for the amount of water asked about
        scored.append((score, -i, key, kind, text, steps, heading, bool((q | extra | topic) & words(heading))))   # „Преваряване“ is about „пречистя“; „Отравяне“ about „изпи белина“
    # A step from a short procedure is quoted with the whole procedure: "2–3 капки" keeps "с до 5% хлор", and "след наводнение
    # идва от чешмата" keeps its "Не пийте … с вода, която:".
    # Only when the heading above that list is about the question; a step from an off-topic list ("Храни, съхранявани в
    # хладилници" under „Пожари“) is not quoted at all.
    whole = {}
    for key, kind, text, steps, heading, *_ in items:
        if kind == 'proc' and len(text) + sum(len(x) for x in steps) <= SHORT_PROC:
            for st in steps:
                whole.setdefault((key, st), (text, steps))
    scored = [s if not (s[3] == 'step' and (s[2], s[4]) in whole) else
              (s[0], s[1], s[2], 'proc', *whole[(s[2], s[4])], s[6], s[7]) for s in scored
              if not (s[3] == 'step' and (s[2], s[4]) in whole and not s[7])]
    scored.sort(reverse=True)
    picked, used = [], set()
    if any(s[7] for s in scored):     # some passage stands under a heading about the question: only those are quoted
        scored = [s for s in scored if s[7]]
    elif how:                         # "how do I…" with no heading about it anywhere: the library has no such instructions
        scored = []
    best = scored[0][0] if scored else 0
    on_task = any(s[7] for s in scored if s[0] >= best - CLOSE)
    for score, _, key, kind, text, steps, heading, about in scored:
        if score < best - (CLOSE_HOW if how else CLOSE):
            break                 # a "how do I" question may have several methods (boil, bleach, tablets)
        if on_task and not about:
            continue              # under a heading about another task ("ври 2 минути" for cans, under a boiling question)
        if text in used or kind == 'proc' and steps and set(steps) <= used:
            continue
        used.add(text)
        used.update(steps)        # a procedure quoted whole: its steps are not quoted again
        picked.append((key, kind, text, steps, heading))
        if len(picked) == top:
            break
    # a step picked before the long procedure it belongs to is already in that procedure
    in_procs = {st for _, kind, _, steps, _ in picked if kind == 'proc' for st in steps}
    return [p for p in picked if not (p[1] == 'step' and p[2] in in_procs)]


def render(picked, question=''):
    """Chat Markdown: each passage as written, every line with its page's key, under the heading it stands under on its
    page (so "Човек … не диша" is read as part of „Тежка хипотермия“). A table row is a one-row table under its header; a
    procedure is its first line and its steps as a list."""
    urgent = emergency(question) if question else None
    if not picked:
        return EMERGENCY_FIRST + '\n\n' + EMERGENCY_NOT_FOUND if urgent else NOT_FOUND
    out = ([EMERGENCY_FIRST, ''] if urgent else []) + [INTRO, '']
    for key, kind, text, steps, *rest in picked:
        heading = rest[0] if rest else ''
        if heading and heading != text:
            out.append(f'**{heading.rstrip(".:")}:**')
        if kind == 'row':
            head, row = text.split('\n')
            sep = '|' + '|'.join(' --- ' for _ in range(head.count('|') - 1)) + '|'
            out += [f'Таблица от източника [{key}]:', head, sep, row, '']
        elif kind == 'proc':
            out += [f'{text} [{key}]'] + [f'- {st} [{key}]' for st in steps] + ['']
        else:
            out += [f'{text} [{key}]', '']
    out.append('Прочетете цялата страница от връзката по-долу. При спешен случай се обадете на 112.')
    return '\n'.join(out)


def main(argv):
    """python3 quote.py page.html "question" ...: print the quoted answer for each question."""
    if len(argv) < 3:
        print(main.__doc__)
        return 2
    page = Path(argv[1]).read_text(encoding='utf-8')
    for question in argv[2:]:
        print(f'> {question}\n{render(choose(question, [("S1", page)]), question)}\n')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
