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
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from html.parser import HTMLParser  # noqa: E402
from answercheck import quantities, normalise, WATER, SPELLING  # noqa: E402

NOT_FOUND = 'Няма го в библиотеката: не е намерена страница, която да отговаря на въпроса. При спешен случай се обадете на 112.'
INTRO = '**От библиотеката (дословни цитати):**'
# Function and question words: they say nothing about what a passage is about.
STOP = set('а аз ако би бе в във го да дали до е за и или им как каква какво какъв какви кога коя кое кои кой колко къде към ли '
           'ме ми може мога моля му на не нещо ни ние но от по при с са се си сме сте със съм те ти то тук тя той трябва че ще я '
           'дам правя направя слагат слагам сложа нужно време много малко когато където тогава след преди само още вече '
           'имам нямам има няма моят мой моя '
           'a an and are can do does for how i in is it many much of on the to what when which with'.split())
# Words common to many guides whatever the question ("използвайте", "безопасно", "спешни случаи"): half a point each, so
# two of them alone do not make a passage relevant.
GENERIC_WORDS = 'използвайте безопасно спешни случаи приготвите нужда човек дома вкъщи начин метод'
SUFFIXES = sorted('ата ята ите ове ета ото ете ът ят та то те ия ии а я и е о у'.split(), key=len, reverse=True)
SHORT = 300          # a list item or paragraph up to this long is quoted whole
MIN_SCORE = 2        # below this a passage is not quoted: one shared word is chance


def stem(word):
    """Strip one common Bulgarian ending, keeping at least 3 letters; compare on the first 5."""
    w = word.lower()
    for s in SUFFIXES:
        if w.endswith(s) and len(w) - len(s) >= 3:
            w = w[:-len(s)]
            break
    return w[:5]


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
GENERIC = {stem(w) for w in GENERIC_WORDS.split()}
HOW = re.compile(r'\s*(как да|как се|как мога|какво да (правя|направя)|какво трябва да|how (do|to|can|should)|what (do|should))\b', re.I)


def words(text):
    """The stems a text is about: content words only, word forms joined, each word group as one."""
    out = set()
    for w in re.findall(r'[^\W\d_]{2,}', text.lower()):
        if w in STOP or len(w) < 3:
            continue
        st = stem(w)
        out.add(GROUPS.get(st, st))
    return out


class _Blocks(HTMLParser):
    """A library page as blocks: ('para', text), ('row', header + row), ('step', text) for a list item, and ('proc', text,
    [steps]) for a list item with its own list under it (a procedure: "Кипнете водата" and its four steps)."""
    SKIP = {'title', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'nav', 'blockquote', 'script', 'style'}

    def __init__(self):
        super().__init__()
        self.out, self.skip, self.meta, self.text, self.li, self.table, self.cell = [], 0, 0, [], [], None, None

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        elif tag == 'div' and ('class', 'meta') in attrs:
            self.meta += 1
        elif self.meta and tag == 'div':
            self.meta += 1
        elif tag == 'li':
            self._para()
            self.li.append({'text': [], 'steps': []})
        elif tag in ('ul', 'ol') and self.li:
            self.li[-1]['own'] = ' '.join(''.join(self.li[-1]['text']).split())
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
        elif tag == 'li' and self.li:
            item = self.li.pop()
            own = item.get('own') or ' '.join(''.join(item['text']).split())
            if item['steps']:
                self.out.append(('proc', own, item['steps']))
                self.out.append(('step', own))
                self.out += [('step', st) for st in item['steps']]
            if self.li:
                self.li[-1]['steps'].append(own)
                if item['steps']:
                    self.li[-1]['steps'] += item['steps']
            elif not item['steps']:
                self.out.append(('step', own))
        elif tag in ('td', 'th') and self.cell is not None and self.table:
            self.table[-1].append(' '.join(''.join(self.cell).split()))
            self.cell = None
        elif tag == 'table' and self.table is not None:
            rows = ['| ' + ' | '.join(r) + ' |' for r in self.table if r]
            self.out += [('row', rows[0] + '\n' + r) for r in rows[1:]]
            self.table = None
        elif tag == 'p':
            self._para()

    def handle_data(self, data):
        if self.skip or self.meta:
            return
        if self.cell is not None:
            self.cell.append(data)
        elif self.li:
            if 'own' not in self.li[-1]:
                self.li[-1]['text'].append(data)
        else:
            self.text.append(data)

    def _para(self):
        t = ' '.join(''.join(self.text).split())
        self.text = []
        if len(t) <= SHORT:
            if len(t) > 15:
                self.out.append(('para', t))
        else:
            self.out += [('para', x) for x in re.split(r'(?<=[.!?])\s+', t) if len(x) > 15]


def passages(page_html):
    """[(kind, text, steps)] of a library page in page order; kind is para, row, step or proc (steps only for proc)."""
    p = _Blocks()
    p.feed(page_html)
    p.close()
    p._para()
    return [(b[0], b[1], b[2] if len(b) > 2 else []) for b in p.out if len(b[1]) > 15]


def _water(text):
    """Amounts of water named in a text, as units: 'на литър' -> {'l'}."""
    found = {u for _, u in quantities(normalise(text)) if u in WATER}
    for w in re.findall(r'[^\W\d_]+', text.lower()):
        if SPELLING.get(w) in WATER:
            found.add(SPELLING[w])
    return found


def choose(question, pages, top=3):
    """[(key, kind, text, steps)] for the question, best first, at most top. pages: [(key, page_html)].
    A "how do I" question prefers whole procedures and steps; "how much/long" prefers rows and steps with an amount."""
    q = words(question)
    if not q:
        return []
    extra = set().union(*(ALSO.get(w, set()) for w in q)) - q      # half a point each
    how = bool(HOW.match(question))
    asks_amount = bool(re.match(r'\s*(колко|каква доза|how (much|many|long))', question, re.I))
    q_water = _water(question)
    scored, n = [], 0
    for key, page in pages:
        for kind, text, steps in passages(page):
            if kind == 'proc' and not how:
                continue
            body = text + ' ' + ' '.join(steps)
            w = words(body)
            shared = (q & w) | (extra & w)
            if not q & w:
                continue
            score = sum(0.5 if x in GENERIC or x in extra else 1 for x in shared)
            if how:
                score += 1.5 if kind == 'proc' else 0.5 if kind == 'step' else -0.5
            if asks_amount and any(u for _, u in quantities(normalise(body))):   # an amount with a unit, not a year
                score += 0.5
            if kind == 'row' and q_water and q_water & _water(text.split('\n')[-1].split('|')[1]):
                score += 1.5     # the row for the amount of water asked about
            scored.append((score, -n, key, kind, text, steps))
            n += 1
    scored.sort(reverse=True)
    picked, used = [], set()
    for score, _, key, kind, text, steps in scored:
        if score < MIN_SCORE or text in used:
            continue
        used.add(text)
        used.update(steps)        # a procedure quoted whole: its steps are not quoted again
        picked.append((key, kind, text, steps))
        if len(picked) == top:
            break
    return picked


def render(picked):
    """Chat Markdown: each passage as written, every line with its page's key. A table row is a one-row table under its
    header; a procedure is its first line and its steps as a list."""
    if not picked:
        return NOT_FOUND
    out = [INTRO, '']
    for key, kind, text, steps in picked:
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
        print(f'> {question}\n{render(choose(question, [("S1", page)]))}\n')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
