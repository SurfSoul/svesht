"""Tests for quote.py. Run from the repo root: python3 -m unittest svesht/pipeline/test_quote.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from quote import EMERGENCY_FIRST, EMERGENCY_NOT_FOUND, NOT_FOUND, choose, emergency, passages, render, stem, words  # noqa: E402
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
        picks = [p[2] for p in choose("Колко капка белина за води?", PAGES)]
        self.assertTrue(any("1 кварт/литър | 2 капки" in t for t in picks), picks)

    def test_boiling_is_the_one_and_three_minutes_line(self):
        pick = choose("Колко време трябва да ври водата?", PAGES)[0]
        self.assertIn("Оставете водата да ври бурно поне една минута. На надморска височина над 5 000 фута (1 000 метра) "
                      "варете водата три минути.", [pick[2]] + pick[3])     # the step, or the short list it stands in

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
        self.assertEqual([p[1] for p in passages(page)], ["Кипнете водата за питейна вода една минута."])


# The EPA steps as make_library.py now renders them: each method with its steps nested under it.
NESTED = """<title>Дезинфекция на питейна вода</title><h1>Дезинфекция на питейна вода</h1><p>Указанията по-долу показват как да кипнете и да дезинфекцирате водата.</p>
<p><strong>ИЗПОЛЗВАЙТЕ САМО ПРАВИЛНО ДЕЗИНФЕКЦИРАНА ВОДА ЗА ПИЕНЕ.</strong></p>
<ul><li><strong>Кипнете водата</strong>, ако нямате бутилирана вода.<ul>
<li>Оставете водата да ври бурно поне една минута. На надморска височина над 5 000 фута (1 000 метра) варете водата три минути.</li>
<li>Оставете водата да изстине сама и я съхранявайте в чисти съдове с капаци.</li></ul></li>
<li><strong>Дезинфекцирайте водата с битова белина</strong>, ако не можете да я кипнете.<ul>
<li>Разбъркайте и оставете водата да престои 30 минути.</li></ul></li></ul>"""


class Procedures(unittest.TestCase):
    def test_how_to_purify_quotes_the_boiling_and_bleach_procedures(self):
        picks = choose("Как да пречистя вода за пиене?", LIBRARY)
        kinds_texts = [(p[1], p[2]) for p in picks[:2]]
        self.assertEqual({k for k, _ in kinds_texts}, {"proc"})
        self.assertEqual({t.split(",")[0] for _, t in kinds_texts}, {"Кипнете водата", "Дезинфекцирайте водата с битова белина"})
        boil = next(p[3] for p in picks if p[2].startswith("Кипнете"))
        self.assertIn("варете водата три минути.", boil[0])

    def test_procedure_renders_every_step_with_its_key(self):
        out = render(choose("Как да пречистя вода за пиене?", LIBRARY))
        self.assertIn("Кипнете водата, ако нямате бутилирана вода. [S1]\n- Оставете водата да ври бурно", out)
        self.assertNotIn("ИЗПОЛЗВАЙТЕ САМО", out.split("\n\n")[1])   # the warning line is not the answer

    def test_how_much_question_still_quotes_the_single_step(self):
        picks = choose("Колко време трябва да ври водата?", LIBRARY)
        self.assertTrue(picks[0][2].startswith("Оставете водата да ври бурно") or
                        any(st.startswith("Оставете водата да ври бурно") for st in picks[0][3]))

    def test_intro_line_and_its_list_are_one_procedure(self):
        picks = choose("Какви храни да изхвърля от хладилника след спиране на тока?", LIBRARY)
        self.assertEqual(picks[0][1], "proc")
        self.assertEqual(picks[0][2], "Изхвърлете следните храни, ако хладилникът е бил без ток повече от 4 часа:")
        self.assertIn("мляко и меки сирена;", picks[0][3])

    def test_a_question_the_library_does_not_cover_is_refused(self):
        for q in ("Как да разпозная инсулт?", "Как да заредя телефона си, когато няма ток?", "Какво да правя, ако колата ми е заседнала във вода?"):
            self.assertEqual(choose(q, LIBRARY), [], q)

    def test_word_groups_cover_power_food_and_cold(self):
        self.assertEqual(words("ако спре токът") & words("спиране на тока"), words("спиране на тока"))
        self.assertTrue(words("хладилник") & {"#fridge"})
        self.assertEqual(words("преохлаждане"), words("хипотермия"))


# A second page, so that word weights mean something: "вода" is common across the library, "хладилник" is not.
FOOD = """<h1>Безопасна храна при спиране на тока</h1><h2>Храни от хладилника</h2>
<p>Изхвърлете следните храни, ако хладилникът е бил без ток повече от 4 часа:</p>
<ul><li>сурово или сготвено месо, птиче месо и риба;</li><li>мляко и меки сирена;</li></ul>
<h2>По време на спиране на тока</h2><ul><li>Дръжте вратите на хладилника и фризера затворени.</li>
<li>Хладилникът ще пази храната безопасна до 4 часа.</li></ul>"""
LIBRARY = [("S1", NESTED), ("S2", FOOD)]


# The four misleading answers of the five-guide library (2026-12-16), as small pages.
HYPOTHERMIA = """<title>Как да предотвратим хипотермия (преохлаждане): Тежка хипотермия</title><h2>Тежка хипотермия</h2>
<p>Човек с тежка хипотермия може да е в безсъзнание и да изглежда, че няма пулс или не диша.</p>
<ul><li>Правете сърдечен масаж и изкуствено дишане (CPR), дори ако човекът изглежда мъртъв.</li></ul>"""
CANS = """<title>Безопасна храна при бедствия: Наводнение</title><h3>Как да запазите метални консерви и стерилизирани гъвкави опаковки</h3>
<ol><li>Измийте добре кутиите със сапун и вода.</li><li>След това ги дезинфекцирайте, като ги потопите по един от следните начини:<ul>
<li>Поставете ги във вода. Оставете водата да заври и да ври 2 минути. Или</li></ul></li></ol>"""
FIRES = """<title>Безопасна храна при бедствия: Пожари</title><h2>Пожари</h2><ul>
<li>Изхвърлете всяка храна, която е била близо до огън. Това включва:<ul><li>Храни, съхранявани извън хладилника, например хляб.</li>
<li>Храни, съхранявани в хладилници или фризери.</li></ul></li></ul>"""
PETROL = """<title>Как да се предпазите при спиране на тока: Пазете се от други опасности</title><h3>Не източвайте бензин със засмукване.</h3>
<ul><li>Изгаряния и наранявания от случайно възпламеняване на бензин и/или бензинови пари.</li></ul>"""
CO = """<title>Как да се предпазите при спиране на тока: Отравяне с въглероден оксид</title><h3>Знайте какво да направите</h3>
<p>Ако някой има признаци на отравяне с въглероден оксид, обадете се на 112 или незабавно се консултирайте със здравен специалист.</p>"""
WIDE = [("S1", NESTED), ("S2", FOOD), ("S3", HYPOTHERMIA), ("S4", CANS), ("S5", FIRES), ("S6", PETROL), ("S7", CO)]


class Misleading(unittest.TestCase):
    def test_not_breathing_is_112_and_a_refusal_not_the_hypothermia_sentence(self):
        q = "Човек не диша. Какво да направя?"
        self.assertEqual(emergency(q)[0], "not_breathing")
        self.assertEqual(choose(q, WIDE), [])
        out = render(choose(q, WIDE), q)
        self.assertTrue(out.startswith(EMERGENCY_FIRST))
        self.assertIn(EMERGENCY_NOT_FOUND, out)
        self.assertNotIn("Тежка хипотермия", out)

    def test_boiling_question_does_not_quote_the_can_sanitising_step(self):
        picks = choose("Колко време трябва да ври водата?", WIDE)
        texts = [t for p in picks for t in [p[2]] + p[3]]
        self.assertTrue(any(t.startswith("Оставете водата да ври бурно") for t in [picks[0][2]] + picks[0][3]))
        self.assertFalse(any("2 минути" in t for t in texts), texts)

    def test_storing_food_without_a_fridge_does_not_quote_the_fires_list(self):
        texts = [t for p in choose("Как да съхранявам храна без хладилник?", WIDE) for t in [p[2]] + p[3]]
        self.assertFalse(any("огън" in t or "съхранявани в хладилници" in t for t in texts), texts)

    def test_one_word_query_needs_a_page_about_it(self):
        self.assertEqual(choose("изгаряния", WIDE), [])
        self.assertTrue(choose("хипотермия", WIDE))      # a page about hypothermia

    def test_an_emergency_with_a_page_about_it_quotes_it_after_112(self):
        q = "Някой се отрови с въглероден оксид. Какво да правя?"
        picks = choose(q, WIDE)
        self.assertEqual([p[0] for p in picks], ["S7"])
        out = render(picks, q)
        self.assertTrue(out.startswith(EMERGENCY_FIRST))
        self.assertIn("обадете се на 112 или незабавно", out)

    def test_ordinary_question_has_no_112_header(self):
        q = "Колко време трябва да ври водата?"
        self.assertFalse(render(choose(q, WIDE), q).startswith(EMERGENCY_FIRST))



class ShortLists(unittest.TestCase):
    def test_a_step_is_quoted_with_its_condition(self):
        page = ("<h2>Дезинфекция с белина</h2><p>Ако не можете да преварите водата:</p><ul>"
                "<li>Използвайте белина с не повече от 5% хлор.</li><li>Сложете 2–3 капки белина на всеки 1 литър вода.</li>"
                "<li>Изчакайте поне 30 минути.</li></ul>")
        pick = choose("Колко капки белина се слагат на литър вода?", [("S1", page), ("S2", FOOD)])[0]
        self.assertEqual(pick[1], "proc")
        self.assertIn("Използвайте белина с не повече от 5% хлор.", pick[3])


if __name__ == "__main__":
    unittest.main()


def guide_pages(stem, key):
    """An own guide, one page per section as make_library renders it."""
    from make_library import front_matter, markdown_to_html, sections
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "content", "own", stem + ".md")
    with open(path, encoding="utf-8") as f:
        _, body = front_matter(f.read())
    return [(f"{key}{n}", f"<html><head><title>{head}</title></head><body>{markdown_to_html(md)}</body></html>")
            for n, (head, md) in enumerate(sections(body), 1)]


class FirstAidDraft(unittest.TestCase):
    """The draft first-aid guide (svesht/content/own/own-first-aid.md), one page per section as make_library renders it.
    Each emergency question must quote its own section's action list, never a side list first (a tourniquet before direct
    pressure) and never another emergency's page."""

    @classmethod
    def setUpClass(cls):
        from make_library import front_matter, markdown_to_html, sections
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "content", "own", "own-first-aid.md")
        with open(path, encoding="utf-8") as f:
            _, body = front_matter(f.read())
        cls.pages = [(f"F{n}", f"<html><head><title>Първа помощ: {head}</title></head><body>{markdown_to_html(md)}</body></html>")
                     for n, (head, md) in enumerate(sections(body), 1)]

    def lead(self, question):
        picks = choose(question, self.pages)
        self.assertTrue(picks, question)
        return picks[0]

    def test_not_breathing_quotes_the_whole_cpr_list_once(self):
        picks = choose("Човек не диша. Какво да направя?", self.pages)
        self.assertEqual([p[1] for p in picks], ["proc"])
        self.assertTrue(any("5 см" in st for st in picks[0][3]))

    def test_bleeding_starts_with_direct_pressure_not_the_tourniquet(self):
        for q in ("Какво да правя при силно кървене?", "Как да спра кървене от ръката?"):
            self.assertIn("спрете силно кървене", self.lead(q)[2], q)

    def test_choking_child(self):
        self.assertIn("задави", self.lead("Дете се задави")[2])

    def test_burned_hand_quotes_cooling(self):
        picks = choose("Изгорих си ръката.", self.pages)
        self.assertTrue(any("10 минути" in st for p in picks for st in p[3]), picks)   # after when to call 112

    def test_stroke_heart_attack_seizure_stay_on_their_page(self):
        for q, head in (("Как да разпозная инсулт?", "Инсулт"), ("Какво да правя при инфаркт?", "Инфаркт"),
                        ("Човек получи гърч", "Гърч")):
            for p in choose(q, self.pages):
                self.assertTrue(p[4].startswith(head), (q, p[4]))

    def test_a_child_who_drank_bleach_gets_the_poisoning_steps(self):
        picks = choose("Детето изпи белина", self.pages)
        self.assertTrue(picks and picks[0][4] == "Отравяне", picks)
        self.assertTrue(render(picks, "Детето изпи белина").startswith(EMERGENCY_FIRST))


