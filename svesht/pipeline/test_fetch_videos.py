"""fetch_videos.py with a stand-in for yt-dlp: no network. Run: python3 -m unittest svesht/pipeline/test_fetch_videos.py"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch_videos  # noqa: E402

URL = 'https://www.youtube.com/watch?v=%s'


class Fetch(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        films = [{'id': 'a', 'source_url': URL % 'AAAAAAAAAAA'}, {'id': 'b', 'source_url': URL % 'BBBBBBBBBBB'},
                 {'id': 'c', 'source_url': URL % 'CCCCCCCCCCC'}, {'id': 'own', 'source': 'a', 'source_url': 'https://svesht.bg/'}]
        (self.tmp / 'videos.json').write_text(json.dumps(films), encoding='utf-8')
        (self.tmp / 'sources.csv').write_text('id,status\na,approved\nb,candidate\nc,approved\n', encoding='utf-8')
        self.calls, self.said = [], []

    def run_tool(self, cmd, **kw):
        self.calls.append(cmd)
        if '--print' in cmd:
            cc = cmd[-1].endswith('AAAAAAAAAAA')
            return SimpleNamespace(returncode=0, stdout='Creative Commons Attribution license (reuse allowed)\n' if cc else 'NA\n')
        Path(cmd[cmd.index('-o') + 1]).write_bytes(b'film')
        return SimpleNamespace(returncode=0)

    def get(self, url, timeout=0, context=None):
        raise OSError('no network in tests')

    def fetch(self):
        return fetch_videos.fetch(self.tmp / 'out', self.tmp / 'videos.json', self.tmp / 'sources.csv', self.run_tool, self.get, self.said.append)

    def test_only_an_approved_film_with_an_open_licence_is_fetched(self):
        self.assertEqual(self.fetch(), ['a'])
        self.assertTrue((self.tmp / 'out' / 'a.mp4').is_file())
        self.assertFalse(any('BBBBBBBBBBB' in ' '.join(c) for c in self.calls))        # not approved: YouTube is not even asked
        self.assertFalse(any('-o' in c and c[-1].endswith('CCCCCCCCCCC') for c in self.calls))
        self.assertTrue(any('does not show a Creative Commons licence' in s and s.endswith(': c') for s in self.said))

    def test_a_film_already_here_is_not_fetched_again(self):
        self.fetch()
        self.calls.clear()
        self.assertEqual(self.fetch(), ['a'])
        self.assertFalse(any('AAAAAAAAAAA' in ' '.join(c) for c in self.calls))


if __name__ == '__main__':
    unittest.main()
