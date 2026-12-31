"""Add-ons the person downloads (extras.py): what a list may name, that nothing is asked before a download is started, and a
whole download against a local HTTPS server that exists only here: placed, checked, paused and carried on, refused.
Needs the `openssl` program for the test server's certificate; those cases are skipped without it. Any Python 3."""
import hashlib
import http.server
import json
import os
import shutil
import socketserver
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import extras  # noqa: E402
import hear  # noqa: E402

WIKI = 'wikipedia_bg_all_nopic_2026-10.zim'
MODEL = 'ggml-large-v3-turbo-q5_0.bin'


def sha(b):
    return hashlib.sha256(b).hexdigest()


def listing(**items):
    return {'version': 1, 'updated': '2026-12-22', 'items': [{'id': k, **v} for k, v in items.items()]}


def one(url, size=10 ** 9, digest='a' * 64):
    return {'files': [{'url': url, 'size': size, 'sha256': digest}]}


class Lists(unittest.TestCase):
    def test_bundled_list_is_valid_and_names_only_known_hosts(self):
        m = extras.bundled()
        for it in m['items'].values():
            for f in it['files']:
                self.assertTrue(f['url'].startswith('https://' + extras.KINDS[it['id']]['host'] + '/'), f['url'])
        from engine.setup import download
        for k in extras.KINDS.values():
            self.assertTrue(download.host_allowed(k['host']), k['host'])
        self.assertTrue(download.url_allowed(extras.REMOTE))

    def test_refused(self):
        good = 'https://mirror.download.kiwix.org/zim/wikipedia/' + WIKI
        extras.validate(listing(wikipedia=one(good)))
        bad = [
            listing(wikipedia=one('http://mirror.download.kiwix.org/zim/wikipedia/' + WIKI)),
            listing(wikipedia=one('https://download.kiwix.org/zim/wikipedia/' + WIKI)),             # hands out mirrors on any host
            listing(wikipedia=one('https://evil.example/zim/wikipedia/' + WIKI)),
            listing(wikipedia=one('https://mirror.download.kiwix.org.evil.example/' + WIKI)),
            listing(wikipedia=one('https://user:pw@mirror.download.kiwix.org/' + WIKI)),
            listing(wikipedia=one('https://mirror.download.kiwix.org:8443/' + WIKI)),
            listing(wikipedia=one(good + '?x=1')),
            listing(wikipedia=one('https://mirror.download.kiwix.org/zim/wikipedia/wikipedia_en_all_nopic_2026-10.zim')),
            listing(wikipedia=one('https://mirror.download.kiwix.org/zim/../' + WIKI.replace('.zim', '.exe'))),
            listing(wikipedia=one('https://huggingface.co/x/' + WIKI)),                             # another kind's host
            listing(voice=one('https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small.bin')),   # too weak for Bulgarian
            listing(wikipedia=one(good, size=1000)),
            listing(wikipedia=one(good, digest='A' * 64)),
            listing(wikipedia=one(good, digest='abc')),
            listing(wikipedia={'files': [one(good)['files'][0]] * 2}),
            listing(program=one('https://svesht.bg/Svesht-Setup.exe')),                             # never a program
            listing(map=one('https://svesht.bg/map.zip')),
            listing(program={'soon': True, 'size': 5}),
            listing(map={'soon': True, 'size': 0}),
            {**listing(wikipedia=one(good)), 'version': 2},
            {**listing(wikipedia=one(good)), 'updated': 'today'},
            [], None, 'x',
        ]
        for raw in bad:
            with self.assertRaises(ValueError, msg=json.dumps(raw)[:200]):
                extras.validate(raw)

    def test_coming_item_has_a_size_and_no_file(self):
        m = extras.validate(listing(map={'soon': True, 'size': 480_000_000}))
        self.assertEqual(m['items']['map'], {'id': 'map', 'soon': True, 'size': 480_000_000, 'files': []})


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.data = Path(self.tmp.name) / 'data'
        (self.data / 'library-data').mkdir(parents=True)
        p = mock.patch.object(hear, '_paths', lambda: (False, Path(self.tmp.name), self.data))
        p.start()
        self.addCleanup(p.stop)
        extras._job.clear()
        extras._job['state'] = 'idle'