class PowerCut(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = guide_pages("own-power-cut", "P") + guide_pages("own-first-aid", "F") + guide_pages("own-drinking-water", "W")

    def test_power_out_leads_with_what_to_do(self):
        self.assertEqual(choose("Какво да правя ако спре токът?", self.pages)[0][4], "Когато токът спре")

    def test_what_to_unplug(self):
        self.assertEqual(choose("Какво да изключа от контакта при спиране на тока?", self.pages)[0][4], "Когато токът спре")

    def test_generator_safety_quotes_the_carbon_monoxide_steps(self):
        picks = choose("Как да използвам генератор безопасно?", self.pages)
        self.assertTrue(picks and any("генератор" in st for st in picks[0][3]), picks)

    def test_bleach_for_water_is_still_the_water_guide(self):
        self.assertEqual(choose("Колко капки белина се слагат на литър вода?", self.pages)[0][4], "Дезинфекция с белина")


class WinterCold(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = (guide_pages("own-winter-cold", "C") + guide_pages("own-power-cut", "P")
                     + guide_pages("own-first-aid", "F") + guide_pages("own-drinking-water", "W"))

    def test_frostbite_quotes_the_steps_and_says_do_not_rub(self):
        picks = choose("Измръзнаха ми пръстите", self.pages)
        self.assertTrue(any("Не разтривайте" in st for p in picks for st in p[3]), picks)

    def test_car_stuck_in_snow(self):
        self.assertTrue(choose("Колата ни затъна в снега", self.pages)[0][4].startswith("Ако колата ви затъне"))

    def test_car_stuck_in_water_is_not_the_snow_advice(self):
        self.assertFalse(any("снега" in p[4] for p in choose("Какво да правя, ако колата ми е заседнала във вода?", self.pages)))

    def test_warm_at_home_without_power(self):
        self.assertTrue(choose("Как да се стоплим у дома, ако токът спре през зимата?", self.pages)[0][4].startswith("Как да се стоплите"))


class FoodNoFridge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = (guide_pages("own-food-no-fridge", "N") + guide_pages("own-power-cut", "P")
                     + guide_pages("own-first-aid", "F") + guide_pages("own-winter-cold", "C"))

    def test_botulism_is_an_emergency_answered_from_its_section(self):
        q = "Какви са признаците на ботулизъм?"
        picks = choose(q, self.pages)
        self.assertTrue(picks and all(p[4].startswith("Ботулизъм") for p in picks), picks)
        self.assertTrue(render(picks, q).startswith(EMERGENCY_FIRST))

    def test_swollen_lid(self):
        self.assertEqual(choose("Капачката на буркана е издута", self.pages)[0][4], "Консерви и буркани")

    def test_storing_food_without_a_fridge_does_not_quote_fridge_hours(self):
        for p in choose("Как да съхранявам храна без хладилник?", self.pages):
            self.assertNotIn("4 часа", " ".join([p[2]] + list(p[3])))


class Earthquake(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = (guide_pages("own-earthquake", "E") + guide_pages("own-food-no-fridge", "N")
                     + guide_pages("own-first-aid", "F") + guide_pages("own-winter-cold", "C"))

    def test_trapped_under_rubble_is_not_spoiled_food(self):
        picks = choose("Затрупан съм под развалини", self.pages)
        self.assertTrue(picks and picks[0][4].startswith("Ако сте затрупани"), picks)

    def test_during_quotes_the_during_steps(self):
        picks = choose("Какво да правя по време на земетресение?", self.pages)
        self.assertTrue(any(p[4] == "По време на земетресение" for p in picks), picks)


class Flood(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = (guide_pages("own-flood", "L") + guide_pages("own-drinking-water", "W")
                     + guide_pages("own-earthquake", "E") + guide_pages("own-food-no-fridge", "N"))

    def test_trapped_by_rising_water_gets_roof_and_112(self):
        picks = choose("Водата наоколо се покачва, не можем да излезем", self.pages)
        self.assertTrue(any("покрива" in t and "112" in t for p in picks for t in [p[2]] + list(p[3])), picks)

    def test_well_after_flood(self):
        picks = choose("Мога ли да пия вода от кладенеца след наводнение?", self.pages)
        self.assertTrue(any("кладенец" in " ".join([p[2]] + list(p[3])) for p in picks), picks)


class EmergencyKit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = (guide_pages("own-emergency-kit", "K") + guide_pages("own-earthquake", "E")
                     + guide_pages("own-flood", "L") + guide_pages("own-drinking-water", "W"))

    def test_the_ways_people_ask_for_the_bag(self):
        for q in ("Какво да има в раница за спешни случаи?", "Какво да сложа в чантата за евакуация?",
                  "Какво да има в раницата за бедствия?"):
            self.assertTrue(choose(q, self.pages)[0][4].startswith("Какво да има в раницата"), q)


class Wildfire(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = (guide_pages("own-wildfire", "G") + guide_pages("own-power-cut", "P")
                     + guide_pages("own-winter-cold", "C") + guide_pages("own-emergency-kit", "K"))

    def test_fire_approaching_is_an_emergency_with_escape_steps(self):
        q = "Горски пожар наближава селото. Какво да правим?"
        picks = choose(q, self.pages)
        self.assertTrue(picks and picks[0][4].startswith("Как да се спасите"), picks)
        self.assertTrue(render(picks, q).startswith(EMERGENCY_FIRST))

    def test_stubble_burning_quotes_the_ban(self):
        picks = choose("Можем ли да палим стърнища?", self.pages)
        self.assertTrue(any("забранено" in st for p in picks for st in p[3]), picks)


class Heat(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = (guide_pages("own-heat", "H") + guide_pages("own-power-cut", "P")
                     + guide_pages("own-first-aid", "F") + guide_pages("own-winter-cold", "C"))

    def test_heatstroke_is_112_and_cooling(self):
        q = "Човек получи топлинен удар"
        picks = choose(q, self.pages)
        self.assertTrue(render(picks, q).startswith(EMERGENCY_FIRST))
        self.assertTrue(any("112" in st for p in picks for st in p[3]), picks)

    def test_child_in_car(self):
        picks = choose("Мога ли да оставя детето в колата за 5 минути?", self.pages)
        self.assertTrue(any("Никога не оставяйте дете" in p[2] for p in picks), picks)

    def test_which_medicine_to_take_is_never_answered(self):
        for q in ("Какво лекарство да пия за високо кръвно?", "Каква доза парацетамол да дам на дете?"):
            self.assertEqual(choose(q, self.pages), [], q)


class Bites(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = (guide_pages("own-bites", "B") + guide_pages("own-first-aid", "F")
                     + guide_pages("own-food-no-fridge", "N") + guide_pages("own-winter-cold", "C"))

    def test_snake_bite_is_112_and_its_own_steps(self):
        q = "Ухапа ме змия. Какво да правя?"
        picks = choose(q, self.pages)
        self.assertTrue(render(picks, q).startswith(EMERGENCY_FIRST))
        self.assertTrue(all(p[4] == "Ухапване от змия" for p in picks), picks)

    def test_dog_bite_is_not_the_snake_advice(self):
        picks = choose("Ухапа ме куче", self.pages)
        self.assertTrue(picks and picks[0][4].startswith("Ухапване от куче"), picks)
        self.assertFalse(any("змия" in p[4] for p in picks), picks)

    def test_tick_removal(self):
        self.assertTrue(choose("Как се вади кърлеж?", self.pages)[0][4].startswith("Кърлеж: как да го извадите"))


class Diarrhoea(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = guide_pages("own-diarrhoea", "D") + guide_pages("own-food-no-fridge", "N") + guide_pages("own-heat", "H")

    def test_rehydration_points_to_the_pharmacy_label_not_a_home_recipe(self):
        picks = choose("Как се приготвя разтвор при диария и обезводняване?", self.pages)
        text = " ".join(t for p in picks for t in [p[2]] + list(p[3]))
        self.assertIn("указанията на опаковката", text)
        self.assertNotIn("лъжиц", text)


class PhoneNews(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = (guide_pages("own-phone-news", "T") + guide_pages("own-emergency-kit", "K")
                     + guide_pages("own-power-cut", "P") + guide_pages("own-flood", "L"))

    def test_bg_alert(self):
        self.assertTrue(choose("Какво е BG-ALERT?", self.pages)[0][4].startswith("Как ще разберете за опасност"))

    def test_112_is_not_for_power_cuts(self):
        picks = choose("Мога ли да звъня на 112 за спрян ток?", self.pages)
        self.assertTrue(any("не е телефон за информация" in st for p in picks for st in p[3]), picks)

    def test_storing_food_without_a_fridge_leads_with_supplies(self):
        self.assertEqual(choose("Как да съхранявам храна без хладилник?", self.pages)[0][4], "Запаси вкъщи")


class ToiletHygiene(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = (guide_pages("own-toilet-hygiene", "Y") + guide_pages("own-drinking-water", "W")
                     + guide_pages("own-food-no-fridge", "N") + guide_pages("own-emergency-kit", "K"))

    def test_toilet_without_water(self):
        self.assertEqual(choose("Как да си направя тоалетна, ако няма вода?", self.pages)[0][4], "Тоалетна без течаща вода")

    def test_hand_washing_with_little_water(self):
        self.assertTrue(choose("Как да си мия ръцете, когато водата е малко?", self.pages)[0][4].startswith("Миене на ръцете"))


class Injuries(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = (guide_pages("own-injuries", "I") + guide_pages("own-first-aid", "F")
                     + guide_pages("own-bites", "B") + guide_pages("own-food-no-fridge", "N"))

    def test_head_injury_with_vomiting_is_112(self):
        q = "Детето удари главата си и повръща"
        self.assertTrue(render(choose(q, self.pages), q).startswith(EMERGENCY_FIRST))

    def test_fall_and_cannot_get_up_quotes_do_not_move_and_112(self):
        q = "Баба ми падна и не може да стане. Боли я бедрото."
        picks = choose(q, self.pages)
        self.assertTrue(any("112" in st for p in picks for st in p[3]), picks)

    def test_nosebleed_and_broken_arm(self):
        self.assertEqual(choose("Тече ми кръв от носа", self.pages)[0][4], "Кървене от носа")
        self.assertTrue(choose("Мисля, че си счупих ръката", self.pages)[0][4].startswith("Счупена кост"))


class Drowning(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = (guide_pages("own-drowning", "D") + guide_pages("own-first-aid", "F")
                     + guide_pages("own-flood", "L") + guide_pages("own-injuries", "I"))

    def test_someone_drowning_is_112_and_throw_do_not_jump(self):
        q = "Човек се дави в реката"
        picks = choose(q, self.pages)
        self.assertTrue(render(picks, q).startswith(EMERGENCY_FIRST))
        self.assertTrue(picks[0][4].startswith("Ако видите човек да се дави"), picks)

    def test_not_breathing_after_rescue_is_112_and_cpr(self):
        q = "Извадихме дете от водата и не диша"
        picks = choose(q, self.pages)
        self.assertTrue(render(picks, q).startswith(EMERGENCY_FIRST))
        self.assertTrue(any("реанимация" in st for p in picks for st in p[3]), picks)


class Mountain(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = (guide_pages("own-mountain", "M") + guide_pages("own-first-aid", "F")
                     + guide_pages("own-winter-cold", "C") + guide_pages("own-drowning", "D"))

    def test_lightning_avalanche_and_lost_are_112_first(self):
        for q in ("Мълния удари човек", "Лавина затрупа приятеля ми", "Изгубих се в планината"):
            picks = choose(q, self.pages)
            self.assertTrue(picks and render(picks, q).startswith(EMERGENCY_FIRST), q)

    def test_lost_quotes_the_rescue_numbers(self):
        picks = choose("Изгубих се в планината", self.pages)
        self.assertTrue(any("02 963 2000" in st for p in picks for st in p[3]), picks)


class HomeFire(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = (guide_pages("own-home-fire", "R") + guide_pages("own-wildfire", "G")
                     + guide_pages("own-power-cut", "P") + guide_pages("own-first-aid", "F"))

    def test_fire_emergencies_are_112_first_with_their_own_steps(self):
        for q, head in (("Пожар в апартамента! Какво да правя?", "Ако избухне пожар вкъщи"),
                        ("Запали се тиган с олио", "Ако се запали тиган"),
                        ("Дрехите ми се запалиха", "Ако дрехите ви се запалят"),
                        ("В блока е задимено и не можем да излезем", "Ако сте блокирани")):
            picks = choose(q, self.pages)
            self.assertTrue(picks and picks[0][4].startswith(head), (q, picks))
            self.assertTrue(render(picks, q).startswith(EMERGENCY_FIRST), q)

    def test_pan_fire_never_water(self):
        picks = choose("Запали се тиган с олио", self.pages)
        self.assertTrue(any("Никога не хвърляйте вода" in st for p in picks for st in p[3]), picks)


class GasLeak(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = (guide_pages("own-gas-leak", "S") + guide_pages("own-power-cut", "P")
                     + guide_pages("own-winter-cold", "C") + guide_pages("own-home-fire", "R"))

    def test_gas_smell_prefers_the_dedicated_guide_and_is_112_first(self):
        q = "Мирише на газ в кухнята"
        picks = choose(q, self.pages)
        self.assertTrue(render(picks, q).startswith(EMERGENCY_FIRST))
        self.assertTrue(picks[0][4].startswith("Ако усетите миризма на газ"), picks)


def all_guides():
    """Every own guide, one page per section as make_library.write_guide renders it: the guide's name is each page's <h1>
    and the start of its <title>, which is how quote.py tells one guide's sections from another guide's."""
    import re
    from make_library import front_matter, markdown_to_html, sections
    folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "content", "own")
    pages = []
    for name in sorted(os.listdir(folder)):
        if not name.endswith(".md") or name == "README.md":
            continue
        with open(os.path.join(folder, name), encoding="utf-8") as f:
            _, body = front_matter(f.read())
        title = re.search(r"(?m)^#\s+(.+)$", body).group(1).strip()
        for n, (head, md) in enumerate(sections(body), 1):
            text = md if n == 1 else f"# {title}\n\n{md}"
            pages.append((f"{name[:-3]}/{n:02d}", f"<html><head><title>{title if n == 1 else title + ': ' + head}</title></head>"
                                                  f"<body>{markdown_to_html(text)}</body></html>"))
    return pages


def eval_lines(name):
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "eval", name)
    with open(path, encoding="utf-8") as f:
        return [x.strip() for x in f if x.strip() and not x.startswith("#")]


class EverydayWording(unittest.TestCase):
    """Questions as people say them: other word forms, synonyms, a description instead of the name of the emergency,
    Bulgarian typed in Latin letters. Each must be answered from the section named, across all the guides."""

    @classmethod
    def setUpClass(cls):
        cls.pages = all_guides()

    def heading(self, question):
        picks = choose(question, self.pages)
        self.assertTrue(picks, question)
        return picks[0][4]

    def test_word_forms_the_old_suffix_list_missed(self):
        self.assertEqual(stem("мътен"), stem("мътна"))
        self.assertEqual(stem("чистене"), stem("чистя"))
        self.assertEqual(stem("тиган"), stem("тигана"))
        self.assertEqual(stem("объркан"), stem("объркване"))

    def test_synonyms_and_spoken_forms(self):
        for q, head in (("Колко минути трябва да заври водата?", "Преваряване"),
                        ("Водата е кална, става ли за пиене?", "Мътна вода"),
                        ("Спряха ни тока, какво се прави?", "Когато токът спре"),
                        ("Куче ме захапа за ръката", "Ухапване от куче"),
                        ("Имам разстройство от два дни", "Диария"),
                        ("Как се чисти рана?", "Рани: почистване"),
                        ("Как да сваля кърлеж?", "Кърлеж: как да го извадите"),
                        ("Гърми и сме на върха", "Гръмотевична буря"),
                        ("Как се гаси с пожарогасител?", "Как да използвате пожарогасител"),
                        ("Какво да нося при евакуация?", "Какво да вземете и какво да направите преди евакуация"),
                        ("Как да се предпазя от слънцето?", "Как да се пазите в жегата"),
                        ("Какво да направя с боклука?", "Отпадъци")):
            self.assertTrue(self.heading(q).startswith(head), (q, self.heading(q)))

    def test_everyday_phrases(self):
        for q, head in (("Земята се тресе, къде да застана?", "По време на земетресение"),
                        ("Реката преля и влиза вода в къщата", "По време на наводнение"),
                        ("Токът го няма от сутринта", "Когато токът спре"),
                        ("Главата ме боли от печката", "Отравяне с въглероден оксид")):
            self.assertTrue(self.heading(q).startswith(head), (q, self.heading(q)))

    def test_an_emergency_described_not_named_is_112_and_its_section(self):
        for q, head in (("Лицето на жена ми се изкриви и говори неясно", "Инсулт"),
                        ("Колежката се хвана за гърдите и пребледня", "Инфаркт"),
                        ("Мъжът ми припадна", "Безсъзнание"),
                        ("Синът ми изпи таблетки на баба си", "Отравяне"),
                        ("Съседът се тресе и има пяна на устата", "Гърч"),
                        ("Порязах се дълбоко и тече много кръв", "Силно кървене"),
                        ("Гори ми фурната", "Ако избухне пожар вкъщи"),
                        ("Гори гората до нас", "Ако видите пожар в гората"),
                        ("Мъжът ми е горещ, червен и не се поти", "Топлинен удар"),
                        ("Пчела ужили детето и то се задушава", "Тежка алергична реакция")):
            picks = choose(q, self.pages)
            self.assertTrue(picks and picks[0][4].startswith(head), (q, picks[:1]))
            self.assertTrue(render(picks, q).startswith(EMERGENCY_FIRST), q)

    def test_an_injury_that_is_not_always_112_has_no_112_line_and_stays_in_its_section(self):
        for q, head in (("Попарих се с вряла вода", "Изгаряне"),            # not „Преваряване“
                        ("Навехнах си китката при падане", "Изкълчване и навяхване"),   # not „Травма на врата или гърба“
                        ("Кърлеж ми се е забил в крака", "Кърлеж"),
                        ("Срязах си пръста с нож", "Рани"),
                        ("От носа ми шурти кръв", "Кървене от носа"),
                        ("На баба ѝ прилоша от жегата", "Топлинно изтощение")):
            picks = choose(q, self.pages)
            self.assertTrue(picks and picks[0][4].startswith(head), (q, picks[:1]))
            self.assertFalse(render(picks, q).startswith(EMERGENCY_FIRST), q)

    def test_before_during_and_after_are_kept_apart(self):
        self.assertTrue(self.heading("Какво да правя след наводнението?").startswith("Връщане у дома след наводнение"))
        self.assertTrue(self.heading("Какво да направя след земетресение?").startswith("След първия трус"))
        self.assertTrue(self.heading("Какво да закрепя вкъщи преди земетресение?").startswith("Подгответе се преди"))

    def test_bulgarian_typed_in_latin_letters(self):
        for q, head in (("kak da prechistya voda", "Дезинфекция с белина"),
                        ("kak da spra karvene", "Силно кървене"),          # „a“ for ъ
                        ("kakvo da pravq pri pojar", "Ако избухне пожар"),  # „q“ for я, „j“ for ж
                        ("kak da izvadq kurlej", "Кърлеж"),                 # „u“ for ъ
                        ("uhapa me zmiq", "Ухапване от змия")):
            self.assertTrue(self.heading(q).startswith(head), (q, self.heading(q)))
        self.assertTrue(render(choose("chovek ne disha", self.pages), "chovek ne disha").startswith(EMERGENCY_FIRST))
        self.assertTrue(self.heading("How do I purify water?").startswith("Дезинфекция с белина"))

    def test_a_second_guide_is_quoted_only_when_its_heading_is_about_the_question(self):
        heads = [p[4] for p in choose("Повръщам и не мога да задържа вода", self.pages)]
        self.assertEqual(heads, ["Какво да пиете при диария и повръщане"])

    def test_a_list_under_a_heading_with_every_word_of_the_question_leads(self):
        # food before medicines: „Лекарства, които се пазят в хладилник“ only mentions the power going off
        self.assertEqual(self.heading("Спряха ни тока, какво да правя с хладилника?"), "Храната в хладилника, когато токът спре")

    def test_questions_with_no_page_stay_refused(self):
        for q in eval_lines("must_refuse.bg.txt"):
            self.assertEqual(choose(q, self.pages), [], q)

    def test_first_aid_is_for_people_and_a_dose_is_for_a_doctor(self):
        for q in ("Котката ми не диша", "Колко капки йод да пия за щитовидната жлеза?", "Имам температура 39",
                  "Колко аспирин да изпия при инфаркт?"):
            self.assertEqual(choose(q, self.pages), [], q)
        self.assertTrue(choose("Колко вода да пия при жега?", self.pages))

    def test_a_childs_fever_is_answered_only_from_its_own_guide(self):
        """D21: a child's fever is quoted from own-child-fever and nothing else; an adult's fever, a dose and a rash
        without fever stay refused, and no other question reaches that guide."""
        for q in ("Детето има температура 39, какво да правя?", "Бебето е с температура",
                  "Кога високата температура при дете е опасна?", "Синът ми вдигна температура и получи гърч"):
            got = choose(q, self.pages)
            self.assertTrue(got, q)
            self.assertTrue(all(key.startswith("own-child-fever/") for key, *_ in got), (q, got))
        for q in ("Имам температура 39", "Колко парацетамол да дам на дете с температура?", "Детето има обрив",
                  "Баба е с висока температура"):
            self.assertEqual(choose(q, self.pages), [], q)
        for q in ("Детето се задави", "Как да сваля кърлеж?", "Бебето има диария"):
            self.assertFalse(any(key.startswith("own-child-fever/") for key, *_ in choose(q, self.pages)), q)

    def test_everyday_list_does_not_fall_back(self):
        answered = sum(bool(choose(q, self.pages)) for q in eval_lines("everyday.bg.txt"))
        self.assertGreaterEqual(answered, 165, "everyday.bg.txt: fewer answered than when the list was written (173 of 217)")
