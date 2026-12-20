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
import functools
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
           'трябват трябваше прави правиш става стават ставам ставаш работи работят влиза влизат значи означава означават представлява представляват '
           'иска искат искаме ползва ползвам ползваме ползват идва идват дойде иде хвана хванах хванахме намирам намираме имаме имате нямаме нямате беше бяха бил била било били '
           'мен теб нас вас него нея тях този тази това тези онзи онази някакъв някаква нашия нашата нашето нашите моето моите '
           'мъж мъжът мъжа жена жената син синът сина дъщеря дъщерята майка майката баща бащата брат сестра съсед съседа съседът съседка '
           'колега колегата хора хората цял цяла цяло цели две два три дни ден дена седмица седмици навън вътре сега веднага '
           'днес вчера утре снощи тъкмо просто май като защо защото обаче също така такъв такава един една едно '
           'слага слагаме сложим сложите купя купим купите купувам купуваме ходя ходим ходи ходиш градус градуса градуси '
           'рамо рамото лакът лакътя китка китката '
           'под над пред зад между около срещу върху чрез заради според поради освен вместо покрай сред край все пак там ето нали '
           'дори даже почти доста твърде съвсем нищо всичко всички всеки всяка някъде никъде никой който която което които докато '
           'макар нито пък ама ами сутрин сутринта вечер вечерта следобед започна започва започнаха '
           'a an and are can do does for how i in is it many much of on the to what when which with my me we our'.split())
# Words common to many guides whatever the question ("използвайте", "безопасно", "спешни случаи"): half a point each, so
# two of them alone do not make a passage relevant.
GENERIC_WORDS = 'нощ нощта задържа задържам използвайте безопасно спешни случаи приготвите нужда човек дома вкъщи начин метод село селото града квартала пикник река реката морето язовира'
# Endings, longest first. ENDINGS are a noun's or adjective's article, plural and final vowel and a verb's person; after one
# of them a further DERIVED ending may go (чистене -> чистен -> чист, as чистя -> чист), when 4 letters stay: with 3,
# "тиган" would lose its "ан" and "тигана" would not.
ENDINGS = sorted('ията ият ата ята ите ове еве ета ото ете ето ища айте яйте ейте ахме ихме яхме аха иха яха '
                 'ът ят та то те ия ии ах их ях а я и е о у'.split(), key=len, reverse=True)
DERIVED = sorted('ване ение ван ане ен ан вам ам ям им ем иш еш аш ат ил ал ва'.split(), key=len, reverse=True)
VOWELS = set('аъоуеияю')
SHORT = 300          # a list item or paragraph up to this long is quoted whole
SHORT_PROC = 700     # characters: a procedure this short is quoted whole rather than one of its steps
CLOSE = 0.2
CLOSE_OTHER = 0.05
CLOSE_HOW = 0.4           # a further passage is quoted only when it scores within this of the best one
MIN_COVER = 0.65     # a passage must carry this share of what the question is about (rarity-weighted) to be quoted
UNKNOWN = 0.5        # a question word no page has counts this much of the rarest word („Дядо“, „навън“ in a spoken question);
                     # a name (a capital inside the sentence: „до Пловдив“) counts in full, the library cannot answer about it
# Bulgarian typed in Latin letters („kak da prechistya voda“, „kakvo da pravq“): longest first. "a" is а; a word that
# no page has is tried with ъ for each а and у („karvene“, „kurvene“ -> кървене).
LATIN = sorted({'sht': 'щ', 'zh': 'ж', 'ch': 'ч', 'sh': 'ш', 'ts': 'ц', 'ya': 'я', 'yu': 'ю', 'ja': 'я', 'ju': 'ю', 'yo': 'йо',
                'a': 'а', 'b': 'б', 'v': 'в', 'w': 'в', 'g': 'г', 'd': 'д', 'e': 'е', 'z': 'з', 'i': 'и', 'j': 'й', 'y': 'й',
                'k': 'к', 'l': 'л', 'm': 'м', 'n': 'н', 'o': 'о', 'p': 'п', 'r': 'р', 's': 'с', 't': 'т', 'u': 'у', 'f': 'ф',
                'h': 'х', 'x': 'х', 'c': 'ц', 'q': 'я', '4': 'ч', '6': 'ш'}.items(), key=lambda kv: -len(kv[0]))


