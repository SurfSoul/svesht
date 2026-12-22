"""Spoken questions (hear.py, add_voice.py): which program and model are used, what is refused, and that the sound is not kept.
The recogniser here is a stand-in script; no real model is needed. Any Python 3."""
import base64
import math
import os
import stat
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import add_voice  # noqa: E402
import hear  # noqa: E402

FAKE = '''#!{py}
import sys, wave
a = sys.argv[1:]
w = wave.open(a[a.index('-f') + 1], 'rb')
open({log!r}, 'w').write(' '.join(a) + ' | %d %d %d' % (w.getframerate(), w.getnchannels(), w.getsampwidth()))
sys.stdout.write(' [BLANK_AUDIO]\\n Имам  температура 38,5 градуса.\\n')
'''


def tone(seconds, level=8000):
    return b''.join(struct.pack('<h', int(level * math.sin(i / 8))) for i in range(int(hear.RATE * seconds)))


class Hear(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        (self.dir / 'models').mkdir()
        self.log = self.dir / 'ran.txt'
        self.runner = self.dir / 'runner'
        self.runner.write_text(FAKE.format(py=sys.executable, log=str(self.log)), encoding='utf-8')
        self.runner.chmod(self.runner.stat().st_mode | stat.S_IEXEC)
        p = mock.patch.object(hear, '_paths', return_value=(False, self.dir, self.dir))
        p.start()
        self.addCleanup(p.stop)
        e = mock.patch.dict(os.environ, {'SVESHT_HEAR_RUNNER': str(self.runner)})
        e.start()
        self.addCleanup(e.stop)
        z = mock.patch.object(hear, 'MIN_SIZE', 4)
        z.start()
        self.addCleanup(z.stop)
        hear._parts.clear()

    def model(self, name='ggml-large-v3-turbo-q5_0.bin'):
        (self.dir / 'models' / name).write_bytes(b'lmgg')
        return self.dir / 'models' / name

    def test_not_ready_without_a_model_or_a_runner(self):
        st = hear.status()
        self.assertEqual((st['ready'], st['runner'], st['model']), (False, True, None))
        self.assertEqual((st['want'], st['folder']), ('ggml-large-v3-turbo-q5_0.bin', str(self.dir / 'models')))
        self.model()
        self.assertTrue(hear.status()['ready'])
        os.environ['SVESHT_HEAR_RUNNER'] = str(self.dir / 'missing')
        st = hear.status()
        self.assertEqual((st['ready'], st['runner'], st['model']), (False, False, 'ggml-large-v3-turbo-q5_0.bin'))

    def test_a_cut_short_or_wrong_file_is_not_a_model(self):
        (self.dir / 'models' / 'ggml-large-v3-turbo-q5_0.bin').write_bytes(b'<html>not a model</html>')
        self.assertIsNone(hear.model())
        with mock.patch.object(hear, 'MIN_SIZE', 1000):
            self.model()
            self.assertIsNone(hear.model())

    def test_small_models_are_not_used(self):
        for name in ('ggml-small.bin', 'ggml-base.bin', 'ggml-tiny-q5_1.bin', 'model.bin', 'ggml-large-v3.txt'):
            self.model(name)
        self.assertIsNone(hear.model())
        self.model('ggml-medium.bin')
        self.assertEqual(hear.model().name, 'ggml-medium.bin')
        self.model('ggml-large-v3-turbo-q5_0.bin')
        self.assertEqual(hear.model().name, 'ggml-large-v3-turbo-q5_0.bin')

    def test_the_packaged_app_runs_only_its_own_program(self):
        with mock.patch.object(hear, '_paths', return_value=(True, self.dir, self.dir)):
            self.assertIsNone(hear.runner())          # not the one named in the environment, not one on PATH
            (self.dir / 'voice').mkdir()
            own = self.dir / 'voice' / ('svesht-hear.exe' if os.name == 'nt' else 'svesht-hear')
            own.write_bytes(b'')
            self.assertEqual(hear.runner(), own)

    @unittest.skipIf(os.name == 'nt', 'the stand-in recogniser is a script')
    def test_speech_becomes_text_and_the_sound_is_not_kept(self):
        m = self.model()
        before = set(os.listdir(tempfile.gettempdir()))
        pcm = tone(1.0)
        half = len(pcm) // 2
        self.assertEqual(hear.take({'id': 'abcdef123456', 'data': base64.b64encode(pcm[:half]).decode()}), ({'ok': True}, 200))
        out, code = hear.take({'id': 'abcdef123456', 'data': base64.b64encode(pcm[half:]).decode(), 'last': True})
        self.assertEqual((out, code), ({'text': 'Имам температура 38,5 градуса.'}, 200))   # the number as the recogniser gave it
        ran = self.log.read_text()
        self.assertIn(f'-m {m} -l bg -nt -np -sns -f ', ran)
        hear.take({'id': 'abcdef123457', 'data': base64.b64encode(pcm).decode(), 'last': True}, lambda: ['Наводнение: Преди', 'Наводнение: След', 'Земетресение'])
        self.assertIn('-sns --prompt Въпрос към Свещ. Теми: Наводнение, Земетресение. -f ', self.log.read_text())
        self.assertEqual(hear.take({'id': 'abcdef123458', 'data': base64.b64encode(pcm).decode(), 'last': True}, lambda: 1 / 0)[1], 200)   # a failing hint is no failure
        self.assertTrue(ran.endswith('| 16000 1 2'))
        self.assertEqual(set(os.listdir(tempfile.gettempdir())), before)
        self.assertEqual(hear._parts, {})

    def test_silence_and_a_click_give_no_text(self):
        self.model()
        self.assertEqual(hear.recognise(bytes(hear.RATE * 2 * 2)), {'quiet': True})
        self.assertEqual(hear.recognise(tone(2.0, level=40)), {'quiet': True})
        self.assertEqual(hear.recognise(tone(0.1)), {'quiet': True})
        self.assertFalse(self.log.exists())           # the recogniser was never started

    def test_refusals(self):
        self.model()
        self.assertEqual(hear.take({'id': '../x', 'data': ''})[1], 400)
        self.assertEqual(hear.take({'id': 'abcdef123456', 'data': '***'})[1], 400)
        big = base64.b64encode(bytes(hear.MAX_BYTES // 2 + 2)).decode()
        self.assertEqual(hear.take({'id': 'abcdef123456', 'data': big})[1], 200)
        self.assertEqual(hear.take({'id': 'abcdef123456', 'data': big})[1], 413)
        self.assertEqual(hear._parts, {})
        for rid in ('aaaaaaaa1', 'aaaaaaaa2'):
            self.assertEqual(hear.take({'id': rid, 'data': ''})[1], 200)
        self.assertEqual(hear.take({'id': 'aaaaaaaa3', 'data': ''})[1], 429)

    def test_hint_is_the_guides_names_and_stays_short(self):
        self.assertEqual(hear.hint([]), '')
        self.assertEqual(hear.hint(['Питейна вода при бедствие: Преваряване', 'Питейна вода при бедствие', 'Горещини: Деца']),
                         'Въпрос към Свещ. Теми: Горещини, Питейна вода при бедствие.')
        long = hear.hint([f'Наръчник номер {i} за нещо важно' for i in range(100)])
        self.assertLessEqual(len(long), hear.HINT_CHARS)
        self.assertTrue(long.endswith('.'))

    def test_clean(self):
        self.assertEqual(hear.clean(' [BLANK_AUDIO]\n (музика) Колко  вода ♪ на ден?\n'), 'Колко вода на ден?')
        self.assertEqual(hear.clean('[BLANK_AUDIO]'), '')

    def test_open_shows_only_the_models_folder_and_only_from_this_computer(self):
        import io
        class H:
            def __init__(self, body, addr='127.0.0.1'):
                self.client_address = (addr, 1); self.headers = {'Content-Length': str(len(body))}; self.rfile = io.BytesIO(body); self.sent = None
            def send_json(self, obj, code=200):
                self.sent = (code, obj)
        with tempfile.TemporaryDirectory() as t:
            data = Path(t)
            with mock.patch.object(hear, '_paths', lambda: (True, data, data)), mock.patch.object(hear.sys, 'platform', 'darwin'), \
                    mock.patch.object(hear.subprocess, 'Popen') as run:
                h = H(b'{"open": true, "path": "/etc"}')
                hear.handle(h, 'POST')
                self.assertEqual(h.sent, (200, {'ok': True}))
                self.assertEqual(run.call_args[0][0], ['/usr/bin/open', str(hear.folder())])   # the folder is the engine's, whatever the page sends
                self.assertTrue(hear.folder().is_dir())
                run.reset_mock()
                far = H(b'{"open": true}', '192.168.1.7')
                hear.handle(far, 'POST')
                self.assertEqual(far.sent[0], 404)
                run.assert_not_called()


class AddVoice(unittest.TestCase):
    def test_check_and_copy(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            (t / 'data' / 'library-data').mkdir(parents=True)
            good = t / 'ggml-large-v3-turbo-q5_0.bin'
            good.write_bytes(b'lmgg' + bytes(100))
            small = t / 'ggml-small.bin'
            small.write_bytes(b'lmgg')
            other = t / 'ggml-large-v3.bin'
            other.write_bytes(b'<htm')
            self.assertIn('not a medium or large', add_voice.check(small))
            self.assertIn('not a whisper.cpp model', add_voice.check(other))
            self.assertIn('too small', add_voice.check(good))
            with mock.patch.object(hear, 'MIN_SIZE', 50), mock.patch('builtins.print'):
                self.assertEqual(add_voice.main([str(good), '--data', str(t / 'data'), '--sha256', '0' * 64]), 1)
                self.assertFalse((t / 'data' / 'models').exists())
                self.assertEqual(add_voice.main([str(good), '--data', str(t / 'data')]), 0)
            self.assertEqual((t / 'data' / 'models' / good.name).read_bytes(), good.read_bytes())


if __name__ == '__main__':
    unittest.main()
