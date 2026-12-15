#!/usr/bin/env python3
"""Check the numbers in a chat answer against the library pages the answer cites.

numcheck.py guards translation: the Bulgarian page keeps the source's numbers. This file guards the
answer: the model may not state a quantity the cited page does not give, or attach a page's number to
the wrong thing. Phase 0 showed why. With the right page in front of it, BgGPT 4B wrote
"8 капки белина на литър вода [S1]" (the page: 8 drops per gallon, 2 per litre), "1 капка на 1 литър",
and with no page at all it wrote whole paracetamol dose tables.

    from answercheck import check_answer
    report = check_answer(answer, {"S1": page_text}, library_matched=True, question=question)
    report["verdict"]   # "pass", "flag" or "block"

What it checks
a) Grounding. Every quantity in the answer (value and unit, as numcheck.py reads them) must occur in a
   page the answer cites. The same value with another unit, or with none, is a unit change.
b) Pairing. "X на литър", "X per gallon", "X на 1 литър", or an answer table row "1 литър | X": the
   dose X (drops, spoons, ml, mg, g, tablets) must sit next to the same amount of water on the page, in
   one sentence or one table row (each cell with its row's first cell).
c) Action. A time given for boiling must be a boiling time on the page. When the answer's sentence is
   only the number ("30 минути."), the question says what it is about.
d) No source. With no library match, or no valid citation, any quantity with a unit is blocked.

Verdicts: "block" (ungrounded quantity with a unit, unit change, wrong pairing, wrong action, or no
source), "flag" (a number without a unit that the page does not have), else "pass".

Known limits
- A number that is on the page and is used for the wrong thing passes unless (b) or (c) covers it:
  "оставете да престои 30 минути" given as the answer to a question about something else than boiling
  is not caught.
- Number words are read only right before a unit ("една минута", "five drops").
- Ratios per body weight (mg/kg) are not paired; they are blocked when no page matches.
- Answer-side only: it does not judge whether the answer addresses the question or leaves out a step.

Only the standard library is used.
"""
import html
import re
import sys
from fractions import Fraction
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from numcheck import UNITS, _NUM, _to_number  # noqa: E402

# Units numcheck does not need for translation but an answer check does: a quart is the page's "кварт/литър".
EXTRA_UNITS = {
    "qt": ["qt", "quart", "quarts", "кварт", "кварта", "кварти"],
    "pt": ["pint", "pints", "пинта", "пинти"],
}
ALL_UNITS = {**UNITS, **EXTRA_UNITS}
SPELLING = {s: u for u, spellings in ALL_UNITS.items() for s in spellings}
UNIT_RX = "|".join(re.escape(s) for s in sorted(SPELLING, key=len, reverse=True))
TOKEN = re.compile(
    rf"(?<![\w.,])(?P<a>{_NUM})"
    rf"(?:\s?(?P<sep>[-–—/]|to|до)\s?(?P<b>{_NUM}))?"
    rf"(?:\s?(?P<unit>{UNIT_RX})(?![\w]))?",
    re.IGNORECASE,
)

DOSE = {"drop", "tsp", "tbsp", "ml", "mg", "mcg", "g", "tablet", "cup"}
WATER = {"l", "gal", "qt", "pt", "ml"}
TIME = {"s", "min", "h"}
BOIL = re.compile(r"\b(ври|вре|вари|варете|варене|кип\w*|boil\w*)", re.IGNORECASE)
PER = re.compile(
    rf"(?:\bна|\bза|\bв|\bper|\bfor|\bto|\bin|/)\s+(?:всеки|всяка|всяко|each|every|a|an)?\s*(?:(?P<n>{_NUM})\s*)?(?P<u>{UNIT_RX})(?![\w])"
    rf"(?:\s+(?:или|or)\s+(?P<u2>{UNIT_RX})(?![\w]))?",
    re.IGNORECASE,
)

WORDS = {
    "един": 1, "една": 1, "едно": 1, "два": 2, "две": 2, "три": 3, "четири": 4, "пет": 5, "шест": 6,
    "седем": 7, "осем": 8, "девет": 9, "десет": 10, "половин": 0.5, "четвърт": 0.25,
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "half": 0.5, "quarter": 0.25,
}
SPELLED = re.compile(r"\b(" + "|".join(WORDS) + r")\s+(" + UNIT_RX + r")(?![\w])", re.IGNORECASE)
SLASH_UNITS = re.compile(rf"(?<![\w.,])({_NUM})\s*({UNIT_RX})\s*/\s*({UNIT_RX})(?![\w])", re.IGNORECASE)