def stem(word):
    """A word's stem, to join its forms: one ending off (водата, води -> вод), an adjective's fleeting "е" (мътен, мътна ->
    мът), then one derived ending (чистене -> чист). At least 3 letters stay; compare on the first 6 (5 joined
    издържа/издърпване). Crude on purpose: what it cannot join goes in word_groups.csv."""
    w = word.lower()
    cut = False
    for s in ENDINGS:
        if w.endswith(s) and len(w) - len(s) >= 3:
            w, cut = w[:-len(s)], True
            break
    if w.endswith('ен') and len(w) >= 5:
        w = w[:-2]
    elif cut and len(w) >= 4 and w[-1] == 'н' and w[-2] not in VOWELS:
        w = w[:-1]
    else:
        for s in DERIVED:
            if w.endswith(s) and len(w) - len(s) >= 4:
                w = w[:-len(s)]
                break
    return w[:6]


def _groups():
    """word_groups.csv: {form: '#group'} for the forms as listed, {stem: '#group'} for their stems, and {'#group': {'#other',
    ...}} for what a question about a group may also be answered by (a question about purifying water is answered by
    boiling it). A word is looked up as written first, then by its stem; where two groups' forms share a stem („нос“,
    „нося“), the row listed first has the stem and the other only its listed forms."""
    exact, forms, also = {}, {}, {}
    path = Path(__file__).resolve().parent / 'word_groups.csv'
    if path.exists():
        with open(path, encoding='utf-8', newline='') as f:
            for row in csv.DictReader(f):
                group = '#' + row['group'].strip()
                for form in (row.get('forms') or '').split():
                    exact.setdefault(form.lower(), group)
                    forms.setdefault(stem(form), group)
                also[group] = {'#' + g for g in (row.get('also') or '').split()}
    return exact, forms, also


def group(word):
    """The word's group ('#boil') or, when it is in none, its stem."""
    w = word.lower()
    st = stem(w)
    return EXACT.get(w) or GROUPS.get(st, st)


EXACT, GROUPS, ALSO = _groups()


def _phrases():
    """phrases.csv: [(pattern, means, phrase)], longest first. An everyday phrase the single words do not carry („земята се тресе“, „няма ток“) is
    read as the guides' word for it („земетресение“, „спиране на тока“)."""
    out = []
    path = Path(__file__).resolve().parent / 'phrases.csv'
    if path.exists():
        with open(path, encoding='utf-8', newline='') as f:
            for row in csv.DictReader(f):
                out.append((re.compile(r'(?<![^\W\d_])' + r'\s+'.join(map(re.escape, row['phrase'].split())) + r'(?![^\W\d_])', re.I),
                            row['means'], ' '.join(row['phrase'].lower().split())))
    return sorted(out, key=lambda pm: -len(pm[0].pattern))


PHRASES = _phrases()
GENERIC = {stem(w) for w in GENERIC_WORDS.split()} | {'#child', '#home'}   # „Детето изпи белина“ is about the bleach, not the child


def _emergencies():
    """emergencies.csv: [(name, [trigger phrases], {topic stems}, call)]. A question with a trigger is about a life-threatening
    emergency: the answer starts with 112, and only a page whose title or heading is about that emergency may be quoted.
    A row with "no" under call is an injury or illness that is not always for 112 (a scald, a tick): no 112 line, the same
    rule for what may be quoted."""
    out = []
    path = Path(__file__).resolve().parent / 'emergencies.csv'
    if path.exists():
        with open(path, encoding='utf-8', newline='') as f:
            for row in csv.DictReader(f):
                out.append((row['emergency'], [t.strip().lower() for t in row['triggers'].split('|') if t.strip()],
                            words(row['topics']), (row.get('call') or '').strip().lower() != 'no',
                            ' '.join((row.get('section') or '').lower().split())))
    return out


def emergency(question):
    """(name, topic stems) of the life-threatening emergency a question is about, or None."""
    found = condition(question)
    return found[:2] if found and found[2] else None


