#!/usr/bin/env python3
"""Compare the numbers in a source text with the numbers in its translation.

A translated first-aid step with a wrong dose is the worst failure this project
can ship, so every translated section passes through this check before it is
accepted. It needs no model and no network.

What it does
- Pulls every number out of both texts, with the unit that follows it when there is one.
- Normalises decimal commas (Bulgarian "0,5") and decimal points ("0.5"), thousands
  separators, ranges ("5-10", "5–10"), fractions ("1/2") and percentages.
- Maps Bulgarian unit spellings to the same canonical unit as English ("мл" = "ml").
- Reports numbers that are missing, added, or attached to a different unit.

What it does not do
- It does not read numbers written as words ("two", "две"). The translation prompt
  tells the model to keep digits as digits and words as words; a section where the
  source spells out a quantity is listed in `spelled_out_warning` for a human to read.
- It does not convert units. A translation must keep the source's units. If the
  source is in ounces or Fahrenheit, the translation keeps them and may add the
  metric value in brackets; the added value then shows as "added" and is reviewed.

Usage
    python3 numcheck.py source.txt translation.txt        # exit 1 when they differ
    python3 numcheck.py --json source.txt translation.txt

Library use
    from numcheck import compare
    report = compare(source_text, translated_text)
    if not report["ok"]: ...
"""
import json
import re
import sys
from collections import Counter
from fractions import Fraction

# Canonical unit -> spellings, lower case. Longer spellings are matched first.
UNITS = {
    "mg": ["mg", "мг", "milligram", "milligrams", "милиграм", "милиграма", "милиграми"],
    "mcg": ["mcg", "µg", "μg", "мкг", "microgram", "micrograms", "микрограм", "микрограма", "микрограми"],
    "g": ["g", "г", "гр", "gram", "grams", "грам", "грама", "грамове"],
    "kg": ["kg", "кг", "kilogram", "kilograms", "килограм", "килограма", "килограми"],
    "ml": ["ml", "мл", "millilitre", "millilitres", "milliliter", "milliliters", "милилитър", "милилитра", "милилитри"],
    "l": ["l", "л", "litre", "litres", "liter", "liters", "литър", "литра", "литри"],
    "mm": ["mm", "мм", "millimetre", "millimetres", "millimeter", "millimeters", "милиметър", "милиметра", "милиметри"],
    "cm": ["cm", "см", "centimetre", "centimetres", "centimeter", "centimeters", "сантиметър", "сантиметра", "сантиметри"],
    "m": ["m", "м", "metre", "metres", "meter", "meters", "метър", "метра", "метри"],
    "km": ["km", "км", "kilometre", "kilometres", "kilometer", "kilometers", "километър", "километра", "километри"],
    "%": ["%", "percent", "per cent", "процент", "процента", "проценти", "на сто"],
    "c": ["°c", "º c", "ºc", "° c", "degrees celsius", "градуса по целзий", "градус по целзий", "градуса целзий"],
    "f": ["°f", "ºf", "° f", "degrees fahrenheit", "градуса по фаренхайт", "градус по фаренхайт"],
    "s": ["s", "sec", "secs", "second", "seconds", "сек", "секунда", "секунди"],
    "min": ["min", "mins", "minute", "minutes", "мин", "минута", "минути"],
    "h": ["h", "hr", "hrs", "hour", "hours", "ч", "час", "часа", "часове"],
    "day": ["day", "days", "ден", "дни", "дена", "денонощие", "денонощия"],
    "week": ["week", "weeks", "седмица", "седмици"],
    "month": ["month", "months", "месец", "месеца", "месеци"],
    "year": ["year", "years", "година", "години"],
    "drop": ["drop", "drops", "капка", "капки"],
    "tsp": ["tsp", "teaspoon", "teaspoons", "ч.л.", "чаена лъжичка", "чаени лъжички"],
    "tbsp": ["tbsp", "tablespoon", "tablespoons", "с.л.", "супена лъжица", "супени лъжици"],
    "cup": ["cup", "cups", "чаша", "чаши"],
    "tablet": ["tablet", "tablets", "pill", "pills", "таблетка", "таблетки", "хапче", "хапчета"],
    "oz": ["oz", "ounce", "ounces", "унция", "унции"],
    "lb": ["lb", "lbs", "pound", "pounds", "фунт", "фунта", "фунтове"],
    "in": ["inch", "inches", "инч", "инча", "инчове"],
    "ft": ["ft", "foot", "feet", "фут", "фута", "футове"],
    "gal": ["gal", "gallon", "gallons", "галон", "галона", "галони"],
    "v": ["v", "volt", "volts", "в", "волт", "волта", "волтове"],
    "w": ["w", "watt", "watts", "вт", "ват", "вата", "ватове"],
    "a": ["amp", "amps", "ampere", "amperes", "ампер", "ампера", "ампери"],
    "ppm": ["ppm"],
    "x": ["times", "път", "пъти"],
}

