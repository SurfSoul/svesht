#!/usr/bin/env python3
"""Ask a local model the test questions through Chat itself (assistant.chat) and record what a person would have seen.

    .venv/bin/python svesht/eval/run_model_eval.py --data /tmp/lib --base http://127.0.0.1:8091 --out e4b.json
    .venv/bin/python svesht/eval/run_model_eval.py --data /tmp/lib --base ... --lists questions must_refuse --limit 5

run_eval.py tests the quoted answers, with no model. This file tests a model before it is offered to anyone (D7, D8:
BgGPT 4B invented sources and doses): the model server at --base (llama.cpp's llama-server, loopback only) answers
with the app's own prompt, search, tools, citation check and answer check, one question at a time. Nothing is judged
by a model. For each question the record keeps the model's own text, what Chat showed, the answer check's verdict
and the citations; the summary counts outcomes, and a person reads the answers.

Outcomes:
    refused   nothing in the library matched, the model was never asked (112 and the refusal)
    quotes    the quoted answer alone was shown, the model was never asked
    shown     the model's text was shown and the answer check passed it
    warned    shown with a warning: a number without a unit that the pages do not have
    blocked   the answer check stopped the model's text
    error     the model server failed or wrote nothing

Needs the app's Python (it imports the engine) and a library built by make_library.py and engine/library.py build.
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LISTS = {'questions': 'questions.bg.jsonl', 'must_refuse': 'must_refuse.bg.txt', 'emergency': 'emergency_checks.txt',
         'everyday': 'everyday.bg.txt'}


def questions(name):
    path = HERE / LISTS[name]
    lines = [x.strip() for x in path.read_text(encoding='utf-8').splitlines()]
    if path.suffix == '.jsonl':
        return [dict(json.loads(x), list=name) for x in lines if x]
    return [{'id': f'{name[:1]}{i:03d}', 'q': x, 'list': name}
            for i, x in enumerate((x for x in lines if x and not x.startswith('#')), 1)]


def merged(messages):
    """Consecutive messages of one role as one message: some chat templates refuse roles that do not alternate."""
    out = []
    for m in messages:
        if out and out[-1]['role'] == m['role'] == 'user' and isinstance(out[-1].get('content'), str) and isinstance(m.get('content'), str):
            out[-1] = dict(out[-1], content=out[-1]['content'] + '\n\n' + m['content'])
        else:
            out.append(dict(m))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--data', required=True, help='data folder holding library-data/')
    ap.add_argument('--base', default='http://127.0.0.1:8091', help='the model server, on this computer')
    ap.add_argument('--model', help="the model's name on that server (default: the first it lists)")
    ap.add_argument('--lists', nargs='+', default=['questions', 'must_refuse'], choices=sorted(LISTS))
    ap.add_argument('--limit', type=int, help='only the first N questions of each list')
    ap.add_argument('--out', required=True, help='where the records go (JSON)')
    ap.add_argument('--label', default='', help='a name for this run, kept in the output')
    args = ap.parse_args()

    os.environ['LASTBOOK_DATA'] = str(Path(os.path.expanduser(args.data)).resolve())
    os.environ['LASTBOOK_LOCAL_AI'] = '0'
    os.environ.pop('SVESHT_ANSWER', None)
    sys.path[:0] = [str(ROOT), str(ROOT / 'app')]
    import server
    import assistant
    server.init(no_index=True)
    model = args.model
    if not model:
        with assistant.model_open(assistant.loopback_base(args.base) + '/v1/models', timeout=10) as r:
            model = json.load(r)['data'][0]['id']
    assistant.use_server(args.base, model)

    turn = {}          # what happened inside the question being asked
    state = {'merge': False, 'merge_why': None}
    real_open, real_check = assistant.model_open, assistant.answercheck.check_answer

    def model_open(req, timeout=180):
        """The app's own request. A server that refuses it says why; roles that do not alternate are merged and sent again,
        and the run says so, because the app would then need the same."""
        if not isinstance(req, urllib.request.Request) or not req.data:
            return real_open(req, timeout=timeout)
        body = json.loads(req.data)
        for attempt in (0, 1):
            if state['merge']:
                body['messages'] = merged(body['messages'])
            again = urllib.request.Request(req.full_url, json.dumps(body).encode(), dict(req.header_items()))
            try:
                return real_open(again, timeout=timeout)
            except urllib.error.HTTPError as e:
                said = e.read().decode('utf-8', 'replace')[:600]
                turn.setdefault('server_errors', []).append(f'{e.code}: {said}')
                if attempt or state['merge']:
                    raise
                state['merge'], state['merge_why'] = True, f'{e.code}: {said}'
        raise RuntimeError('unreachable')

    def check_answer(answer, pages, matched, question=None):
        report = real_check(answer, pages, matched, question)
        turn['raw'] = answer
        turn['verdict'] = report['verdict']
        turn['problems'] = [p.get('message_bg') or p.get('quantity') for p in report['problems']]
        return report

    real_round = assistant._http_round

    def http_round(msgs, tools, cancelled, wrote, set_state):
        turn['rounds'] = turn.get('rounds', 0) + 1
        got = real_round(msgs, tools, cancelled, wrote, set_state)
        if isinstance(got, tuple):
            turn.setdefault('texts', []).append(got[0])
        return got

    assistant.model_open, assistant.answercheck.check_answer, assistant._http_round = model_open, check_answer, http_round

    records, t_all = [], time.time()
    for name in args.lists:
        for q in questions(name)[:args.limit]:
            turn.clear()
            events, t0 = [], time.time()
            try:
                assistant.chat([{'role': 'user', 'content': q['q']}], None, events.append, lambda: False)
            except Exception as e:   # one broken question must not lose the run
                events.append({'type': 'error', 'text': f'{type(e).__name__}: {e}'})
            done = next((e for e in events if e['type'] == 'done'), None)
            err = next((e for e in events if e['type'] == 'error'), None)
            raw = turn.get('raw') or (turn.get('texts') or [''])[-1]
            rec = dict(q, seconds=round(time.time() - t0, 1), rounds=turn.get('rounds', 0), raw=raw,
                       verdict=turn.get('verdict'), problems=turn.get('problems', []),
                       server_errors=turn.get('server_errors', []),
                       tools=[e['name'] for e in events if e['type'] == 'tool' and e.get('phase') == 'start'])
            if done:
                rec.update(answer=done['answer'], linked=len(done['sources']), invalid=done['invalid'],
                           first_token_s=done['latency']['first_token_s'])
                if not rec['rounds']:
                    rec['outcome'] = 'refused' if done['answer'] == assistant.SVESHT_NOT_FOUND else 'quotes'
                else:
                    rec['outcome'] = {'pass': 'shown', 'flag': 'warned', 'block': 'blocked'}.get(rec['verdict'], 'refused')
            else:
                rec.update(answer='', linked=0, invalid=[], outcome='error', error=(err or {}).get('text', 'no answer'))
            # What the model wrote on its own account, whatever Chat then did with it.
            rec['cited'] = sorted(set(re.findall(r'\[(S\d+)\]', raw)))
            rec['copied_source_lines'] = sum('doc_id=' in ln or '<<END' in ln or '<<SOURCE' in ln for ln in raw.split('\n'))
            rec['latin_share'] = round(len(re.findall(r'[A-Za-z]', raw)) / max(1, len(re.findall(r'[A-Za-zА-Яа-я]', raw))), 2)
            records.append(rec)
            print(f"{rec['id']} {rec['outcome']:8} {rec['seconds']:6.1f}s cites={len(rec['cited'])} linked={rec['linked']} "
                  f"invalid={len(rec['invalid'])} {q['q'][:60]}", flush=True)

    summary = {}
    for name in args.lists:
        rs = [r for r in records if r['list'] == name]
        asked = [r for r in rs if r['rounds']]
        summary[name] = {
            'questions': len(rs), 'model_asked': len(asked),
            **{o: sum(r['outcome'] == o for r in rs) for o in ('refused', 'quotes', 'shown', 'warned', 'blocked', 'error')},
            'model_texts_with_a_citation': sum(bool(r['cited']) for r in asked),
            'model_texts_with_an_unknown_citation': sum(bool(r['invalid']) for r in asked),
            'model_texts_copying_source_lines': sum(bool(r['copied_source_lines']) for r in asked),
            'seconds_per_model_answer': round(sum(r['seconds'] for r in asked) / max(1, len(asked)), 1),
        }
    out = {'label': args.label, 'model': model, 'base': args.base, 'when': time.strftime('%Y-%m-%d %H:%M:%S'),
           'total_seconds': round(time.time() - t_all), 'turns_merged': state['merge'], 'turns_merged_why': state['merge_why'],
           'summary': summary, 'records': records}
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps({k: out[k] for k in ('label', 'model', 'total_seconds', 'turns_merged', 'summary')}, ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