def condition(question):
    """(name, topic stems, call 112) of the emergency, injury or illness a question is about, or None. Emergencies first."""
    q = question.lower()
    latin = not re.search(r'[а-я]', q) and re.search(r'[a-z]', q)
    # typed in Latin letters, ъ is written а or у: compare with all three as one („garch“, „gurch“ for гърч)
    r = re.sub('[ъу]', 'а', ' '.join(_cyrillic(w) for w in re.findall(r'\w+', q))) if latin else None
    def hit(t, text, fold=False):
        """Length of trigger t when the text has it; "ужили+задушава" needs both parts, in any order."""
        parts = [re.sub('[ъу]', 'а', p) if fold else p for p in t.split('+')]
        return len(t) if all(re.search(r'(?<![^\W\d_])' + re.escape(p), text) for p in parts) else 0
    best = (0, None)
    for name, triggers, topics, call, sect in sorted(EMERGENCIES, key=lambda e: not e[3]):
        n = max([hit(t, q) for t in triggers] + [hit(t, r, True) for t in triggers if r and re.search('[а-я]', t)], default=0)
        if n > best[0]:      # the longest trigger is the most exact: „ужили+задушава“ (an allergic reaction) over „задушава“
            best = (n, (name, topics, call, sect))
    return best[1]


MEDICINE = re.compile(r'(какво|какви|кое|кои)\s+лекарств\w*\s+(да|за)|каква\s+доза|колко\s+(таблетки|хапчета|мг)'
                      r'|колко\s+(?!вода|течност)\w+(\s+\w+)?\s+да\s+(пия|изпия|взема|вземам|дам|давам)\b', re.I)   # „Колко капки йод да пия за…“
FEVER = re.compile(r'(имам|има|вдигна|вдига|вдигнал|вдигнала|висока|високата|с)\s+температура|температура\s+(от\s+)?\d|треска', re.I)   # no guide on fever
CHILD = re.compile(r'\b(дете\w*|деца\w*|бебе\w*|кърмаче\w*|син\w{0,2}|дъщеря\w*|внуч\w+|малки\w+)\b', re.I)
CHILD_FEVER = ('own-child-fever/',)   # quoted only for a child's fever (D21): an adult's fever stays refused, and its 112 list must not answer „Детето има обрив“
BEFORE = re.compile(r'\b(преди|предварително|подгот\w+)\b', re.I)
DURING = re.compile(r'\b(по време|докато)\b', re.I)
AFTER = re.compile(r'\bслед\b', re.I)
PET = re.compile(r'\b(котк\w+|коте\w*|кучето|папагал\w*|хамстер\w*|зайче\w*|животното|любимец\w*)\b', re.I)
AMONG = re.compile(r'^\s*(какво|как|кога|къде|колко|ако)\b', re.I)   # a heading that is itself the lead line of its list
PREVENT = re.compile(r'\b(как да не|предотврат\w+|подгответе се преди)\b', re.I)   # in an emergency, not how to prevent it
HOW = re.compile(r'\s*(как да|как се|как мога|какво да (правя|направя|има|сложа|взема|имам)|какво трябва да|какви запаси|how (do|to|can|should)|what (do|should))\b', re.I)


def words(text):
    """The stems a text is about: content words only, word forms joined, each word group as one."""
    out = set()
    for w in re.findall(r'[^\W\d_]{2,}', text.lower()):
        if w in STOP or len(w) < 3:
            continue
        st = stem(w)
        out.add(group(w))
    return out


def _cyrillic(word):
    """A word typed in Latin letters, in Cyrillic: „prechistya“ -> „пречистя“, „pravq“ -> „правя“, „4ovek“ -> „човек“."""
    w, out = word.lower(), []
    while w:
        for lat, cyr in LATIN:
            if w.startswith(lat):
                out.append(cyr)
                w = w[len(lat):]
                break
        else:
            out.append(w[0])
            w = w[1:]
    return ''.join(out)


def _yer(word):
    """The word, then the word with ъ for an а or у and ж for a й („j“ is typed for both й and ж), one or two at a time:
    „карвене“ -> „кървене“, „пойар“ -> „пожар“, „курлей“ -> „кърлеж“."""
    yield word
    swap = {'а': 'ъ', 'у': 'ъ', 'й': 'ж', 'я': 'жа', 'ю': 'жу'}      # „ja“ was read as я: „пояр“ -> „пожар“
    spots = [i for i, c in enumerate(word) if c in swap and (c not in 'ау' or 0 < i < len(word) - 1)]
    for n, i in enumerate(spots):
        yield word[:i] + swap[word[i]] + word[i + 1:]
        for j in spots[n + 1:]:        # right to left, so the first change does not move the second
            yield word[:i] + swap[word[i]] + word[i + 1:j] + swap[word[j]] + word[j + 1:]


