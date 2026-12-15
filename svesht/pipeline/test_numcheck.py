#!/usr/bin/env python3
"""Tests for numcheck.py. Run: python3 -m unittest svesht/pipeline/test_numcheck.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from numcheck import compare, extract  # noqa: E402


class Extract(unittest.TestCase):
    def test_units_in_both_languages(self):
        self.assertEqual(extract("Give 5 ml every 6 hours"), [(5, "ml"), (6, "h")])
        self.assertEqual(extract("Дайте 5 мл на всеки 6 часа"), [(5, "ml"), (6, "h")])

    def test_decimal_comma_and_point(self):
        self.assertEqual(extract("0.5 mg"), [(0.5, "mg")])
        self.assertEqual(extract("0,5 мг"), [(0.5, "mg")])

    def test_thousands(self):
        self.assertEqual(extract("1,500 ml"), [(1500, "ml")])
        self.assertEqual(extract("1 500 мл"), [(1500, "ml")])

    def test_range(self):
        self.assertEqual(extract("5-10 minutes"), [(5, "min"), (10, "min")])
        self.assertEqual(extract("5–10 минути"), [(5, "min"), (10, "min")])
        self.assertEqual(extract("от 5 до 10 минути"), [(5, "min"), (10, "min")])

    def test_fraction(self):
        self.assertEqual(extract("add 1/2 teaspoon"), [(0.5, "tsp")])
        self.assertEqual(extract("добавете 1/2 чаена лъжичка"), [(0.5, "tsp")])
        self.assertEqual(extract("revised 12/2026"), [(12, ""), (2026, "")])

    def test_percent_and_temperature(self):
        self.assertEqual(extract("5% bleach at 70 °C"), [(5, "%"), (70, "c")])
        self.assertEqual(extract("5 % белина при 70 °C"), [(5, "%"), (70, "c")])

    def test_word_boundaries(self):
        # "г" must not be read out of the start of a longer word
        self.assertEqual(extract("2 големи лъжици"), [(2, "")])
        self.assertEqual(extract("3 meals"), [(3, "")])


class Compare(unittest.TestCase):
    def test_faithful_translation_passes(self):
        en = "Boil water for 1 minute. Add 2 drops of 5% bleach per litre and wait 30 minutes."
        bg = "Кипнете водата за 1 минута. Добавете 2 капки 5% белина на литър и изчакайте 30 минути."
        self.assertTrue(compare(en, bg)["ok"])

    def test_wrong_dose_fails(self):
        en = "Give 250 mg every 8 hours."
        bg = "Давайте 500 мг на всеки 8 часа."
        report = compare(en, bg)
        self.assertFalse(report["ok"])
        self.assertIn({"value": 250, "unit": "mg"}, report["missing"])
        self.assertIn({"value": 500, "unit": "mg"}, report["added"])

    def test_wrong_unit_fails(self):
        en = "Give 5 mg."
        bg = "Дайте 5 г."
        report = compare(en, bg)
        self.assertFalse(report["ok"])
        self.assertEqual(report["unit_changed"], [{"value": 5, "source_unit": "mg", "translation_unit": "g"}])

    def test_dropped_number_fails(self):
        en = "Press for 10 minutes, then check again after 2 hours."
        bg = "Натискайте 10 минути, след което проверете отново."
        report = compare(en, bg)
        self.assertFalse(report["ok"])
        self.assertEqual(report["missing"], [{"value": 2, "unit": "h"}])

    def test_spelled_out_dose_warns(self):
        report = compare("Take two tablets.", "Вземете две таблетки.")
        self.assertTrue(report["ok"])
        self.assertTrue(report["spelled_out_warning"])


if __name__ == "__main__":
    unittest.main()
