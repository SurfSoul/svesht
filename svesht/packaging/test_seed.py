"""python3 -m unittest svesht/packaging/test_seed.py   (any Python 3, no packages)"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import seed  # noqa: E402


def make_seed(folder, ident, text):
    lib = Path(folder) / 'svesht-seed' / seed.LIBRARY
    (lib / 'documents' / 'svesht').mkdir(parents=True)
    (lib / 'manifests').mkdir()
    (lib / 'text').mkdir()
    (lib / 'documents' / 'svesht' / 'own-water.html').write_text(text, encoding='utf-8')
    (lib / 'manifests' / 'svesht.json').write_text('[]', encoding='utf-8')
    (lib / 'text' / 'a.txt').write_text(text, encoding='utf-8')
    for name in ('catalog.json', 'summary.json', 'search.sqlite', 'index.html', 'reader.css'):
        (lib / name).write_text(ident, encoding='utf-8')
    (lib / seed.STAMP).write_text(json.dumps({'id': ident, 'version': '0.1.0', 'guides': 1}), encoding='utf-8')
    return Path(folder)


class SeedTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.app = make_seed(self.root / 'app1', 'one', 'кипнете водата 1 минута')
        self.target = self.root / 'user' / 'SveshtData'

    def tearDown(self):
        self.tmp.cleanup()

    def page(self):
        return (self.target / seed.LIBRARY / 'documents' / 'svesht' / 'own-water.html').read_text(encoding='utf-8')

    def test_no_seed_in_a_source_run(self):
        self.assertIsNone(seed.bundled(self.root / 'nothing'))
        self.assertIsNone(seed.first_start(self.root / 'nothing', self.target))
        self.assertFalse(self.target.exists())

    def test_first_start_copies_the_library(self):
        self.assertEqual(seed.first_start(self.app, self.target), self.target)
        self.assertEqual(self.page(), 'кипнете водата 1 минута')
        self.assertEqual(seed.stamp(self.target)['id'], 'one')
        self.assertEqual([p.name for p in self.target.parent.iterdir()], ['SveshtData'])    # no work folder left behind

    def test_an_existing_library_is_never_copied_over(self):
        seed.first_start(self.app, self.target)
        (self.target / seed.LIBRARY / 'catalog.json').write_text('mine', encoding='utf-8')
        seed.first_start(self.app, self.target)
        self.assertEqual((self.target / seed.LIBRARY / 'catalog.json').read_text(encoding='utf-8'), 'mine')

    def test_a_folder_with_only_a_map_gets_the_guides_beside_it(self):
        (self.target / 'derived' / 'geo').mkdir(parents=True)
        (self.target / 'derived' / 'geo' / 'map.sqlite').write_text('map', encoding='utf-8')
        self.assertEqual(seed.first_start(self.app, self.target), self.target)
        self.assertEqual((self.target / 'derived' / 'geo' / 'map.sqlite').read_text(encoding='utf-8'), 'map')
        self.assertEqual(self.page(), 'кипнете водата 1 минута')

    def test_a_newer_app_replaces_the_guides_and_keeps_what_was_added(self):
        seed.first_start(self.app, self.target)
        lib = self.target / seed.LIBRARY
        (lib / 'collections').mkdir()
        (lib / 'collections' / 'wikipedia_bg_all_nopic_2026-10.zim').write_text('wiki', encoding='utf-8')
        (lib / 'documents' / 'svesht' / 'own-gone.html').write_text('a guide the new seed no longer has', encoding='utf-8')
        (self.target / 'derived').mkdir()
        (self.target / 'derived' / 'notes.json').write_text('notes', encoding='utf-8')
        app2 = make_seed(self.root / 'app2', 'two', 'кипнете водата 3 минути')
        self.assertTrue(seed.on_start(app2, self.target, self.target))
        self.assertEqual(self.page(), 'кипнете водата 3 минути')
        self.assertEqual(seed.stamp(self.target)['id'], 'two')
        self.assertFalse((lib / 'documents' / 'svesht' / 'own-gone.html').exists())
        self.assertEqual((lib / 'collections' / 'wikipedia_bg_all_nopic_2026-10.zim').read_text(encoding='utf-8'), 'wiki')
        self.assertEqual((self.target / 'derived' / 'notes.json').read_text(encoding='utf-8'), 'notes')
        self.assertEqual([p.name for p in lib.iterdir() if p.name.startswith('seed.')], [])
        self.assertFalse(seed.on_start(app2, self.target, self.target))     # the same seed: nothing to do

    def test_a_newer_app_keeps_downloaded_videos_listed(self):
        app1 = make_seed(self.root / 'app3', 'one-list', 'x')
        (app1 / 'svesht-seed' / seed.LIBRARY / 'catalog.json').write_text('[]', encoding='utf-8')
        seed.first_start(app1, self.target)
        lib = self.target / seed.LIBRARY
        (lib / 'videos' / 'svesht').mkdir(parents=True)
        (lib / 'videos' / 'svesht' / 'film.mp4').write_bytes(b'\x00\x00\x00\x18ftypmp42')
        rec = {'path': 'videos/svesht/film.mp4', 'kind': 'video', 'title': 'Филм', 'publisher': 'Автор', 'source_url': 'https://example.bg/f',
               'license': 'CC BY', 'license_url': 'https://example.bg/f'}
        (lib / 'manifests' / seed.VIDEOS).write_text(json.dumps([rec]), encoding='utf-8')
        app2 = make_seed(self.root / 'app4', 'two-list', 'y')
        (app2 / 'svesht-seed' / seed.LIBRARY / 'catalog.json').write_text(json.dumps([{'id': 'g', 'path': 'documents/svesht/own-water.html', 'title': 'Вода', 'kind': 'html'}]), encoding='utf-8')
        self.assertTrue(seed.on_start(app2, self.target, self.target))
        now = json.loads((lib / 'catalog.json').read_text(encoding='utf-8'))
        self.assertEqual(sorted(r['kind'] for r in now), ['html', 'video'])
        self.assertEqual([r['license'] for r in now if r['kind'] == 'video'], ['CC BY'])

    def test_a_folder_the_person_named_is_left_alone(self):
        other = self.root / 'elsewhere' / 'SveshtData'
        seed.install(self.app / 'svesht-seed', other)
        app2 = make_seed(self.root / 'app2', 'two', 'new')
        self.assertFalse(seed.on_start(app2, self.target, other))
        self.assertEqual(seed.stamp(other)['id'], 'one')

    def test_a_library_not_from_a_seed_or_with_other_records_is_left_alone(self):
        seed.first_start(self.app, self.target)
        app2 = make_seed(self.root / 'app2', 'two', 'new')
        (self.target / seed.LIBRARY / 'manifests' / 'mine.json').write_text('[]', encoding='utf-8')
        self.assertFalse(seed.on_start(app2, self.target, self.target))
        (self.target / seed.LIBRARY / 'manifests' / 'mine.json').unlink()
        (self.target / seed.LIBRARY / seed.STAMP).unlink()
        self.assertFalse(seed.on_start(app2, self.target, self.target))
        self.assertEqual(self.page(), 'кипнете водата 1 минута')


if __name__ == '__main__':
    unittest.main()
