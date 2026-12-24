#!/usr/bin/env python3
"""The step-by-step drawings: each stands under its own line, adds no words, loads nothing, and matches draw.py.

    python3 -m unittest svesht/pipeline/test_pictures.py
"""
import importlib.util
import json
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import answercheck      # noqa: E402
import make_library     # noqa: E402
import pictures         # noqa: E402
import quote            # noqa: E402

OWN = os.path.join(HERE, "..", "content", "own")


def guide_html(guide):
    with open(os.path.join(OWN, guide + ".md"), encoding="utf-8") as f:
        _, body = make_library.front_matter(f.read())
    return make_library.markdown_to_html(body)


class Pictures(unittest.TestCase):
    def setUp(self):
        self.loaded = pictures.load()
        with open(os.path.join(pictures.FOLDER, "pictures.json"), encoding="utf-8") as f:
            self.pairs = json.load(f)

    def test_every_picture_stands_under_its_own_line(self):
        self.assertTrue(self.loaded)
        for guide, items in self.loaded.items():
            page, placed = pictures.add(guide_html(guide), guide, make_library.inline, self.loaded)
            self.assertEqual(placed, [line for line, _ in items], guide)
            self.assertEqual(page.count('<figure class="pic">'), len(items), guide)
            pictures.check_all_placed(guide, placed, self.loaded)

    def test_a_line_that_left_the_guide_stops_the_build(self):
        gone = {"own-earthquake": [("Този ред го няма в наръчника.", "<path d='M0,0'/>")]}
        page, placed = pictures.add(guide_html("own-earthquake"), "own-earthquake", make_library.inline, gone)
        self.assertEqual(placed, [])
        with self.assertRaises(SystemExit):
            pictures.check_all_placed("own-earthquake", placed, gone)

    def test_the_start_of_a_longer_line_is_not_a_match(self):
        page = "<ol><li>Запазете спокойствие. Не се опитвайте да излезете сами от кабината.</li></ol>"
        _, placed = pictures.add(page, "g", make_library.inline, {"g": [("Запазете спокойствие.", "")]})
        self.assertEqual(placed, [])

    def test_search_and_chat_read_the_same_page(self):
        """A picture adds no words: the passages Chat quotes and the text its answer check reads do not change."""
        for guide in self.loaded:
            plain = guide_html(guide)
            page, _ = pictures.add(plain, guide, make_library.inline, self.loaded)
            self.assertEqual(quote.passages(page), quote.passages(plain), guide)
            self.assertEqual(answercheck.page_text_from_html(page), answercheck.page_text_from_html(plain), guide)
            self.assertEqual(re.sub(r"<[^>]+>", "", page), re.sub(r"<[^>]+>", "", plain), guide)

    def test_pictures_hold_shapes_only(self):
        for name in sorted(os.listdir(pictures.FOLDER)):
            if not name.endswith(".svg"):
                continue
            with open(os.path.join(pictures.FOLDER, name), encoding="utf-8") as f:
                svg = f.read()
            self.assertNotRegex(svg, r"(?i)<(text|script|style|image|use|a|foreignObject)\b", name)
            self.assertNotRegex(svg, r"(?i)https?:(?!//www\.w3\.org/2000/svg)|url\(|href", name)
            self.assertNotIn("#", svg, name)       # no colour of its own: the page's CSS colours it, for screen and for print
        self.assertNotRegex(pictures.CSS, r"url\(|@import|https?:")

    def test_every_drawing_is_used_and_every_file_is_what_draw_py_draws(self):
        spec = importlib.util.spec_from_file_location("draw", os.path.join(pictures.FOLDER, "draw.py"))
        draw = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(draw)
        used = {item["picture"] for items in self.pairs.values() for item in items}
        self.assertEqual(used, set(draw.PICS))
        files = {n[:-4] for n in os.listdir(pictures.FOLDER) if n.endswith(".svg")}
        self.assertEqual(files, set(draw.PICS))
        for name in draw.PICS:
            with open(os.path.join(pictures.FOLDER, name + ".svg"), encoding="utf-8") as f:
                self.assertEqual(f.read(), draw.svg(name) + "\n", f"{name}.svg is stale: run svesht/content/pictures/draw.py")

    def test_the_only_number_drawn_is_112(self):
        spec = importlib.util.spec_from_file_location("draw", os.path.join(pictures.FOLDER, "draw.py"))
        draw = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(draw)
        with_digits = {n for n, body in draw.PICS.items() if 'class="dg"' in body}
        self.assertEqual(with_digits, {"outside-call-112"})


if __name__ == "__main__":
    unittest.main()
