#!/usr/bin/env python3
"""Check a locale catalogue against the English one.

Usage:
    python3 svesht/pipeline/check_catalog.py translations/desktop/en.json translations/desktop/bg.json

Fails (exit 1) when the locale has a key English lacks, a different message type,
different {placeholders}, an empty value, or no Cyrillic at all in a message
that has letters. Missing keys are reported but allowed: they fall back to English.
This is a quick local check; upstream's own generator (packaging/i18n_catalogs.py)
remains the authority before a pull request.
"""
import json
import re
import sys

PLACEHOLDER = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")
CYRILLIC = re.compile(r"[Ѐ-ӿ]")
LATIN_WORD = re.compile(r"[A-Za-z]{2,}")


def load(path):
    def no_dupes(pairs):
        seen = {}
        for key, value in pairs:
            if key in seen:
                raise ValueError(f"{path}: duplicate key {key!r}")
            seen[key] = value
        return seen

    with open(path, encoding="utf-8") as f:
        return json.load(f, object_pairs_hook=no_dupes)


def placeholders(value):
    if isinstance(value, dict):
        found = set()
        for form in value.values():
            found |= set(PLACEHOLDER.findall(form))
        return found - {"count"}
    return set(PLACEHOLDER.findall(value))


def check(en, loc):
    errors, missing = [], []
    for key in loc:
        if key not in en:
            errors.append(f"{key}: not in English catalogue")
    for key, source in en.items():
        if key not in loc:
            missing.append(key)
            continue
        target = loc[key]
        if type(source) is not type(target):
            errors.append(f"{key}: type differs from English")
            continue
        if isinstance(target, dict):
            if "other" not in target:
                errors.append(f"{key}: plural object needs an 'other' form")
            exact_en = {k for k in source if k.startswith("=")}
            exact_loc = {k for k in target if k.startswith("=")}
            if exact_en != exact_loc:
                errors.append(f"{key}: exact selectors differ {sorted(exact_en)} vs {sorted(exact_loc)}")
            texts = list(target.values())
        else:
            texts = [target]
        if any(not isinstance(t, str) or not t.strip() for t in texts):
            errors.append(f"{key}: empty or non-string value")
            continue
        if placeholders(source) != placeholders(target):
            errors.append(f"{key}: placeholders differ {sorted(placeholders(source))} vs {sorted(placeholders(target))}")
        for t in texts:
            bare = PLACEHOLDER.sub("", t)
            if LATIN_WORD.search(bare) and not CYRILLIC.search(bare):
                errors.append(f"{key}: no Cyrillic text (untranslated?): {t!r}")
    return errors, missing


def main(argv):
    if len(argv) != 3:
        print(__doc__)
        return 2
    en, loc = load(argv[1]), load(argv[2])
    errors, missing = check(en, loc)
    for line in errors:
        print("ERROR", line)
    for key in missing:
        print("missing (falls back to English):", key)
    print(f"{len(en)} English messages, {len(loc)} translated, {len(missing)} missing, {len(errors)} errors")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
