"""add_wikipedia.py: what it accepts, what it refuses, and that a refused file leaves the library as it was.

    python3 -m unittest svesht/pipeline/test_add_wikipedia.py
"""
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import add_wikipedia as aw  # noqa: E402

BODY = aw.MAGIC + b"x" * 2000


class Add(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.data = root / "data"
        (self.data / "library-data").mkdir(parents=True)
        self.down = root / "downloads"
        self.down.mkdir()
        self.said = []

    def zim(self, name="wikipedia_bg_all_maxi_2026-10.zim", body=BODY):
        p = self.down / name
        p.write_bytes(body)
        return p

    def add(self, source, **kw):
        return aw.add(source, self.data, smallest=100, say=self.said.append, **kw)

    def collections(self):
        folder = self.data / "library-data" / "collections"
        return sorted(p.name for p in folder.iterdir()) if folder.is_dir() else []

    def test_a_good_file_is_copied_unchanged(self):
        target, digest = self.add(self.zim())
        self.assertEqual(target.read_bytes(), BODY)
        self.assertEqual(digest, hashlib.sha256(BODY).hexdigest())
        self.assertEqual(self.collections(), ["wikipedia_bg_all_maxi_2026-10.zim"])   # no .part left behind

    def test_names(self):
        for good in ("wikipedia_bg_all_maxi_2026-10.zim", "wikipedia_bg_all_nopic_2026-07.zim", "wikipedia_bg_top_mini_2027-01.zim"):
            self.assertTrue(aw.check_name(good))
        for bad in ("wikipedia_en_all_nopic_2026-06.zim", "wikipedia_bg_all_maxi_2026-10 (1).zim", "wikipedia_bg_all_maxi.zim",
                    "wikipedia_bg_all_maxi_2026-13.zim", "wikipedia_bg_all_maxi_2026-10.zim.part", "../wikipedia_bg_all_maxi_2026-10.txt"):
            with self.assertRaises(aw.Refused, msg=bad):
                aw.check_name(bad)

    def test_the_name_gives_kind_and_date(self):
        self.assertEqual(aw.check_name("wikipedia_bg_top_nopic_2026-07.zim"), {"selection": "top", "kind": "nopic", "date": "2026-07"})

    def test_not_a_zim_file_is_refused(self):
        with self.assertRaisesRegex(aw.Refused, "not a ZIM file"):
            self.add(self.zim(body=b"<!doctype html>" + b"x" * 2000))
        self.assertEqual(self.collections(), [])

    def test_a_cut_download_is_refused(self):
        with self.assertRaisesRegex(aw.Refused, "did not finish"):
            self.add(self.zim(body=aw.MAGIC + b"x" * 10))

    def test_a_wrong_checksum_is_refused(self):
        with self.assertRaisesRegex(aw.Refused, "download the file again"):
            self.add(self.zim(), expect="0" * 64)
        self.assertEqual(self.collections(), [])

    def test_the_right_checksum_passes_in_any_case(self):
        self.add(self.zim(), expect=" " + hashlib.sha256(BODY).hexdigest().upper() + "\n")
        self.assertEqual(self.collections(), ["wikipedia_bg_all_maxi_2026-10.zim"])

    def test_no_library_is_refused(self):
        with self.assertRaisesRegex(aw.Refused, "no library there"):
            aw.add(self.zim(), Path(self.tmp.name) / "elsewhere", smallest=100, say=self.said.append)

    def test_an_older_copy_needs_replace(self):
        self.add(self.zim("wikipedia_bg_all_nopic_2026-07.zim"))
        new = self.zim()
        with self.assertRaisesRegex(aw.Refused, "--replace"):
            self.add(new)
        self.assertEqual(self.collections(), ["wikipedia_bg_all_nopic_2026-07.zim"])
        self.add(new, replace=True)
        self.assertEqual(self.collections(), ["wikipedia_bg_all_maxi_2026-10.zim"])

    def test_another_encyclopedia_is_left_alone(self):
        folder = self.data / "library-data" / "collections"
        folder.mkdir()
        (folder / "wikibooks_bg_all_maxi_2026-09.zim").write_bytes(BODY)
        self.add(self.zim(), replace=True)
        self.assertEqual(self.collections(), ["wikibooks_bg_all_maxi_2026-09.zim", "wikipedia_bg_all_maxi_2026-10.zim"])

    def test_the_same_file_twice_is_not_copied_again(self):
        self.add(self.zim())
        self.add(self.zim())
        self.assertTrue(any("already in the library" in s for s in self.said))

    def test_the_command_reports_a_refusal(self):
        self.assertEqual(aw.main([str(self.down / "missing.zim"), "--data", str(self.data)]), 1)


if __name__ == "__main__":
    unittest.main()
