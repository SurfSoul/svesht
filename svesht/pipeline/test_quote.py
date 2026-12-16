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
    return picks[0][2] if picks else None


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
        picks = [t for _, _, t, _ in choose("Колко капка белина за води?", PAGES)]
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
        picks = [t for _, _, t, _ in choose("Как да дезинфекцирам питейна вода?", [("S1", page)])]
        self.assertEqual(picks, ["Кипнете водата за питейна вода една минута."])


# The EPA steps as make_library.py now renders them: each method with its steps nested under it.
NESTED = """<h1>Дезинфекция на питейна вода</h1><p>Указанията по-долу показват как да кипнете и да дезинфекцирате водата.</p>
<p><strong>ИЗПОЛЗВАЙТЕ САМО ПРАВИЛНО ДЕЗИНФЕКЦИРАНА ВОДА ЗА ПИЕНЕ.</strong></p>
<ul><li><strong>Кипнете водата</strong>, ако нямате бутилирана вода.<ul>
<li>Оставете водата да ври бурно поне една минута. На надморска височина над 5 000 фута (1 000 метра) варете водата три минути.</li>
<li>Оставете водата да изстине сама и я съхранявайте в чисти съдове с капаци.</li></ul></li>
<li><strong>Дезинфекцирайте водата с битова белина</strong>, ако не можете да я кипнете.<ul>
<li>Разбъркайте и оставете водата да престои 30 минути.</li></ul></li></ul>"""


class Procedures(unittest.TestCase):
    def test_how_to_purify_quotes_the_boiling_and_bleach_procedures(self):
        picks = choose("Как да пречистя вода за пиене?", [("S1", NESTED)])
        kinds_texts = [(k, t) for _, k, t, _ in picks[:2]]
        self.assertEqual({k for k, _ in kinds_texts}, {"proc"})
        self.assertEqual({t.split(",")[0] for _, t in kinds_texts}, {"Кипнете водата", "Дезинфекцирайте водата с битова белина"})
        boil = next(steps for _, k, t, steps in picks if t.startswith("Кипнете"))
        self.assertIn("варете водата три минути.", boil[0])

    def test_procedure_renders_every_step_with_its_key(self):
        out = render(choose("Как да пречистя вода за пиене?", [("S1", NESTED)]))
        self.assertIn("Кипнете водата, ако нямате бутилирана вода. [S1]\n- Оставете водата да ври бурно", out)
        self.assertNotIn("ИЗПОЛЗВАЙТЕ САМО", out.split("\n\n")[1])   # the warning line is not the answer

    def test_how_much_question_still_quotes_the_single_step(self):
        self.assertTrue(first_in(NESTED, "Колко време трябва да ври водата?").startswith("Оставете водата да ври бурно"))

    def test_word_groups_cover_power_food_and_cold(self):
        self.assertEqual(words("ако спре токът") & words("спиране на тока"), words("спиране на тока"))
        self.assertTrue(words("хладилник") & {"#fridge"})
        self.assertEqual(words("преохлаждане"), words("хипотермия"))


def first_in(page, question):
    picks = choose(question, [("S1", page)])
    return picks[0][2] if picks else ""


if __name__ == "__main__":
    unittest.main()