MESSAGES_BG = {
    "no_source": "„{q}“: няма страница от библиотеката, която да го потвърждава.",
    "ungrounded": "„{q}“ не се среща в цитирания източник.",
    "unit_changed": "„{q}“: в източника това число е с друга мерна единица или без такава.",
    "wrong_pairing": "„{q} на {d}“: в източника това количество не е за {d}.",
    "wrong_action": "„{q}“: в източника това време не е за кипене.",
    "unitless": "Числото {q} не се среща в цитирания източник.",
}
UNIT_BG = {"drop": "капки", "tsp": "ч.л.", "tbsp": "с.л.", "ml": "мл", "mg": "мг", "mcg": "мкг", "g": "г", "l": "л",
           "gal": "галона", "qt": "кварта", "pt": "пинти", "min": "мин", "h": "ч", "s": "сек", "%": "%",
           "m": "м", "ft": "фута", "kg": "кг", "tablet": "таблетки", "cup": "чаши", "oz": "унции",
           "day": "дни", "week": "седмици", "month": "месеца", "year": "години", "c": "°C", "f": "°F"}


# ------------------------------------------------------------------------ reading --
def normalise(text):
    """Text as the check reads it: number words before a unit as digits, '1 кварт/литър' as two quantities,
    no Markdown emphasis."""
    text = text.replace("**", "").replace("__", "")
    text = SPELLED.sub(lambda m: f"{WORDS[m.group(1).lower()]} {m.group(2)}", text)
    def split(m):   # only two amounts of water ("1 кварт/литър"); "15 mg/kg" is a rate, left as it is
        if SPELLING[m.group(2).lower()] in WATER and SPELLING[m.group(3).lower()] in WATER:
            return f"{m.group(1)} {m.group(2)} / {m.group(1)} {m.group(3)}"
        return m.group(0)
    return SLASH_UNITS.sub(split, text)


def quantities(text):
    """(value, unit) pairs, as numcheck.extract reads them, with the extra units above."""
    found = []
    for m in TOKEN.finditer(text):
        unit = SPELLING.get((m.group("unit") or "").lower(), "")
        a, b, sep = m.group("a"), m.group("b"), m.group("sep")
        if b and sep == "/" and a.isdigit() and b.isdigit() and 0 < int(b) <= 16 and int(a) <= 16:
            found.append((round(float(Fraction(int(a), int(b))), 6), unit))
            continue
        found.append((_to_number(a), unit))
        if b:
            found.append((_to_number(b), unit))
    return found


def per_amounts(text):
    """The amounts of water a sentence states a dose for: 'на литър' is 1 l, 'на всеки 2 галона' is 2 gal."""
    out = []
    for m in PER.finditer(text):
        n = _to_number(m.group("n")) if m.group("n") else 1
        for u in (m.group("u"), m.group("u2")):     # "на всеки кварт или литър": both
            unit = SPELLING.get((u or "").lower(), "")
            if unit in WATER:
                out.append((n, unit))
    return out


def is_table_row(line):
    return line.strip().startswith("|") and line.strip().endswith("|") and not re.fullmatch(r"\|[\s:|-]+\|", line.strip())


def segments(text):
    """Sentences, and table rows as (first cell + one other cell) pairs. Each is (text, water amounts)."""
    out = []
    for line in normalise(text).splitlines():
        if not line.strip():
            continue
        if is_table_row(line):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            water = [q for q in quantities(cells[0]) if q[1] in WATER]
            for cell in cells[1:]:
                out.append((cells[0] + " | " + cell, water))
            continue
        for sentence in re.split(r"(?<=[.!?])\s+(?=[^\W\d_]|\d)", line):
            if sentence.strip():
                out.append((sentence, per_amounts(sentence)))
    return out


def strip_markers(answer):
    """Remove what is not a quantity: source keys, document ids, links, list numbering."""
    t = re.sub(r"\[\s*[SM]\d+(?:\s*[,;]\s*[SM]\d+)*\s*\]", " ", answer)
    t = re.sub(r"\b[SM]\d+\b", " ", t)
    t = re.sub(r"doc_id\s*=\s*\S+", " ", t)
    t = re.sub(r"https?://\S+", " ", t)
    t = re.sub(r"(?m)^\s*(?:[-*+]\s+)?\d{1,2}[.)]\s+", "", t)
    t = re.sub(r"(?i)(метод|стъпка|method|step)\s+\d{1,2}\b", r"\1", t)   # "Метод 1:" is a label, not a quantity
    return t


def ignorable(q):
    """Unitless numbers that are not quantities: years and the emergency number."""
    v, u = q
    return u == "" and (v == 112 or (isinstance(v, int) and 1900 <= v <= 2100))