class Quiet(Base):
    def test_status_asks_nobody(self):
        with mock.patch.object(extras, '_download', side_effect=AssertionError('the network module was reached')):
            st = extras.status()
        self.assertTrue(st['first'])
        self.assertEqual(st['job'], {'state': 'idle'})
        self.assertEqual([i['id'] for i in st['items']], [i for i in extras.ORDER if i in extras.bundled()['items']])
        self.assertFalse(any(i['installed'] for i in st['items']))

    def test_first_start_is_once(self):
        self.assertTrue(extras.status()['first'])
        extras._mark_seen()
        self.assertFalse(extras.status()['first'])

    def test_what_is_here_is_not_offered(self):
        (self.data / 'library-data' / 'collections').mkdir()
        (self.data / 'library-data' / 'collections' / WIKI).write_bytes(b'ZIM\x04')
        rows = {i['id']: i for i in extras.status()['items']}
        self.assertTrue(rows['wikipedia']['installed'])

    def test_only_this_computer(self):
        sent = []
        h = mock.Mock(client_address=('192.168.1.20', 5000), send_json=lambda o, s=200: sent.append((o, s)))
        extras.handle(h, 'GET')
        self.assertEqual(sent, [({'error': 'not found'}, 404)])

    def test_nothing_known_to_start(self):
        self.assertFalse(extras.start(['program', '../x']))
        self.assertEqual(extras.status()['job']['state'], 'idle')


