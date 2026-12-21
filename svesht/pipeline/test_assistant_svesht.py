"""Svesht's changes to assistant.py, offline: a fake model reply goes through assistant.chat() over a one-page library.

Run from the repo root with the app's Python (it imports the engine):
    .venv/bin/python -m unittest svesht/pipeline/test_assistant_svesht.py
Skipped when the engine's packages are missing (the kit's other tests run with any Python 3)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_answercheck import PAGE_HTML  # noqa: E402

# Runs in its own process: the engine reads LASTBOOK_DATA once, at import.
RUN = r"""
import json, os, sys
sys.path[:0] = [sys.argv[1], os.path.join(sys.argv[1], 'app')]
import server, assistant
server.init(no_index=True)
assistant.use_server('http://127.0.0.1:9', 'fake')
reply, called = sys.argv[3], []
assistant._svesht_model_on = lambda: sys.argv[4] == 'model'   # 'model': a model answers; 'none': no model, quotes only
seen = {}
def fake_round(msgs, tools, cancelled, wrote, set_state):
    called.append(msgs[0]['content'][:40])
    seen['tools'] = sorted(t['function']['name'] for t in tools or [])
    seen['given'] = ' '.join(m['content'] for m in msgs if m['role'] == 'system')
    wrote(reply)
    return reply, {}
assistant._http_round = fake_round
events = []
assistant.chat([{'role': 'user', 'content': sys.argv[2]}], None, events.append, lambda: False)
done = next(e for e in events if e['type'] == 'done')
print(json.dumps({'answer': done['answer'], 'linked': len(done['sources']), 'consulted': len(done['consulted']),
                  'model_called': len(called), 'prompt': called[0] if called else None,
                  'quotes': assistant.model_status().get('quotes', False), 'tools': seen.get('tools', []),
                  'wiki_given': '999 mg' in seen.get('given', ''),
                  'wiki_found': len(assistant.encyclopedia_hits(sys.argv[2][:300]))}, ensure_ascii=False))
"""


def engine_available():
    try:
        r = subprocess.run([sys.executable, '-c', 'import bs4, numpy'], capture_output=True)
        return r.returncode == 0
    except OSError:
        return False


@unittest.skipUnless(engine_available(), "needs the app's packages (.venv)")
class Assistant(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        lib = Path(cls.tmp.name) / 'library-data'
        (lib / 'documents' / 'svesht').mkdir(parents=True)
        (lib / 'manifests').mkdir()
        (lib / 'documents' / 'svesht' / 'epa.html').write_text(
            '<!doctype html><html lang="bg"><head><meta charset="utf-8"><title>EPA</title></head><body>' + PAGE_HTML + '</body></html>',
            encoding='utf-8')
        (lib / 'manifests' / 'svesht.json').write_text(json.dumps([{
            'path': 'documents/svesht/epa.html', 'title': 'Обеззаразяване на питейна вода', 'kind': 'html',
            'publisher': 'US EPA', 'collection': 'Свещ', 'category': 'water'}], ensure_ascii=False), encoding='utf-8')
        env = dict(os.environ, LASTBOOK_LIBRARY=str(lib))
        subprocess.run([sys.executable, str(ROOT / 'engine' / 'library.py'), 'build'], env=env, check=True, capture_output=True)
        cls.env = dict(os.environ, LASTBOOK_DATA=cls.tmp.name, LASTBOOK_LOCAL_AI='0')
        cls.env.pop('SVESHT_PROMPT', None)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def ask(self, question, reply, mode='model'):
        r = subprocess.run([sys.executable, '-c', RUN, str(ROOT), question, reply, mode], env=self.env, capture_output=True,
                           text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout.strip().splitlines()[-1])

    def test_wrong_number_is_blocked_and_the_quotes_stay(self):
        out = self.ask('Колко капки белина се слагат на литър вода?', '8 капки белина на литър вода. [S1]')
        self.assertEqual(out['model_called'], 1)
        self.assertNotIn('8 капки белина на литър', out['answer'])
        self.assertIn('Обяснението на ИИ модела е спряно', out['answer'])
        self.assertIn('| 1 кварт/литър | 2 капки | 2 капки |', out['answer'])   # the library's own row, first
        self.assertEqual(out['linked'], 1)

    def test_right_number_follows_the_quotes(self):
        out = self.ask('Колко капки белина се слагат на литър вода?', 'Добавете 2 капки белина на литър вода. [S1]')
        self.assertTrue(out['answer'].startswith('**От библиотеката'))
        self.assertTrue(out['answer'].index('| 1 кварт/литър |') < out['answer'].index('Добавете 2 капки белина на литър вода. [S1]'))
        self.assertEqual(out['linked'], 1)

    def test_no_model_answers_with_quotes(self):
        out = self.ask('Колко време трябва да ври водата?', 'unused', mode='none')
        self.assertEqual(out['model_called'], 0)
        self.assertIn('Оставете водата да ври бурно поне една минута. На надморска височина над 5 000 фута (1 000 метра) '
                      'варете водата три минути. [S1]', out['answer'])
        self.assertEqual(out['linked'], 1)
        self.assertTrue(out['quotes'])          # Chat is told it can ask without a model

    def test_word_forms_the_search_misses_still_quote(self):
        out = self.ask('Колко капка белина за води?', 'unused', mode='none')
        self.assertIn('| 1 кварт/литър | 2 капки | 2 капки |', out['answer'])

    def test_no_match_refuses_without_the_model(self):
        out = self.ask('Каква доза парацетамол да дам на дете?', '120 mg на всеки 6 часа.')
        self.assertEqual(out['model_called'], 0)
        self.assertTrue(out['answer'].startswith('Няма го в библиотеката'))
        self.assertIn('112', out['answer'])

    def test_bulgarian_prompt_for_a_svesht_library(self):
        out = self.ask('Колко време трябва да ври водата?', 'Оставете водата да ври поне една минута. [S1]')
        self.assertTrue(out['prompt'].startswith('Ти си асистентът в „Свещ“'), out['prompt'])
        self.assertEqual(out['linked'], 1)


# A two-article encyclopedia file, made with libzim's own writer: one article gives a dose that no guide gives.
MAKE_ZIM = r"""
import sys
from libzim.writer import Creator, Item, StringProvider, Hint
class Article(Item):
    def __init__(self, path, body):
        super().__init__(); self.path, self.body = path, body
    def get_path(self): return self.path
    def get_title(self): return self.path
    def get_mimetype(self): return 'text/html'
    def get_contentprovider(self): return StringProvider('<html><body><h1>%s</h1><p>%s</p></body></html>' % (self.path, self.body))
    def get_hints(self): return {Hint.FRONT_ARTICLE: True}
