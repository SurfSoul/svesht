"""python3 -m unittest svesht/site/test_build_site.py"""
import hashlib
import html
import re
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILD = [sys.executable, str(HERE / "build_site.py")]


def build(out, *more):
    return subprocess.run(BUILD + ["--out", str(out), *more], capture_output=True, text=True)


class Preview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name)
        run = build(cls.out)
        assert run.returncode == 0, run.stderr
        cls.zip = next((cls.out / "online").glob("svesht-*.zip"))
        cls.pages = sorted((cls.out / "online").rglob("*.html"))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_only_112(self):
        for page in self.pages:
            seen = re.sub(r"<[^>]+>", " ", page.read_text(encoding="utf-8"))
            seen = re.sub(r"\b[0-9a-f]{64}\b", " ", seen)   # the zip's checksum, which can hold „a911f“ by chance
            self.assertNotRegex(seen, r"(?<!\d)9-?1-?1(?!\d)", page.name)
        self.assertIn("112", (self.out / "online" / "index.html").read_text(encoding="utf-8"))

    def test_nothing_loads_from_the_network(self):
        for path in list(self.pages) + sorted((self.out / "online").rglob("*.css")) + sorted((self.out / "online").rglob("*.js")):
            text = path.read_text(encoding="utf-8")
            self.assertNotRegex(text, r'<(?:link|script|img|source|iframe)\b[^>]*\b(?:src|href)="(?:https?:)?//', path.name)
            self.assertNotRegex(text, r"url\(\s*[\"']?(?:https?:)?//", path.name)
            self.assertNotRegex(text, r"\b(fetch|XMLHttpRequest|sendBeacon|WebSocket)\b", path.name)

    def test_every_guide_starts_with_the_notice_and_ends_with_its_sources(self):
        guides = [p for p in self.pages if p.parent.name == "biblioteka" and p.name != "index.html"]
        self.assertTrue(guides)
        for page in guides:
            text = page.read_text(encoding="utf-8")
            article = text[text.index('<article class="doc">'):]
            self.assertRegex(article, r"(?s)^<article class=\"doc\">\s*<h1>[^<]+</h1>\s*<blockquote><p><strong>Не е проверен от специалист\.</strong>", page.name)
            self.assertIn("Числата и мерките за безопасност са проверени спрямо български източници:", article, page.name)
            self.assertIn("обадете на 112", article, page.name)

    def test_preview_says_so_on_every_page(self):
        for page in self.pages:
            self.assertIn("Предварителна версия за преглед", page.read_text(encoding="utf-8"), page.name)

    def test_every_local_link_leads_somewhere(self):
        for root in (self.out / "online", next((self.out / "offline").iterdir())):
            for page in sorted(root.rglob("*.html")):
                for target in re.findall(r'(?:href|src)="([^"#:]+)(?:#[^"]*)?"', page.read_text(encoding="utf-8")):
                    self.assertTrue((page.parent / target).exists(), f"{page.relative_to(root)} -> {target}")

    def test_zip_is_the_offline_copy_with_its_checksum_and_no_download_button(self):
        with zipfile.ZipFile(self.zip) as z:
            names = z.namelist()
            top = self.zip.stem
            self.assertTrue(all(n.startswith(top + "/") for n in names))
            for needed in ("index.html", "PROCHETI.txt", "LICENSE.txt", "biblioteka/index.html", "assets/search-index.js",
                           "assets/fonts/Unbounded-OFL.txt", "assets/fonts/GolosText-OFL.txt"):
                self.assertIn(f"{top}/{needed}", names)
            self.assertFalse(re.search(r'href="[^"]*\.zip"', z.read(f"{top}/index.html").decode("utf-8")), "the offline copy offers a download")
        digest = hashlib.sha256(self.zip.read_bytes()).hexdigest()
        self.assertEqual((self.out / "online" / "SHA256SUMS.txt").read_text(), f"{digest}  {self.zip.name}\n")

    def test_a_guide_without_an_official_source_says_so(self):
        """D24: claims with status unofficial are named as trade and specialist sites, never as checked against institutions."""
        with zipfile.ZipFile(self.zip) as z:
            top = self.zip.stem
            solar = z.read(f"{top}/biblioteka/own-solar-power.html").decode("utf-8")
            water = z.read(f"{top}/biblioteka/own-drinking-water.html").decode("utf-8")
        self.assertIn("не намерихме официален източник. Използвахме текстове на търговци", solar)
        self.assertNotIn("проверени спрямо български източници", solar)
        self.assertIn("проверени спрямо български източници", water)
        self.assertNotIn("текстове на търговци", water)

    def test_the_site_shows_the_zip_checksum_and_the_copy_does_not_vouch_for_itself(self):
        digest = hashlib.sha256(self.zip.read_bytes()).hexdigest()
        self.assertIn(digest, (self.out / "online" / "proverka.html").read_text(encoding="utf-8"))
        with zipfile.ZipFile(self.zip) as z:
            inside = z.read(f"{self.zip.stem}/proverka.html").decode("utf-8")
        self.assertNotRegex(inside, r"\b[0-9a-f]{64}\b")
        self.assertIn("Всеки може да промени копие", inside)

    def test_same_sources_same_zip(self):
        with tempfile.TemporaryDirectory() as again:
            self.assertEqual(build(again).returncode, 0)
            self.assertEqual(self.zip.read_bytes(), next((Path(again) / "online").glob("svesht-*.zip")).read_bytes())

    def test_every_guide_stands_in_one_topic_on_the_library_page(self):
        """groups.json: the home page names the topics, the library page shelves every guide under exactly one."""
        online = self.out / "online"
        home = (online / "index.html").read_text(encoding="utf-8")
        library = (online / "biblioteka" / "index.html").read_text(encoding="utf-8")
        shelves = re.findall(r'<section class="shelf" id="([a-z]+)">', library)
        self.assertTrue(shelves)
        for shelf in shelves:
            self.assertIn(f'href="biblioteka/index.html#{shelf}"', home)
        guides = {p.stem for p in (online / "biblioteka").glob("own-*.html")}
        for gid in guides:
            self.assertEqual(library.count(f'href="{gid}.html"'), 1, gid)

    def test_films_are_plain_links_out_and_the_page_says_so(self):
        """films.json: the website links to institutions' films on YouTube and embeds nothing; the page names each
        publisher and says the films need the Internet and are not Свещ's. The offline copy has no such page."""
        import json
        films = [f for t in json.loads((HERE / "films.json").read_text(encoding="utf-8")) for f in t["films"]]
        text = (self.out / "online" / "filmi.html").read_text(encoding="utf-8")
        self.assertEqual(sorted(re.findall(r'href="(https?://[^"]*youtu[^"]*)"', text)),
                         sorted(f"https://www.youtube.com/watch?v={f['id']}" for f in films))
        self.assertNotRegex(text, r"<(iframe|video|embed|object)\b|ytimg|youtube-nocookie|/embed/")
        for needed in ("искат интернет", "Филмите не са на Свещ", "112"):
            self.assertIn(needed, text)
        for f in films:
            self.assertIn(html.escape(f["publisher"]), text)
        self.assertIn('href="filmi.html"', (self.out / "online" / "index.html").read_text(encoding="utf-8"))
        with zipfile.ZipFile(self.zip) as z:
            self.assertFalse([n for n in z.namelist() if n.endswith("filmi.html")])
            self.assertNotIn("filmi.html", z.read(f"{self.zip.stem}/index.html").decode("utf-8"))

    def test_steps_and_questions_say_what_each_copy_is(self):
        """With a `windows` entry the website explains both downloads; the offline copy speaks of itself alone. Neither
        promises an AI model: this version has none, and the page says so."""
        import json
        cfg = json.loads((HERE / "site.json").read_text(encoding="utf-8"))
        home = (self.out / "online" / "index.html").read_text(encoding="utf-8")
        with zipfile.ZipFile(self.zip) as z:
            copy = z.read(f"{self.zip.stem}/index.html").decode("utf-8")
        for text in (home, copy):
            self.assertIn("Използва ли Свещ изкуствен интелект?", text)
            self.assertNotRegex(text, r"(?i)gemma|bggpt")
            self.assertNotRegex(text, r"\$[a-z_]+\b")
        self.assertNotIn("Каква е разликата между приложението", copy)
        self.assertNotIn("страницата „Добавки“", copy[copy.index('id="kak"'):copy.index('id="novo"')])
        if cfg.get("windows"):
            how = home[home.index('id="kak"'):home.index('id="novo"')]
            for needed in ("приложението", "„Без инсталиране“", "страницата „Добавки“", "Каква е разликата между приложението"):
                self.assertIn(needed, how)

    def test_the_app_is_offered_only_as_site_json_says(self):
        """No `windows` entry in site.json: the app is announced and no installer is linked. With one: the home page links
        that address alone, the checksum and the signer are on the verify page, and the offline copy has no button."""
        import json
        cfg = json.loads((HERE / "site.json").read_text(encoding="utf-8"))
        home = (self.out / "online" / "index.html").read_text(encoding="utf-8")
        verify = (self.out / "online" / "proverka.html").read_text(encoding="utf-8")
        with zipfile.ZipFile(self.zip) as z:
            copy = z.read(f"{self.zip.stem}/index.html").decode("utf-8")
        self.assertNotRegex(home + copy, r'href="[^"]*\.(dmg|deb)"')   # no Mac or Linux package yet
        self.assertNotRegex(copy, r'href="[^"]*\.exe"')
        win = cfg.get("windows")
        if not win:
            self.assertIn("Очаквайте", home)
            self.assertIn("Приложението още не е пуснато", home)
            self.assertNotRegex(home, r'href="[^"]*\.exe"')
            return
        self.assertEqual(set(re.findall(r'href="([^"]*\.exe)"', home)), {win["url"]})
        # the top of the page offers Windows, shows the Mac as coming and not as a link, and keeps the other two ways in
        top = home[:home.index('class="stripes"')]
        self.assertIn(win["url"], top)
        self.assertRegex(top, r'<span class="btn os wait" aria-disabled="true">.*?За Mac: очаквайте скоро')
        self.assertNotRegex(home, r'<a\b[^>]*>(?:(?!</a>).)*За Mac')
        self.assertIn('href="#vklyuchete"', top)
        self.assertIn(f'href="{self.zip.name}"', top)
        self.assertIn('href="biblioteka/index.html"', top)
        self.assertTrue(win["url"].startswith(cfg["source_url"] + "/releases/download/"))
        self.assertNotIn("Приложението още не е пуснато", home)
        self.assertIn(win["sha256"], verify)
        self.assertIn(win["signer"], verify)
        self.assertIn(win["signer"], home)
        self.assertIn("svesht.bg", copy)

    def test_an_installer_from_elsewhere_is_refused(self):
        """Only the project's own release page: site.json cannot point the button at another address or a mismatched file."""
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import build_site; "
                "build_site.load_windows({'source_url': 'https://github.com/SurfSoul/svesht', 'windows': {'version': '0.1.0', "
                "'file': 'Svesht-0.1.0-Setup.exe', 'size': 1, 'sha256': '0' * 64, 'signer': 'x', 'url': sys.argv[2]}})")
        good = "https://github.com/SurfSoul/svesht/releases/download/v0.1.0/Svesht-0.1.0-Setup.exe"
        self.assertEqual(subprocess.run([sys.executable, "-c", code, str(HERE), good]).returncode, 0)
        for bad in ("https://example.org/Svesht-0.1.0-Setup.exe", good.replace("v0.1.0", "v0.2.0"), good.replace("SurfSoul", "someone")):
            run = subprocess.run([sys.executable, "-c", code, str(HERE), bad], capture_output=True, text=True)
            self.assertIn("windows.url", run.stderr, bad)

    def test_poster_ships_unchanged(self):
        src = HERE / "src" / "img" / "retro-poster.jpg"
        self.assertEqual((self.out / "online" / "assets" / "img" / "retro-poster.jpg").read_bytes(), src.read_bytes())


