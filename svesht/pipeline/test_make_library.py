"""Tests for make_library.py. Run from the repo root: python3 -m unittest svesht/pipeline/test_make_library.py"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
HEADER = ("id,title,title_bg,publisher,url,language,topic,license,license_url,translation_allowed,redistribution_allowed,"
          "conditions,status,checked_on,checked_by,notes\n")
TRANSLATED = """---
source_id: test-guide
source_url: https://example.org/guide
license: test
translated_on: 2026-12-16
model: test
reviewed_by:
---

> **Машинен превод.**

# Ръководство

Обадете се на {number} при спешен случай.

## Втори раздел

- **Стъпка.** Направете това.
  - Първо това.
  - После онова.
"""
OWN = """---
source_id: own-test
written_on: 2026-12-16
written_by: test
reviewed_by:
---

# Вода за пиене

## Колко вода

Пазете поне 2 литра вода на ден за всеки човек.
"""
CLAIMS = ("claim,value,statement,source_title,source_publisher,source_url,checked_on,checked_by,status,note\n"
          "c1,2 литра,вода на ден на човек,Тестов източник,Тест,https://example.bg,2026-12-16,test,{status},\n")


def build(tmp, *, translated=None, own=None, claims=None, status="approved", fixtures=False, data="data"):
    tmp = Path(tmp)
    args = [sys.executable, str(HERE / "make_library.py"), "--sources", str(tmp / "sources.csv"), "--data", str(tmp / data)]
    rows = []
    if translated is not None:
        (tmp / "translated").mkdir(exist_ok=True)
        (tmp / "translated" / "test-guide.bg.md").write_text(translated, encoding="utf-8")
        rows.append(f"test-guide,Guide,Ръководство,Example,https://example.org/guide,en,water,test,,yes,yes,,{status},2026-12-16,test,\n")
        args += ["--translated", str(tmp / "translated")]
    if own is not None:
        (tmp / "own").mkdir(exist_ok=True)
        (tmp / "own" / "own-test.md").write_text(own, encoding="utf-8")
        if claims is not None:
            (tmp / "own" / "own-test.claims.csv").write_text(claims, encoding="utf-8")
        rows.append(f"own-test,Drinking water,Вода за пиене,Свещ,,bg,water,Свещ original text,,n/a,yes,,{status},2026-12-16,test,\n")
        args += ["--own", str(tmp / "own")]
    (tmp / "sources.csv").write_text(HEADER + "".join(rows), encoding="utf-8")
    if fixtures:
        args.append("--fixtures")
    r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8")
    pages = sorted((tmp / data / "library-data/documents/svesht").glob("*/*.html"))
    return r, [p.read_text(encoding="utf-8") for p in pages]


class Translated(unittest.TestCase):
    def test_a_page_showing_911_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            r, _ = build(tmp, translated=TRANSLATED.format(number="911"))
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("911", r.stderr)

    def test_112_builds_one_page_per_section_with_nested_steps(self):
        with tempfile.TemporaryDirectory() as tmp:
            r, pages = build(tmp, translated=TRANSLATED.format(number="112"))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(len(pages), 2)
            self.assertIn("<li><strong>Стъпка.</strong> Направете това.<ul><li>Първо това.</li>", pages[1])
            self.assertIn("Машинен превод", pages[1])        # the notice on every page

    def test_test_only_guides_are_left_out_of_a_normal_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            r, pages = build(tmp, translated=TRANSLATED.format(number="112"), status="test-only")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(pages, [])
            self.assertIn("left out: test-guide", r.stdout)

    def test_fixtures_build_only_into_a_fixture_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            r, _ = build(tmp, translated=TRANSLATED.format(number="112"), status="test-only", fixtures=True, data="SveshtData")
            self.assertNotEqual(r.returncode, 0)
        with tempfile.TemporaryDirectory() as tmp:
            r, pages = build(tmp, translated=TRANSLATED.format(number="112"), status="test-only", fixtures=True, data="fixture-library")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(len(pages), 2)

    def test_a_guide_not_in_the_register_stops_the_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            r, _ = build(tmp, translated=TRANSLATED.format(number="112").replace("source_id: test-guide", "source_id: unknown-guide"))
            self.assertNotEqual(r.returncode, 0)


class Own(unittest.TestCase):
    def test_an_approved_guide_with_verified_claims_builds_with_its_notice_and_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            r, pages = build(tmp, own=OWN, claims=CLAIMS.format(status="verified"))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue(pages)
            self.assertIn("Текстът е написан от Свещ.", pages[0])
            self.assertIn("Не е проверен от специалист.", pages[0])
            self.assertIn("Тестов източник", pages[0])

    def test_a_number_without_a_verified_claim_stops_the_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            r, _ = build(tmp, own=OWN, claims=CLAIMS.format(status="unverified"))
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("2 l", r.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            r, _ = build(tmp, own=OWN.replace("2 литра", "3 литра"), claims=CLAIMS.format(status="verified"))
            self.assertNotEqual(r.returncode, 0)

    def test_a_draft_is_left_out(self):
        with tempfile.TemporaryDirectory() as tmp:
            r, pages = build(tmp, own=OWN, claims=CLAIMS.format(status="verified"), status="draft")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(pages, [])


class OwnGuidesInTheRepo(unittest.TestCase):
    def test_every_own_guide_has_every_number_backed_by_its_claims(self):
        sys.path.insert(0, str(HERE))
        from make_library import check_own, front_matter, load_claims
        own = HERE.parent / "content" / "own"
        guides = [p for p in own.glob("*.md") if p.name != "README.md"]
        self.assertTrue(guides)
        for g in guides:
            _, body = front_matter(g.read_text(encoding="utf-8"))
            self.assertIsNone(check_own(g.name, body, load_claims(str(g.with_suffix(".claims.csv")))), g.name)


if __name__ == "__main__":
    unittest.main()


class OwnNoticeAndLicence(unittest.TestCase):
    """D16: own texts are CC BY 4.0 and the notice gives the contact address, or leaves the invitation out."""

    def test_notice_gives_the_address_and_never_a_placeholder(self):
        import make_library as ml
        with_address = ml.own_notice("Не е проверен от специалист.", "", "info@svesht.bg")
        self.assertIn("пишете ни на info@svesht.bg.", with_address)
        without = ml.own_notice("Не е проверен от специалист.", "", "")
        for text in (with_address, without):
            self.assertNotIn("[ИМЕЙЛ]", text)
            self.assertNotIn("Адресът ще бъде", text)
            self.assertIn("112", text)
        self.assertNotIn("пишете ни", without)

    def test_licence_line_names_cc_by_and_links_it(self):
        import make_library as ml
        self.assertIn("CC BY 4.0", ml.OWN_LICENSE_HTML)
        self.assertIn(ml.OWN_LICENSE_URL, ml.OWN_LICENSE_HTML)
        self.assertEqual(ml.contact_email(), "info@svesht.bg")
