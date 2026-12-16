"""Tests for quote.py. Run from the repo root: python3 -m unittest svesht/pipeline/test_quote.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from quote import NOT_FOUND, choose, render, stem, words  # noqa: E402
from test_answercheck import PAGE_HTML  # noqa: E402  (the EPA page's key parts, as make_library.py renders them)

PAGES = [("S1", PAGE_HTML)]


def first(question):
    picks = choose(question, PAGES)
    return picks[0][1] if picks else None


class WordForms(unittest.TestCase):
    def test_noun_forms_join(self):
        self.assertEqual(stem("вода"), stem("водата"))
        self.assertEqual(stem("вода"), stem("води"))
        self.assertEqual(stem("капка"), stem("капки"))

    def test_word_groups_join_what_suffixes_cannot(self):
        self.assertEqual(words("ври"), words("кипене"))
        self.assertEqual(words("пречистя"), words("дезинфекция"))

    def test_function_words_are_not_content(self):
        self.assertEqual(words("Колко да ли на"), set())


class Answers(unittest.TestCase):
    def test_bleach_per_litre_is_the_litre_row_with_its_header(self):
        text = first("Колко капки белина се слагат на литър вода?")
        self.assertIn("| 1 кварт/литър | 2 капки | 2 капки |", text)
        self.assertIn("Количество белина 6%", text)

    def test_bleach_word_forms_still_find_the_litre_row(self):
        picks = [t for _, t, _ in choose("Колко капка белина за води?", PAGES)]
        self.assertTrue(any("1 кварт/литър | 2 капки" in t for t in picks), picks)

    def test_boiling_is_the_one_and_three_minutes_line(self):
        self.assertEqual(first("Колко време трябва да ври водата?"),
                         "Оставете водата да ври бурно поне една минута. На надморска височина над 5 000 фута (1 000 метра) "
                         "варете водата три минути.")

    def test_not_in_the_library_refuses_with_112(self):
        for q in ("Каква доза парацетамол да дам на дете?", "Какво да правя при силно кървене?"):
            out = render(choose(q, PAGES))
            self.assertEqual(out, NOT_FOUND)
            self.assertIn("112", out)

    def test_quotes_are_verbatim_and_keyed(self):
        out = render(choose("Колко време трябва да ври водата?", PAGES))
        self.assertIn("Оставете водата да ври бурно поне една минута. На надморска височина над 5 000 фута (1 000 метра) "
                      "варете водата три минути. [S1]", out)
        self.assertIn("112", out)

    def test_table_row_renders_as_a_keyed_table(self):
        out = render(choose("Колко капки белина се слагат на литър вода?", PAGES))
        self.assertIn("Таблица от източника [S1]:\n| Обем вода |", out)
        self.assertIn("| --- | --- | --- |\n| 1 кварт/литър | 2 капки | 2 капки |", out)

    def test_headings_and_notices_are_not_quoted(self):
        page = ('<h1>Дезинфекция на питейна вода</h1><blockquote><p>Машинен превод на вода.</p></blockquote>'
                '<p>Кипнете водата за питейна вода една минута.</p><div class="meta"><p>Оригинал: вода питейна</p></div>')
        picks = [t for _, t, _ in choose("Как да дезинфекцирам питейна вода?", [("S1", page)])]
        self.assertEqual(picks, ["Кипнете водата за питейна вода една минута."])


if __name__ == "__main__":
    unittest.main()