class _Text(HTMLParser):
    BLOCK = {"p", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6", "br", "blockquote", "table", "ul", "ol"}

    def __init__(self):
        super().__init__()
        self.lines, self.cur, self.row, self.cell, self.skip = [], [], None, None, 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip += 1
        elif tag == "tr":
            self.flush()
            self.row = []
        elif tag in ("td", "th"):
            self.cell = []
        elif tag in self.BLOCK:
            self.flush()

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip -= 1
        elif tag in ("td", "th") and self.row is not None and self.cell is not None:
            self.row.append(" ".join("".join(self.cell).split()))
            self.cell = None
        elif tag == "tr" and self.row is not None:
            self.lines.append("| " + " | ".join(self.row) + " |")
            self.row = None
        elif tag in self.BLOCK:
            self.flush()

    def handle_data(self, data):
        if self.skip:
            return
        (self.cell if self.cell is not None else self.cur).append(data)

    def flush(self):
        s = " ".join("".join(self.cur).split())
        if s:
            self.lines.append(s)
        self.cur = []


def page_text_from_html(doc):
    """A library HTML page as text the check can pair: blocks one per line, table rows as '| a | b |'."""
    p = _Text()
    p.feed(doc)
    p.close()
    p.flush()
    return html.unescape("\n".join(p.lines))


# ------------------------------------------------------------------------- check --
def fmt(q):
    v, u = q
    v = str(v).replace(".", ",")
    return f"{v} {UNIT_BG.get(u, u)}".strip()


def bare(seg):
    """A sentence that is little more than its numbers ("30 минути.", "**1 минута**"): the question says what it is about."""
    words = re.findall(r"[^\W\d_]{3,}", TOKEN.sub(" ", seg))
    return len(words) <= 1


def check_answer(answer_text, cited_pages, library_matched, question=""):
    """cited_pages: {source key: page text} for the citations in the answer that are valid. Returns a report."""
    clean = strip_markers(answer_text)
    problems = []

    def problem(code, q, d=None):
        if any(p["code"] == code and p["quantity"] == fmt(q) and p["per"] == (fmt(d) if d else None) for p in problems):
            return      # each problem once
        problems.append({"code": code, "quantity": fmt(q), "per": fmt(d) if d else None,
                         "message_bg": MESSAGES_BG[code].format(q=fmt(q), d=fmt(d) if d else "")})

    ans_quants = [q for q in quantities(normalise(clean)) if not ignorable(q)]
    if not library_matched or not cited_pages:
        for q in dict.fromkeys(ans_quants):
            if q[1]:
                problem("no_source", q)
        verdict = "block" if problems else "pass"
        return {"verdict": verdict, "problems": problems, "checked": len(ans_quants)}

    page = "\n".join(cited_pages.values())
    page_quants = set(quantities(normalise(page)))
    page_segs = [(s, set(quantities(s)), set(w)) for s, w in segments(page)]

    # a) grounding
    for q in dict.fromkeys(ans_quants):
        if q in page_quants:
            continue
        if any(p[0] == q[0] for p in page_quants) and q[1]:
            problem("unit_changed", q)
        elif q[1]:
            problem("ungrounded", q)
        else:
            problem("unitless", q)

    # b) pairing and c) action, sentence by sentence
    boil_question = bool(BOIL.search(question or ""))
    for seg, water in segments(clean):
        qs = [q for q in quantities(seg) if not ignorable(q)]
        for q in qs:
            if q[1] in DOSE and water:
                for d in water:
                    if not any(q in pq and d in pw for _, pq, pw in page_segs):
                        problem("wrong_pairing", q, d)
            if q[1] in TIME and q in page_quants:
                about_boiling = BOIL.search(seg) or (boil_question and bare(seg))
                if about_boiling and not any(q in pq and BOIL.search(s) for s, pq, _ in page_segs):
                    problem("wrong_action", q)

    blocking = {"ungrounded", "unit_changed", "wrong_pairing", "wrong_action"}
    verdict = "block" if any(p["code"] in blocking for p in problems) else "flag" if problems else "pass"
    return {"verdict": verdict, "problems": problems, "checked": len(ans_quants)}


def main(argv):
    """python3 answercheck.py answer.txt page.html|page.md [question]"""
    import json
    if len(argv) < 3:
        print(main.__doc__)
        return 2
    answer = Path(argv[1]).read_text(encoding="utf-8")
    page = Path(argv[2]).read_text(encoding="utf-8")
    if argv[2].endswith((".html", ".htm")):
        page = page_text_from_html(page)
    report = check_answer(answer, {"S1": page}, True, argv[3] if len(argv) > 3 else "")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["verdict"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