def _known(word, known=None):
    st = stem(word)
    return word in STOP or word in EXACT or st in GROUPS or (known is not None and st in known)


def reading(question, known=None):
    """The question as Cyrillic text when it was typed in Latin letters; otherwise as it is. A Latin word stays when it is
    an English word the library knows (word_groups.csv lists a few: water, boil) or a function word; any other becomes
    Cyrillic, with ъ tried where no page (known: the stems of the pages) has the plain reading."""
    if re.search(r'[а-яА-Я]', question) or not re.search(r'[a-zA-Z]', question):
        return question

    def one(m):
        w = m.group(0)
        if w.isdigit() or _known(w.lower(), known):
            return w
        c = _cyrillic(w)
        return next((v for v in _yer(c) if _known(v, known)), c)
    return re.sub(r'[a-zA-Z0-9]+', one, question)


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


@functools.lru_cache(maxsize=4096)
def _parsed(page_html):
    """A page's passages with their word sets, kept between questions: the pages do not change while the app runs."""
    title = re.search(r'(?is)<title>(.*?)</title>', page_html)
    title = html.unescape(title.group(1)) if title else ''
    h1 = re.search(r'(?is)<h1[^>]*>(.*?)</h1>', page_html)     # make_library.py: every section page carries its guide's name
    out = []
    for kind, text, steps, heading in passages(page_html):
        led = text == heading       # a heading-led list: the heading is context and the items are its content
        lead = words(' '.join(steps)) | (words(heading) if AMONG.search(heading) else set()) if led else words(text)
        rest = set() if led else words(' '.join(steps)) - lead   # a procedure's steps count half: its first line says what it is
        out.append((kind, text, tuple(steps), heading, frozenset(lead | rest), frozenset(words(title + ' ' + heading)), frozenset(rest)))
    return (re.sub(r'<[^>]+>', '', h1.group(1)) if h1 else title), tuple(out), frozenset(words(re.sub(r'<[^>]+>', ' ', page_html)))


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
    typed = question
    if not re.search(r'[а-яА-Я]', question):      # typed in Latin letters: read against the words the pages have
        question = reading(question, set().union(*(_parsed(page)[2] for _, page in pages)) if pages else set())
    for pattern, means, _ in PHRASES:
        question = pattern.sub(means, question)
    q = words(question)
    child_fever = bool(FEVER.search(question) and CHILD.search(question))
    if not q or MEDICINE.search(question) or (FEVER.search(question) and not child_fever):
        return []   # which medicine or dose to take is for a doctor; Svesht quotes no answer to it
    urgent = condition(typed)      # an emergency, or an injury or illness with a section of its own
    calls = bool(urgent and urgent[2])
    names = {group(w) for w in re.findall(r'(?<=[^\W\d_][ ,;:])[А-Я][а-я]{2,}', question)}
    during = bool(DURING.search(question))
    before, after = bool(BEFORE.search(question)) and not during, bool(AFTER.search(question)) and not during
    extra = set().union(*(ALSO.get(w, set()) for w in q)) - q
    how = bool(HOW.match(question))
    lists_first = how or bool(urgent)   # in an emergency the reader needs what to do
    topic = urgent[1] if urgent else set()   # the emergency's own words: a heading about it is about the question
    asks_amount = bool(re.match(r'\s*(колко|каква доза|how (much|many|long))', question, re.I))
    q_water = _water(question)
    items, guide = [], {}
    for key, page in pages:
        if any(g in key for g in CHILD_FEVER) != child_fever:
            continue   # a child's fever is answered from its own guide and nothing else; no other question reaches that guide
        guide[key], blocks, _ = _parsed(page)
        for kind, text, steps, heading, w, ctx, rest in blocks:
            items.append((key, kind, text, list(steps), heading, w, ctx, rest))
    n = len(items) or 1
    df = {}
    for *_, w, _, _ in items:
        for x in w:
            df[x] = df.get(x, 0) + 1

    def weight(x):
        part = 0.5 if x in GENERIC else UNKNOWN if x not in df and x not in names else 1
        return math.log((n + 1) / (df.get(x, 0) + 0.5)) * part   # a word in every passage still counts a little
    total = sum(weight(x) for x in q) or 1
    scored, section = [], []
    # where some section is headed by the emergency („Изкълчване и навяхване“), only such sections answer it, not the rest
    # of a guide whose title names it too („Счупвания, навяхвания и травми“)
    headed = bool(urgent) and any(urgent[1] & words(it[4]) for it in items)
    for i, (key, kind, text, steps, heading, w, ctx, rest) in enumerate(items):
        if urgent and not urgent[1] & (words(heading) if headed else ctx):
            continue          # an emergency is answered only from a page about it („не диша“ is not „Тежка хипотермия“)
        if urgent and kind == 'proc' and not PREVENT.search(heading) and (
                ' '.join(heading.lower().split()).startswith(urgent[3]) if urgent[3] else urgent[1] & words(heading)):
            # what to do, from a section about the emergency: quoted when no passage carries the question's own words
            # („Лицето ѝ се изкриви и говори неясно“ is the stroke section, whatever words it shares)
            about = (q | urgent[1]) & (ctx | w)
            section.append((sum(weight(x) for x in about) / (total + sum(weight(x) for x in urgent[1] - q)), -i,
                            key, kind, text, steps, heading, True))
        if (before and (AFTER.search(heading) or DURING.search(heading)) and not BEFORE.search(heading)
                or after and (BEFORE.search(heading) or DURING.search(heading)) and not AFTER.search(heading)
                or during and (BEFORE.search(heading) or AFTER.search(heading)) and not DURING.search(heading)
                or calls and PREVENT.search(heading)):
            continue          # „след наводнението“ is not answered from „Подгответе се преди наводнение“
        if len(q) == 1 and (q & GENERIC or not q & ctx):
            continue          # a one-word query needs a page or heading about that word, not the word in passing
        shared = q & w
        context = (q & ctx) - shared          # what the page's title and the heading above say, at half weight
        core = q - GENERIC
        # a list right under a heading that has every word of the question is the answer, whatever its items say:
        # „…тока… хладилника?“ is „Храната в хладилника, когато токът спре“ before a list that only mentions both
        titled = kind == 'proc' and text == heading and len(q) >= 2 and q <= words(heading)
        if titled:
            pass
        elif not shared or not (len(shared | context) >= 2 or len(q) == 1
                              or len(core) == 1 and core <= shared and core <= ctx):   # „генератор безопасно“: one real word, on a page about it
            continue
        cover = (sum(weight(x) for x in shared - rest) + 0.5 * sum(weight(x) for x in context | (extra & w) | (shared & rest))) / total
        if kind == 'proc' and q <= w:
            cover = max(cover, MIN_COVER)   # a procedure with every word of the question in it is about the question
        if titled:
            cover = 1.0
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
    if not scored and section and not PET.search(question):   # first aid here is for people
        scored = sorted(section, reverse=True)[:1]
    picked, used = [], set()
    if any(s[7] for s in scored):     # some passage stands under a heading about the question: only those are quoted
        scored = [s for s in scored if s[7]]
    elif how:                         # "how do I…" with no heading about it anywhere: the library has no such instructions
        scored = []
    best = scored[0][0] if scored else 0

    def rarest(heading):
        return max((weight(x) for x in q & words(heading)), default=0)

    def amount(s):
        return any(u for _, u in quantities(normalise(' '.join([s[4]] + s[5]))))
    if asks_amount and scored and amount(scored[0]):
        scored = [s for s in scored if amount(s)]     # "how much" is answered by an amount, not by a list beside it
    on_task = any(s[7] for s in scored if s[0] >= best - CLOSE)
    for score, _, key, kind, text, steps, heading, about in scored:
        if score < best - (CLOSE_HOW if how else CLOSE):
            break                 # a "how do I" question may have several methods (boil, bleach, tablets)
        if picked and guide[key] != guide[picked[0][0]] and (score < best - CLOSE_OTHER or rarest(heading) < rarest(picked[0][4])):
            continue              # another guide is quoted as well only when its heading is as much about the question:
            #                       „Повръщам и не мога да задържа вода“ is „…при диария и повръщане“, not every heading with „вода“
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
