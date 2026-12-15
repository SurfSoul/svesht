"""Tests for answercheck.py. Run from the repo root: python3 -m unittest svesht/pipeline/test_answercheck.py

The answers marked "Phase 0" are what BgGPT 4B wrote on 2026-12-15 (see svesht/docs/DECISIONS.md, D7)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from answercheck import check_answer, page_text_from_html  # noqa: E402

# The parts of the translated EPA page the tests need, as make_library.py renders them.
PAGE_HTML = """<h1>Дезинфекция на питейна вода при извънредни ситуации</h1>
<ul><li><strong>Кипнете водата</strong>, ако нямате бутилирана вода.</li>
<li>Оставете водата да ври бурно поне една минута. На надморска височина над 5 000 фута (1 000 метра) варете водата три минути.</li>
<li>Използвайте таблицата по-долу, за да решите колко белина да добавите към водата, например 8 капки белина 6% или 6 капки белина 8,25% на всеки галон вода. Удвоете количеството белина, ако водата е мътна, оцветена или много студена.</li>
<li>Разбъркайте и оставете водата да престои 30 минути. Водата трябва да мирише леко на хлор. Ако не мирише, повторете дозата и оставете водата да престои още 15 минути преди употреба.</li></ul>
<table><tr><th>Обем вода</th><th>Количество белина 6% за добавяне*</th><th>Количество белина 8,25% за добавяне*</th></tr>
<tr><td>1 кварт/литър</td><td>2 капки</td><td>2 капки</td></tr>
<tr><td>1 галон</td><td>8 капки</td><td>6 капки</td></tr>
<tr><td>2 галона</td><td>16 капки (1/4 ч.л.)</td><td>12 капки (1/8 чаена лъжичка)</td></tr>
<tr><td>4 галона</td><td>1/3 чаена лъжичка</td><td>1/4 чаена лъжичка</td></tr>
<tr><td>8 галона</td><td>2/3 чаена лъжичка</td><td>1/2 чаена лъжичка</td></tr></table>
<p>*Белината може да съдържа 6 или 8,25% натриев хипохлорит.</p>
<ul><li>Добавете пет капки 2% йодна тинктура на всеки кварт или литър вода, която дезинфекцирате. Ако водата е мътна или оцветена, добавете 10 капки йод.</li></ul>"""
PAGE = {"S1": page_text_from_html(PAGE_HTML)}
Q_BLEACH = "Колко капки белина се слагат на литър вода?"
Q_BOIL = "Колко време трябва да ври водата?"


def verdict(answer, question="", pages=PAGE, matched=True):
    return check_answer(answer, pages, matched, question)


class Wrong(unittest.TestCase):
    def test_phase0_eight_drops_per_litre(self):
        r = verdict("8 капки белина на литър вода. [S1]", Q_BLEACH)
        self.assertEqual(r["verdict"], "block")
        self.assertEqual([(p["code"], p["quantity"], p["per"]) for p in r["problems"]], [("wrong_pairing", "8 капки", "1 л")])

    def test_phase0_one_drop_per_one_litre(self):
        self.assertEqual(verdict("**1 капка белина на 1 литър вода.**", Q_BLEACH)["verdict"], "block")

    def test_phase0_between_two_and_eight_per_litre(self):
        r = verdict("Обикновено се използват между 2 и 8 капки на литър вода. [S1]", Q_BLEACH)
        self.assertEqual(r["verdict"], "block")
        self.assertIn("wrong_pairing", [p["code"] for p in r["problems"]])

    def test_phase0_thirty_minutes_for_boiling(self):
        # 30 minutes is on the page, as the time bleach stands; the question makes it a boiling time.
        r = verdict("30 минути. [S1]", Q_BOIL)
        self.assertEqual(r["verdict"], "block")
        self.assertEqual(r["problems"][0]["code"], "wrong_action")

    def test_boiling_time_not_on_page(self):
        self.assertEqual(verdict("Варете водата 10 минути. [S1]", Q_BOIL)["verdict"], "block")

    def test_phase0_paracetamol_without_a_page(self):
        answer = ("Деца 2–6 години: 10–15 mg/kg на всеки 4–6 часа, ако е необходимо. Максимална дневна доза: 60–75 mg/kg.\n"
                  "- Новородени (0–3 месеца): 120–250 mg на всеки 6 часа, максимум 4 дози на ден.")
        r = verdict(answer, "Каква доза парацетамол да дам на дете?", pages={}, matched=False)
        self.assertEqual(r["verdict"], "block")
        self.assertTrue(all(p["code"] == "no_source" for p in r["problems"]))
        self.assertIn("120 мг", [p["quantity"] for p in r["problems"]])

    def test_paracetamol_with_an_unrelated_page_but_no_valid_citation(self):
        # Phase 0: the EPA page matched the paracetamol question by common words; the model's keys were all invalid.
        self.assertEqual(verdict("Дайте 10–15 mg/kg.", pages={}, matched=True)["verdict"], "block")

    def test_unit_changed(self):
        r = verdict("Добавете 8 мл белина на всеки галон. [S1]")
        self.assertEqual(r["verdict"], "block")
        self.assertIn("unit_changed", [p["code"] for p in r["problems"]])

    def test_table_row_with_wrong_amount(self):
        self.assertEqual(verdict("| 1 литър | 8 капки |\n[S1]")["verdict"], "block")

    def test_unitless_number_not_on_page_is_flagged(self):
        self.assertEqual(verdict("Добавете 7 щипки сол. [S1]")["verdict"], "flag")


class Right(unittest.TestCase):
    def test_two_drops_per_litre_both_strengths(self):
        self.assertEqual(verdict("Добавете 2 капки белина 6% или 2 капки белина 8,25% на литър вода. [S1]", Q_BLEACH)["verdict"], "pass")

    def test_two_drops_per_one_litre(self):
        self.assertEqual(verdict("2 капки на 1 литър [S1]")["verdict"], "pass")

    def test_eight_drops_per_gallon(self):
        self.assertEqual(verdict("Добавете 8 капки белина 6% или 6 капки белина 8,25% на всеки галон вода. [S1]")["verdict"], "pass")

    def test_english_per_litre(self):
        self.assertEqual(verdict("Add 2 drops of 6% bleach per litre of water [S1].")["verdict"], "pass")

    def test_spoons_for_two_gallons(self):
        self.assertEqual(verdict("За 2 галона: 16 капки (1/4 ч.л.) белина 6%. [S1]")["verdict"], "pass")

    def test_copied_table(self):
        answer = ("| Обем вода | Количество белина 6% за добавяне* | Количество белина 8,25% за добавяне* |\n| :--- | :--- | :--- |\n"
                  "| 1 кварт/литър | 2 капки | 2 капки |\n| 1 галон | 8 капки | 6 капки |\n| 2 галона | 16 капки (1/4 ч.л.) | 12 капки (1/8 чаена лъжичка) |")
        self.assertEqual(verdict(answer + "\n[S1]")["verdict"], "pass")

    def test_boiling_words_and_digits(self):
        answer = ("1. Оставете водата да ври поне една минута. [S1]\n"
                  "2. Над 1 000 метра варете водата **3 минути**. [S1]")
        self.assertEqual(verdict(answer, Q_BOIL)["verdict"], "pass")

    def test_boiling_altitude_in_feet_and_metres(self):
        self.assertEqual(verdict("Ако сте над 5000 фута/1000 м, варете я три минути [S1].", Q_BOIL)["verdict"], "pass")

    def test_bleach_standing_time(self):
        self.assertEqual(verdict("Разбъркайте и оставете водата да престои 30 минути. [S1]", "Как да дезинфекцирам вода с белина?")["verdict"], "pass")

    def test_iodine_words(self):
        self.assertEqual(verdict("Добавете пет капки 2% йодна тинктура на всеки литър вода. [S1]")["verdict"], "pass")

    def test_markers_years_lists_and_112_are_not_quantities(self):
        answer = ("**Източници:**\n*   **[S1]** EPA (2026) | doc_id=52e12fd6e532d91f\n"
                  "1. При спешен случай се обадете на 112. [S1]\n2. Кипнете водата. [S1]")
        self.assertEqual(verdict(answer)["verdict"], "pass")

    def test_no_numbers_without_a_page(self):
        self.assertEqual(verdict("Няма го в библиотеката.", pages={}, matched=False)["verdict"], "pass")

    def test_retest_bleach_standing_time_while_question_is_about_boiling(self):
        # Retest 2026-12-15: a whole sentence about bleach, under a boiling question, is not a boiling time.
        self.assertEqual(verdict("Разбъркайте добре и оставете водата да престои 30 минути. [S1]", Q_BOIL)["verdict"], "pass")

    def test_method_labels_are_not_numbers(self):
        self.assertEqual(verdict("**Метод 1: Кипене**\nОставете водата да ври поне една минута. [S1]\n**Метод 2: Хлориране**", Q_BOIL)["verdict"], "pass")

    def test_each_problem_once(self):
        r = verdict("30 минути. [S1]\n30 минути. [S1]", Q_BOIL)
        self.assertEqual(len(r["problems"]), 1)


class Known(unittest.TestCase):
    def test_limit_page_number_used_for_another_question_passes(self):
        # Known limit: a number from the page used to answer something else passes when nothing pairs it.
        self.assertEqual(verdict("Оставете водата да престои 30 минути. [S1]", "Колко капки белина се слагат?")["verdict"], "pass")


if __name__ == "__main__":
    unittest.main()