_SPELLING_TO_UNIT = {}
for _canonical, _spellings in UNITS.items():
    for _s in _spellings:
        _SPELLING_TO_UNIT[_s] = _canonical
_UNIT_ALTERNATION = "|".join(
    re.escape(s) for s in sorted(_SPELLING_TO_UNIT, key=len, reverse=True)
)

# A number: optional sign, digits with optional thousands groups, optional decimal part.
_NUM = r"\d{1,3}(?:[   ]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?"
_TOKEN = re.compile(
    rf"(?<![\w.,])(?P<a>{_NUM})"
    rf"(?:\s?(?P<sep>[-–—/]|to|до)\s?(?P<b>{_NUM}))?"
    rf"(?:\s?(?P<unit>{_UNIT_ALTERNATION})(?![\w]))?",
    re.IGNORECASE,
)

_SPELLED = re.compile(
    r"\b(one|two|three|four|five|six|seven|eight|nine|ten|half|quarter|twice|"
    r"един|една|едно|два|две|три|четири|пет|шест|седем|осем|девет|десет|половин|четвърт)\b"
    r"\s+(" + _UNIT_ALTERNATION + r")(?![\w])",
    re.IGNORECASE,
)


def _to_number(text):
    """'1 500' -> 1500, '0,5' -> 0.5, '1,500' -> 1500 (English thousands), '2.5' -> 2.5."""
    t = re.sub(r"[   ]", "", text)
    if re.fullmatch(r"\d{1,3}(,\d{3})+", t):          # 1,500 or 12,000: English thousands
        t = t.replace(",", "")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", t) and len(t) > 5:   # 1.500.000: European thousands
        t = t.replace(".", "")
    else:
        t = t.replace(",", ".")
    value = float(t)
    return int(value) if value == int(value) else round(value, 6)


def extract(text):
    """All quantities in a text as (value, unit) pairs. unit is '' when none follows."""
    found = []
    for m in _TOKEN.finditer(text):
        unit = _SPELLING_TO_UNIT.get((m.group("unit") or "").lower(), "")
        a, b, sep = m.group("a"), m.group("b"), m.group("sep")
        if b and sep == "/" and a.isdigit() and b.isdigit():
            # a fraction such as 1/2 or 3/4 cup; a date such as 12/2026 stays two numbers
            if 0 < int(b) <= 16 and int(a) <= 16:
                found.append((round(float(Fraction(int(a), int(b))), 6), unit))
                continue
        found.append((_to_number(a), unit))
        if b:
            found.append((_to_number(b), unit))
    return found


def compare(source, translation):
    """Report how the quantities in two texts differ."""
    src, dst = Counter(extract(source)), Counter(extract(translation))
    missing = list((src - dst).elements())
    added = list((dst - src).elements())

    # A number that kept its value but changed or lost its unit is the most
    # dangerous case, so name it separately.
    unit_changed = []
    for value, unit in list(missing):
        for other in list(added):
            if other[0] == value and other[1] != unit:
                unit_changed.append({"value": value, "source_unit": unit, "translation_unit": other[1]})
                missing.remove((value, unit))
                added.remove(other)
                break

    spelled = [m.group(0) for m in _SPELLED.finditer(source)]
    return {
        "ok": not missing and not added and not unit_changed,
        "source_count": sum(src.values()),
        "translation_count": sum(dst.values()),
        "missing": [{"value": v, "unit": u} for v, u in missing],
        "added": [{"value": v, "unit": u} for v, u in added],
        "unit_changed": unit_changed,
        "spelled_out_warning": spelled,
    }


def main(argv):
    as_json = "--json" in argv
    paths = [a for a in argv[1:] if not a.startswith("--")]
    if len(paths) != 2:
        print(__doc__)
        return 2
    with open(paths[0], encoding="utf-8") as f:
        source = f.read()
    with open(paths[1], encoding="utf-8") as f:
        translation = f.read()
    report = compare(source, translation)
    if as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print("OK" if report["ok"] else "MISMATCH")
        for key in ("missing", "added", "unit_changed", "spelled_out_warning"):
            for item in report[key]:
                print(f"  {key}: {item}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
