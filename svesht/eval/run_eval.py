#!/usr/bin/env python3
"""Run the quoted-answer mode (svesht/pipeline/quote.py, no model) over the test questions and print what Chat would say.

    python3 svesht/eval/run_eval.py --data ~/SveshtData                 # the 50 questions: answered / refused
    python3 svesht/eval/run_eval.py --data ~/SveshtData --checks        # the lines of emergency_checks.txt as well
    python3 svesht/eval/run_eval.py --data ~/SveshtData --full q07      # the whole answer for one question
    python3 svesht/eval/run_eval.py --data ~/SveshtData --file svesht/eval/everyday.bg.txt    # another list, one per line

It reads the pages make_library.py wrote (library-data/manifests/svesht.json), as Chat does, and needs no index. An
answer here is only "something was quoted": whether the quote answers the question is read by a person, and what must
never be quoted is pinned in svesht/pipeline/test_quote.py. Only the standard library is used.
"""
import argparse
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'pipeline'))
import quote  # noqa: E402


def pages(data):
    lib = Path(os.path.expanduser(data)) / 'library-data'
    recs = json.loads((lib / 'manifests' / 'svesht.json').read_text(encoding='utf-8'))
    return [(r['path'], (lib / r['path']).read_text(encoding='utf-8')) for r in recs]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--data', required=True, help='data folder holding library-data/')
    ap.add_argument('--checks', action='store_true', help='also run the lines of emergency_checks.txt')
    ap.add_argument('--file', help='a list of questions, one per line (# starts a comment), instead of the 50')
    ap.add_argument('--full', nargs='*', default=None, help='print the whole answer (for these ids or line numbers; all when none given)')
    args = ap.parse_args()
    pg = pages(args.data)
    if args.file:
        lines = [x.strip() for x in Path(args.file).read_text(encoding='utf-8').splitlines()]
        qs = [(f'{i:03d}', x) for i, x in enumerate((x for x in lines if x and not x.startswith('#')), 1)]
    else:
        qs = [(q['id'], q['q']) for q in map(json.loads, (HERE / 'questions.bg.jsonl').read_text(encoding='utf-8').splitlines()) if q]
    if args.checks:
        qs += [(f'c{i:02d}', line.strip()) for i, line in
               enumerate((HERE / 'emergency_checks.txt').read_text(encoding='utf-8').splitlines(), 1) if line.strip()]
    answered = 0
    for qid, q in qs:
        picks = quote.choose(q, pg)
        answered += bool(picks)
        if args.full is not None and (not args.full or qid in args.full):
            print(f'=== {qid} {q}\n{quote.render(picks, q)}\n')
        elif args.full is None:
            first = picks[0][2].replace('\n', ' ')[:90] if picks else ''
            print(f'{qid} {"ANS" if picks else "---"} {q}' + (f'\n      {picks[0][0]}: {first}' if picks else ''))
    print(f'{answered} of {len(qs)} answered with quotes, {len(qs) - answered} refused')
    return 0


if __name__ == '__main__':
    sys.exit(main())