class Release(unittest.TestCase):
    def test_a_release_holds_only_cleared_guides(self):
        """public-guides.txt decides; while it is empty, a release refuses to build rather than ship unreviewed guides."""
        cleared = [l for l in (HERE / "public-guides.txt").read_text(encoding="utf-8").split() if l and not l.startswith("#")
                   and re.fullmatch(r"[a-z0-9-]+", l)]
        with tempfile.TemporaryDirectory() as out:
            run = build(out, "--public")
            if not cleared:
                self.assertNotEqual(run.returncode, 0)
                self.assertIn("public-guides.txt", run.stderr)
                return
            shown = {p.stem for p in (Path(out) / "online" / "biblioteka").glob("own-*.html")}
            self.assertTrue(run.returncode != 0 or shown <= set(cleared))

    def test_a_download_only_guide_is_whole_in_the_zip_and_only_named_on_the_website(self):
        """download-guides.txt (D22): the website names the guide and points at the download; it has no page and no search text."""
        held = [l for l in (HERE / "download-guides.txt").read_text(encoding="utf-8").split() if re.fullmatch(r"own-[a-z0-9-]+", l)]
        if not held:
            return
        with tempfile.TemporaryDirectory() as out:
            run = build(out, "--public")
            self.assertEqual(run.returncode, 0, run.stderr)
            online = Path(out) / "online"
            library = (online / "biblioteka" / "index.html").read_text(encoding="utf-8")
            search = (online / "assets" / "search-index.js").read_text(encoding="utf-8")
            self.assertIn("Пълният текст е в Свещ за изтегляне.", library)
            self.assertRegex(library, r'<li class="held"><a href="\.\./svesht-[0-9.]+\.zip" download>')   # to the package, not the home page
            with zipfile.ZipFile(next(online.glob("svesht-*.zip"))) as z:
                names = z.namelist()
                for gid in held:
                    self.assertFalse((online / "biblioteka" / f"{gid}.html").exists(), gid)
                    self.assertNotIn(f"{gid}.html", library)
                    self.assertNotIn(f"{gid}.html", search)
                    self.assertTrue(any(n.endswith(f"biblioteka/{gid}.html") for n in names), gid)


if __name__ == "__main__":
    unittest.main()


class Check(unittest.TestCase):
    """The 911 scan reads what a person sees; the package's checksum is not a phone number."""
    def scan(self, body):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "p.html").write_text(f"<html><body>{body}</body></html>", encoding="utf-8")
            code = "import sys; sys.path.insert(0, sys.argv[1]); import build_site; build_site.check(__import__('pathlib').Path(sys.argv[2]), False)"
            return subprocess.run([sys.executable, "-c", code, str(HERE), tmp], capture_output=True, text=True)

    def test_a_checksum_with_911_between_letters_does_not_stop_the_build(self):
        run = self.scan("<code>" + "a911f" + "0" * 59 + "</code> Обадете се на 112.")
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_a_shown_911_still_stops_the_build(self):
        self.assertIn("911", self.scan("Обадете се на 911.").stderr)
        self.assertIn("911", self.scan("<code>" + "0" * 64 + "</code> Обадете се на 9-1-1.").stderr)
