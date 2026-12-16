"""Tests for make_library.py. Run from the repo root: python3 -m unittest svesht/pipeline/test_make_library.py"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAGE = """---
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


def build(number):
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "translated"
        src.mkdir()
        (src / "test-guide.bg.md").write_text(PAGE.format(number=number), encoding="utf-8")
        r = subprocess.run([sys.executable, str(HERE / "make_library.py"), "--translated", str(src), "--data", str(Path(tmp) / "data")],
                           capture_output=True, text=True, encoding="utf-8")
        pages = sorted((Path(tmp) / "data/library-data/documents/svesht/test-guide").glob("*.html"))
        return r, [p.read_text(encoding="utf-8") for p in pages]


class Build(unittest.TestCase):
    def test_a_page_showing_911_is_refused(self):
        r, _ = build("911")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("911", r.stderr)

    def test_112_builds_one_page_per_section_with_nested_steps(self):
        r, pages = build("112")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(pages), 2)
        self.assertIn("<li><strong>Стъпка.</strong> Направете това.<ul><li>Първо това.</li>", pages[1])
        self.assertIn("Машинен превод", pages[1])        # the notice on every page


if __name__ == "__main__":
    unittest.main()
