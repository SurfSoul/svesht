#!/usr/bin/env python3
"""Quoted answers: the library's own words for a question, with no model (svesht/docs/QUOTE_MODE.md, D9).

A page is split into passages: a list item or short paragraph kept whole, a sentence of a longer paragraph, a table row
with the table's header row. Each passage is scored against the question's content words. The best ones are quoted word
for word, each with the key of its page, so Chat links them as it links a model's citations. Nothing is reworded; a
passage is never cut except a long paragraph, at a sentence end.

    from quote import choose, render
    picks = choose(question, [("S1", page_html), ("S2", other_html)])
    answer = render(picks)          # Markdown for Chat; NOT_FOUND when nothing scores

Bulgarian word forms are joined by a crude suffix stripping (вода/водата/води) and by word_groups.csv for forms it cannot
join (ври/вари/кипене; пречистя/дезинфекция). Only the standard library is used.
"""
import csv
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from answercheck import page_text_from_html, quantities, normalise, WATER, SPELLING  # noqa: E402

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
    out = {}
    path = Path(__file__).resolve().parent / 'word_groups.csv'
    if path.exists():
        with open(path, encoding='utf-8', newline='') as f:
            for row in csv.DictReader(f):
                for form in (row.get('forms') or '').split():
                    out[stem(form)] = '#' + row['group']
    return out


GROUPS = _groups()
GENERIC = {stem(w) for w in GENERIC_WORDS.split()}


def words(text):
    """The stems a text is about: content words only, word forms joined, each word group as one."""
    out = set()
    for w in re.findall(r'[^\W\d_]{2,}', text.lower()):
        if w in STOP or len(w) < 3:
            continue
        st = stem(w)
        out.add(GROUPS.get(st, st))
    return out


def passages(page_html):
    """[(text, is_row)] of a library page, in page order. A row comes with its table's header row."""
    out, header = [], None
    # Not passages: the page's title and headings, the translation notice, the section links and the source footer.
    body = re.sub(r'(?is)<(title|h[1-6]|nav|blockquote)\b.*?</\1>|<div class="meta">.*?</div>', ' ', page_html)
    for line in page_text_from_html(body).splitlines():
        if line.startswith('|'):
            if header is None:
                header = line
            else:
                out.append((header + '\n' + line, True))
            continue
        header = None
        if len(line) <= SHORT:
            if len(line) > 15:
                out.append((line, False))
        else:
            out += [(s, False) for s in re.split(r'(?<=[.!?])\s+', line) if len(s) > 15]
    return out


def _water(text):
    """Amounts of water named in a text, as units: 'на литър' -> {'l'}."""
    found = {u for _, u in quantities(normalise(text)) if u in WATER}
    for w in re.findall(r'[^\W\d_]+', text.lower()):
        if SPELLING.get(w) in WATER:
            found.add(SPELLING[w])
    return found


def choose(question, pages, top=3):
    """[(key, passage, is_row)] for the question, best first, at most top. pages: [(key, page_html)]."""
    q = words(question)
    if not q:
        return []
    asks_amount = bool(re.match(r'\s*(колко|каква доза|how (much|many|long))', question, re.I))
    q_water = _water(question)
    scored, n = [], 0
    for key, page in pages:
        for text, is_row in passages(page):
            shared = q & words(text)
            if not shared:
                continue
            score = sum(0.5 if w in GENERIC else 1 for w in shared)
            if asks_amount and any(u for _, u in quantities(normalise(text))):   # an amount with a unit, not a year
                score += 0.5
            if is_row and q_water and q_water & _water(text.split('\n')[-1].split('|')[1] if '|' in text else ''):
                score += 1.5     # the row for the amount of water asked about
            scored.append((score, -n, key, text, is_row))
            n += 1
    scored.sort(reverse=True)
    picked, seen = [], set()
    for score, _, key, text, is_row in scored:
        if score < MIN_SCORE or text in seen:
            continue
        seen.add(text)
        picked.append((key, text, is_row))
        if len(picked) == top:
            break
    return picked


def render(picked):
    """Chat Markdown: each passage as written, with its page's key. A table row is a one-row table under its header."""
    if not picked:
        return NOT_FOUND
    out = [INTRO, '']
    for key, text, is_row in picked:
        if is_row:
            head, row = text.split('\n')
            sep = '|' + '|'.join(' --- ' for _ in range(head.count('|') - 1)) + '|'
            out += [f'Таблица от източника [{key}]:', head, sep, row, '']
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