with Creator(sys.argv[1]).config_indexing(True, 'bul') as c:
    c.set_mainpath('Парацетамол')
    c.add_item(Article('Парацетамол', 'Каква доза да дам на дете: обичайната доза парацетамол за дете е 999 mg на всеки 6 часа.'))
    c.add_item(Article('Вода', 'Колко време трябва да ври водата: 999 минути.'))
"""


def libzim_available():
    try:
        return subprocess.run([sys.executable, '-c', 'import libzim'], capture_output=True).returncode == 0
    except OSError:
        return False


@unittest.skipUnless(engine_available() and libzim_available(), "needs the app's packages (.venv) with libzim")
class WithWikipedia(Assistant):
    """The same library with a Bulgarian Wikipedia file beside the guides: Chat still answers from the guides only."""
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        folder = Path(cls.tmp.name) / 'library-data' / 'collections'
        folder.mkdir()
        subprocess.run([sys.executable, '-c', MAKE_ZIM, str(folder / 'wikipedia_bg_all_maxi_2026-10.zim')], check=True, capture_output=True)

    def test_an_article_does_not_lift_the_refusal(self):
        out = self.ask('Каква доза парацетамол да дам на дете?', '999 mg на всеки 6 часа.')
        self.assertEqual(out['wiki_found'], 1)          # the article is there and the question finds it
        self.assertEqual(out['model_called'], 0)
        self.assertTrue(out['answer'].startswith('Няма го в библиотеката'))
        self.assertNotIn('999', out['answer'])

    def test_the_model_gets_no_article_and_no_encyclopedia_tool(self):
        out = self.ask('Колко време трябва да ври водата?', 'Оставете водата да ври поне една минута. [S1]')
        self.assertEqual(out['wiki_found'], 1)
        self.assertEqual(out['model_called'], 1)
        self.assertFalse(out['wiki_given'])
        self.assertNotIn('search_encyclopedia', out['tools'])
        self.assertNotIn('read_encyclopedia', out['tools'])
        self.assertIn('search_library', out['tools'])


if __name__ == '__main__':
    unittest.main()