class Files(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    files, slow, seen = {}, False, []

    def log_message(self, *a):
        pass

    def do_GET(self):
        Files.seen.append(self.path)
        body = Files.files.get(self.path)
        if body is None:
            self.send_response(404)
            self.send_header('Content-Length', '0')
            self.end_headers()
            return
        start, rng = 0, self.headers.get('Range')
        if rng:
            start = int(rng.split('=')[1].split('-')[0])
            self.send_response(206)
            self.send_header('Content-Range', f'bytes {start}-{len(body) - 1}/{len(body)}')
        else:
            self.send_response(200)
        self.send_header('ETag', '"' + sha(body)[:16] + '"')
        self.send_header('Content-Length', str(len(body) - start))
        self.end_headers()
        try:
            for i in range(start, len(body), 32768):
                self.wfile.write(body[i:i + 32768])
                if Files.slow:
                    time.sleep(0.02)
        except OSError:
            pass


class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


@unittest.skipUnless(shutil.which('openssl'), 'needs openssl for the test server')
class Downloads(Base):
    @classmethod
    def setUpClass(cls):
        cls.certs = tempfile.TemporaryDirectory()
        key, crt = Path(cls.certs.name) / 'k.pem', Path(cls.certs.name) / 'c.pem'
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '1', '-subj', '/CN=localhost',
                        '-addext', 'subjectAltName=DNS:localhost', '-keyout', str(key), '-out', str(crt)], check=True, capture_output=True)
        cls.srv = Server(('127.0.0.1', 0), Files)
        sctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        sctx.load_cert_chain(str(crt), str(key))
        cls.srv.socket = sctx.wrap_socket(cls.srv.socket, server_side=True)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.base = f'https://localhost:{cls.srv.server_address[1]}'
        cls.ctx = ssl.create_default_context(cafile=str(crt))

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        cls.certs.cleanup()

    def setUp(self):
        super().setUp()
        Files.files, Files.slow, Files.seen = {}, False, []
        self.wiki = b'ZIM\x04' + bytes(range(256)) * 4000
        self.model = b'ggml' + b'\x01' * 300000
        small = {k: {**v, 'least': 100} for k, v in extras.KINDS.items()}
        for p in (mock.patch.object(extras, '_allowed', {'localhost'}), mock.patch.object(extras, '_context', self.ctx),
                  mock.patch.object(extras, 'KINDS', small), mock.patch.object(extras, 'REMOTE', self.base + '/extras-v1.json'),
                  mock.patch.object(extras, 'SPARE', 0), mock.patch.object(hear, 'MIN_SIZE', 100)):
            p.start()
            self.addCleanup(p.stop)
        self.put(wikipedia=(WIKI, self.wiki), voice=(MODEL, self.model))

    def put(self, updated='2026-12-22', digests=None, **items):
        """The bundled list names these files on the test server."""
        raw = {'version': 1, 'updated': updated, 'items': []}
        for kind, (name, body) in items.items():
            Files.files['/f/' + name] = body
            raw['items'].append({'id': kind, 'files': [{'url': f'{self.base}/f/{name}', 'size': len(body), 'sha256': (digests or {}).get(kind) or sha(body)}]})
        self.listed = self.data.parent / 'extras-v1.json'
        self.listed.write_text(json.dumps(raw), encoding='utf-8')
        p = mock.patch.object(extras, 'BUNDLED', self.listed)
        p.start()
        self.addCleanup(p.stop)
        return raw

    def wait(self, states=('done', 'failed', 'stopped'), seconds=20):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            job = extras.status()['job']
            if job['state'] in states:
                return job
            time.sleep(0.02)
        self.fail('the download did not end: ' + json.dumps(extras.status()['job']))

    def test_both_arrive_in_their_folders(self):
        self.assertTrue(extras.start(['voice', 'wikipedia', 'map']))
        self.assertFalse(extras.start(['voice']))                      # one download at a time
        job = self.wait()
        self.assertEqual(job['state'], 'done', job)
        self.assertEqual(job['done'], job['total'])
        self.assertEqual((self.data / 'library-data' / 'collections' / WIKI).read_bytes(), self.wiki)
        self.assertEqual((self.data / 'models' / MODEL).read_bytes(), self.model)
        self.assertFalse((self.data / extras.WORK).exists())
        st = extras.status()
        self.assertFalse(st['first'])
        self.assertTrue(all(i['installed'] for i in st['items'] if not i['soon']))
        self.assertEqual(Files.seen[0], '/extras-v1.json')              # the newer list is asked for once, first, and only now

    def test_a_newer_copy_replaces_the_older_wikipedia(self):
        folder = self.data / 'library-data' / 'collections'
        folder.mkdir()
        (self.data / extras.SEEN).write_text('{"seen": true}')
        newer = WIKI.replace('2026-10', '2027-01')
        self.put(wikipedia=(newer, self.wiki))
        extras.start(['wikipedia'])
        self.assertEqual(self.wait()['state'], 'done')
        self.assertEqual([p.name for p in folder.iterdir()], [newer])

    def test_the_site_s_newer_list_is_used_and_an_older_or_bad_one_is_not(self):
        own = extras.bundled()
        raw = self.put(wikipedia=(WIKI, self.wiki))
        Files.files['/extras-v1.json'] = json.dumps({**raw, 'updated': '2027-02-01'}).encode()
        self.assertEqual(extras.newest()['updated'], '2027-02-01')
        Files.files['/extras-v1.json'] = json.dumps({**raw, 'updated': '2025-01-01'}).encode()
        self.assertEqual(extras.newest()['updated'], own['updated'])
        bad = json.loads(json.dumps(raw))
        bad['updated'] = '2027-02-01'
        bad['items'][0]['files'][0]['url'] = 'https://evil.example/f/' + WIKI
        Files.files['/extras-v1.json'] = json.dumps(bad).encode()
        self.assertEqual(extras.newest()['updated'], own['updated'])
        Files.files['/extras-v1.json'] = b'<html>not found</html>'
        self.assertEqual(extras.newest()['updated'], own['updated'])

    def test_wrong_bytes_are_deleted_and_nothing_changes(self):
        self.put(digests={'wikipedia': '0' * 64}, wikipedia=(WIKI, self.wiki))
        extras.start(['wikipedia'])
        job = self.wait()
        self.assertEqual((job['state'], job['error']['code']), ('failed', 'checksum'))
        self.assertFalse((self.data / 'library-data' / 'collections').exists())
        self.assertEqual([p.name for p in (self.data / extras.WORK).rglob('*') if p.is_file()], [])
        self.assertFalse(extras._seen())   # the screen opens again at the next start

    def test_a_file_that_is_not_what_its_name_says_is_refused(self):
        page = b'<html>' + b'x' * 5000
        self.put(wikipedia=(WIKI, page))
        extras.start(['wikipedia'])
        job = self.wait()
        self.assertEqual((job['state'], job['error']['code']), ('failed', 'bad_file'))
        self.assertFalse((self.data / 'library-data' / 'collections' / WIKI).exists())

    def test_no_room_is_said_before_anything_is_fetched(self):
        usage = shutil.disk_usage(self.data)
        with mock.patch.object(extras.shutil, 'disk_usage', lambda p: usage._replace(free=1000)):
            extras.start(['wikipedia'])
            job = self.wait()
        self.assertEqual((job['state'], job['error']['code'], job['error']['free']), ('failed', 'no_space', 1000))
        self.assertEqual([p for p in Files.seen if p.startswith('/f/')], [])

    def test_pause_keeps_what_arrived_and_carries_on(self):
        Files.slow = True
        extras.start(['wikipedia'])
        end = time.monotonic() + 10
        while extras.status()['job'].get('done', 0) < 100000 and time.monotonic() < end:
            time.sleep(0.01)
        extras.stop()
        job = self.wait()
        self.assertEqual(job['state'], 'stopped', job)
        part = self.data / extras.WORK / 'wikipedia' / (WIKI + '.part')
        kept = part.stat().st_size
        self.assertTrue(0 < kept < len(self.wiki))
        Files.slow, Files.seen = False, []
        extras.start(['wikipedia'])
        self.assertEqual(self.wait()['state'], 'done')
        self.assertEqual((self.data / 'library-data' / 'collections' / WIKI).read_bytes(), self.wiki)


    def test_a_network_that_intercepts_the_connection_is_said_as_such(self):
        with mock.patch.object(extras, '_context', ssl.create_default_context()):   # does not know the test server's certificate
            extras.start(['wikipedia'])
            job = self.wait()
        self.assertEqual((job['state'], job['error']['code'], job['error'].get('intercepted')), ('failed', 'network', True), job)
        self.assertFalse((self.data / 'library-data' / 'collections').exists())

    # ---- the map: one zip in pieces (pack_map.py), opened and swapped in
    def built_map(self, where):
        geo = where / 'derived' / 'geo'
        geo.mkdir(parents=True)
        (geo / 'national.sqlite').write_bytes(b'SQLite format 3\x00' + os.urandom(300000))   # does not shrink: the zip is cut into several pieces
        (geo / 'places.sqlite').write_bytes(b'SQLite format 3\x00' + b'p' * 70000)
        (geo / 'map.sqlite').write_bytes(b'SQLite format 3\x00')
        (geo / 'national-status.json').write_text('{"state": "complete"}')
        (geo / 'socal-cells.json').write_text('[]')
        files = {p.relative_to(where).as_posix(): p.stat().st_size for p in sorted(geo.iterdir())}
        (where / 'map-set.json').write_text(json.dumps({'name': 'eu-bg', 'data_as_of': '2026-12-16', 'files': files, 'bytes': sum(files.values())}))
        return files

    def packed(self, piece=120000):
        import pack_map
        src, out = self.data.parent / 'built', self.data.parent / 'packed'
        files = self.built_map(src)
        with mock.patch.object(pack_map, 'BASE', self.base + '/f/'):
            entry = pack_map.pack(src, out, piece=piece, say=lambda *a: None)
        for f in entry['files']:
            name = f['url'].rsplit('/', 1)[-1]
            Files.files['/f/' + name] = (out / name).read_bytes()
        return src, files, entry

    def list_map(self, entry):
        self.listed = self.data.parent / 'extras-v1.json'
        self.listed.write_text(json.dumps({'version': 1, 'updated': '2026-12-22', 'items': [entry]}), encoding='utf-8')
        p = mock.patch.object(extras, 'BUNDLED', self.listed)
        p.start()
        self.addCleanup(p.stop)

    def test_the_map_arrives_in_pieces_and_is_swapped_in_whole(self):
        src, files, entry = self.packed()
        self.assertGreater(len(entry['files']), 1)
        self.list_map(entry)
        (self.data / 'derived' / 'geo' / 'tilecache').mkdir(parents=True)
        self.assertFalse(extras.installed('map'))
        extras.start(['map'])
        job = self.wait()
        self.assertEqual(job['state'], 'done', job)
        for n in files:
            self.assertEqual((self.data / n).read_bytes(), (src / n).read_bytes(), n)
        self.assertEqual((self.data / 'map-set.json').read_bytes(), (src / 'map-set.json').read_bytes())
        self.assertTrue(extras.installed('map'))
        self.assertFalse((self.data / extras.WORK).exists())
        self.assertFalse((self.data / 'derived' / 'geo' / 'tilecache').exists())

    def bad_zip(self, members, installed_size=10 ** 6):
        import io
        import zipfile
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as z:
            for name, body in members:
                z.writestr(name, body)
        name = 'svesht-map-bg-2026-12-16.zip.01'
        Files.files['/f/' + name] = buf.getvalue()
        self.list_map({'id': 'map', 'installed_size': installed_size,
                       'files': [{'url': f'{self.base}/f/{name}', 'size': len(buf.getvalue()), 'sha256': sha(buf.getvalue())}]})
        extras.start(['map'])
        job = self.wait()
        self.assertEqual((job['state'], job['error']['code']), ('failed', 'bad_file'), job)
        self.assertEqual([p.as_posix() for p in self.data.rglob('*') if p.is_file()], [])

    def test_a_map_zip_with_anything_else_in_it_is_refused_whole(self):
        ok = [('derived/geo/national.sqlite', b'x' * 100), ('map-set.json', b'{}')]
        self.bad_zip(ok + [('library-data/catalog.json', b'{}')])

    def test_a_map_zip_that_climbs_out_is_refused(self):
        self.bad_zip([('derived/geo/national.sqlite', b'x'), ('map-set.json', b'{}'), ('../../evil.py', b'x')])

    def test_a_map_zip_larger_than_the_list_says_is_refused(self):
        self.bad_zip([('derived/geo/national.sqlite', b'\0' * 500000), ('map-set.json', b'{}')], installed_size=1000)

    def test_a_map_zip_without_the_map_is_refused(self):
        self.bad_zip([('map-set.json', b'{}')])

    def test_not_a_zip_is_refused(self):
        name = 'svesht-map-bg-2026-12-16.zip.01'
        Files.files['/f/' + name] = b'<html>' * 100
        self.list_map({'id': 'map', 'installed_size': 1000, 'files': [{'url': f'{self.base}/f/{name}', 'size': 600, 'sha256': sha(b'<html>' * 100)}]})
        extras.start(['map'])
        self.assertEqual(self.wait()['error']['code'], 'bad_file')

    # ---- videos (videos.py, pack_videos.py)
    MP4 = b'\x00\x00\x00\x18ftypmp42' + b'v' * 5000
    JPG = b'\xff\xd8\xff\xe0' + b'j' * 300

    def films(self, status='approved', still=True):
        """A register of two films, their files, and a source register that says `status` for both."""
        src = self.data.parent / 'films'
        src.mkdir()
        reg = [{'id': i, 'title': t, 'publisher': 'Автор', 'source_url': 'https://example.bg/' + i, 'license': 'CC BY',
                'license_url': 'https://example.bg/' + i, 'category': 'first-aid', 'duration': 60} for i, t in (('film-a', 'Първи'), ('film-b', 'Втори'))]
        (src / 'videos.json').write_text(json.dumps(reg), encoding='utf-8')
        (src / 'sources.csv').write_text('id,status\n' + ''.join(f'{r["id"]},{status}\n' for r in reg), encoding='utf-8')
        for r in reg:
            (src / (r['id'] + '.mp4')).write_bytes(self.MP4 + r['id'].encode())
        if still:
            (src / 'film-a.jpg').write_bytes(self.JPG)
        return src

    def packed_films(self, src):
        import pack_videos
        out = self.data.parent / 'packed-films'
        with mock.patch.object(pack_videos, 'BASE', self.base + '/f/'):
            entry = pack_videos.pack(src, out, register=src / 'videos.json', sources=src / 'sources.csv', date='2026-12-24', say=lambda *a: None)
        for f in entry['files']:
            name = f['url'].rsplit('/', 1)[-1]
            Files.files['/f/' + name] = (out / name).read_bytes()
        return entry

    def guides(self):
        cat = [{'id': 'g1', 'path': 'documents/svesht/a/01.html', 'title': 'Наръчник', 'kind': 'html', 'category': 'first-aid', 'collection': 'Свещ'}]
        (self.data / 'library-data' / 'catalog.json').write_text(json.dumps(cat), encoding='utf-8')
        return cat

    def test_films_arrive_and_join_the_catalogue_with_their_licence(self):
        import videos
        cat = self.guides()
        self.list_map(self.packed_films(self.films()))
        self.assertFalse(extras.installed('videos'))
        extras.start(['videos'])
        job = self.wait()
        self.assertEqual(job['state'], 'done', job)
        lib = self.data / 'library-data'
        self.assertEqual((lib / 'videos/svesht/film-a.mp4').read_bytes(), self.MP4 + b'film-a')
        now = json.loads((lib / 'catalog.json').read_text(encoding='utf-8'))
        self.assertIn(cat[0], now)                                       # the guides' records are as they were
        vids = [r for r in now if r['kind'] == 'video']
        self.assertEqual(sorted(r['title'] for r in vids), ['Втори', 'Първи'])
        for r in vids:
            self.assertTrue(r['license'] and r['license_url'] and r['source_url'] and r['publisher'] and r['id'] and r['bytes'])
            self.assertIn('Лиценз: CC BY', r['notes'])
            self.assertIn(r['source_url'], r['notes'])
        self.assertEqual([r['thumbnail_path'] for r in now if r['kind'] == 'metadata'], ['metadata/videos/svesht/film-a.jpg'])
        self.assertTrue(extras.installed('videos'))
        self.assertFalse((self.data / extras.WORK).exists())
        self.assertEqual(videos.merge(lib), 2)                           # again (a refreshed seed): still two, none twice
        self.assertEqual(len(json.loads((lib / 'catalog.json').read_text(encoding='utf-8'))), len(now))

    def test_a_film_brings_its_text_and_one_without_a_file_waits(self):
        import videos
        self.guides()
        src = self.films()
        (src / 'film-a.vtt').write_text('WEBVTT\n\n00:00:00.000 --> 00:00:04.000\nПокрийте главата.\n', encoding='utf-8')
        (src / 'film-b.mp4').unlink()                                    # its file has not arrived: packed without it
        self.list_map(self.packed_films(src))
        extras.start(['videos'])
        self.assertEqual(self.wait()['state'], 'done')
        lib = self.data / 'library-data'
        now = json.loads((lib / 'catalog.json').read_text(encoding='utf-8'))
        self.assertEqual([r['title'] for r in now if r['kind'] == 'video'], ['Първи'])
        text = [r for r in now if r['kind'] == 'transcript']
        self.assertEqual([(r['vtt_path'], r['video_path']) for r in text], [('transcripts/svesht/film-a.vtt', 'videos/svesht/film-a.mp4')])
        self.assertTrue((lib / 'transcripts/svesht/film-a.vtt').read_text(encoding='utf-8').startswith('WEBVTT'))
        self.assertFalse(videos.allowed('transcripts/svesht/film-a.txt'))

    def test_a_film_that_is_not_approved_is_never_packed(self):
        for status in ('candidate', 'asked', ''):
            src = self.films(status)
            with self.assertRaises(SystemExit):
                self.packed_films(src)
            shutil.rmtree(src)

    def bad_films(self, members):
        import io
        import zipfile
        self.guides()
        before = (self.data / 'library-data' / 'catalog.json').read_bytes()
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as z:
            for name, body in members:
                z.writestr(name, body if isinstance(body, bytes) else json.dumps(body))
        name = 'svesht-videos-bg-2026-12-24.zip.01'
        Files.files['/f/' + name] = buf.getvalue()
        self.list_map({'id': 'videos', 'installed_size': 10 ** 6, 'files': [{'url': f'{self.base}/f/{name}', 'size': len(buf.getvalue()), 'sha256': sha(buf.getvalue())}]})
        extras.start(['videos'])
        job = self.wait()
        self.assertEqual((job['state'], job['error']['code']), ('failed', 'bad_file'), job)
        self.assertEqual((self.data / 'library-data' / 'catalog.json').read_bytes(), before)
        self.assertEqual([p.name for p in self.data.rglob('*') if p.is_file()], ['catalog.json'])

    def test_a_video_zip_is_refused_whole(self):
        film = 'videos/svesht/a.mp4'
        rec = {'path': film, 'kind': 'video', 'title': 'А', 'publisher': 'П', 'source_url': 'https://example.bg/a', 'license': 'CC BY', 'license_url': 'https://example.bg/a'}
        m = 'manifests/svesht-videos.json'
        for members in (
                [(film, self.MP4), (m, [{k: v for k, v in rec.items() if k != 'license'}])],          # no licence
                [(film, self.MP4), (m, [{**rec, 'source_url': 'http://example.bg/a'}])],
                [(film, self.MP4), (m, [rec]), ('videos/svesht/b.mp4', self.MP4)],                     # a film no record names
                [(film, self.MP4), (m, [rec]), ('catalog.json', b'[]')],                               # anything else
                [(film, self.MP4), (m, [rec]), ('videos/svesht/../../evil.py', b'x')],
                [(film, self.MP4), (m, [rec]), ('documents/svesht/a/01.html', b'<p>')],
                [(film, b'MZ' + b'x' * 500), (m, [{**rec}])],                                          # not a film
                [(film, self.MP4), (m, [{**rec, 'id': 'g1'}])],                                        # a record may not choose its own id
                [(film, self.MP4)],                                                                    # no record list
                [(film, self.MP4), (m, [{**rec, 'kind': 'html'}])]):
            with self.subTest(str([n for n, _ in members])):
                extras._job.clear()
                extras._job['state'] = 'idle'
                self.bad_films(members)


class MapLists(unittest.TestCase):
    def piece(self, n, stem='svesht-map-bg-2026-12-16'):
        return {'url': f'https://downloads.svesht.bg/map/{stem}.zip.{n:02d}', 'size': 1000, 'sha256': 'a' * 64}

    def test_pieces_are_of_one_zip_and_in_order(self):
        ok = extras.validate(listing(map={'installed_size': 5000, 'files': [self.piece(1), self.piece(2)]}))
        self.assertEqual(ok['items']['map']['size'], 2000)
        for files, room in (([self.piece(2)], 5000), ([self.piece(1), self.piece(3)], 5000), ([self.piece(1), self.piece(2, 'svesht-map-bg-2027-01-01')], 5000),
                            ([self.piece(1)], None), ([self.piece(1)], 0), ([self.piece(n) for n in range(1, 11)], 5000),
                            ([{**self.piece(1), 'url': 'https://svesht.bg/map/svesht-map-bg-2026-12-16.zip.01'}], 5000)):
            with self.assertRaises(ValueError, msg=str(files)[:120]):
                extras.validate(listing(map={'installed_size': room, 'files': files}))


if __name__ == '__main__':
    unittest.main()
