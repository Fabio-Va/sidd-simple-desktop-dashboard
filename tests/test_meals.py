"""Prove della lista della spesa: python -m unittest discover tests"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import meals  # noqa: E402


def plan(**kw):
    base = {"people": [{"id": "a", "name": "Io"}, {"id": "b", "name": "Mamma"}], "plan": [], "batch": [],
            "packs": {}, "home": []}
    base.update(kw)
    return meals.normalize(base)


def ing(name, a, b, unit="g", aisle="dispensa", **kw):
    return {"name": name, "qty": {"a": a, "b": b}, "unit": unit, "aisle": aisle, **kw}


class Shopping(unittest.TestCase):
    def test_sums_people_and_days(self):
        m = plan(plan=[{"days": [0, 2], "slot": "pranzo", "dish": "Riso", "ingredients": [ing("riso", 100, 70)]},
                       {"days": [4], "slot": "cena", "dish": "Riso", "ingredients": [ing("Riso ", 80, 50)]}])
        [riso] = meals.shopping(m)
        self.assertEqual(riso["qty"], 2 * 170 + 130)

    def test_skips_free_meals_and_batch_ingredients_adds_batch(self):
        m = plan(plan=[{"days": [5], "slot": "cena", "dish": "Pizza", "free": True,
                        "ingredients": [ing("mozzarella", 100, 100, aisle="frigo")]},
                       {"days": [1], "slot": "pranzo", "dish": "Pasta e lenticchie",
                        "ingredients": [ing("pasta integrale", 100, 70),
                                        ing("lenticchie cotte", 150, 100, batch=True)]}],
                 batch=[{"name": "lenticchie secche", "qty": 300, "unit": "g", "aisle": "dispensa"}])
        names = {it["name"]: it["qty"] for it in meals.shopping(m)}
        self.assertEqual(names, {"pasta integrale": 170, "lenticchie secche": 300})

    def test_rounds_up_to_packs_only_same_unit(self):
        m = plan(plan=[{"days": [0, 1, 2, 3, 4, 5, 6], "slot": "colazione", "dish": "Yogurt",
                        "ingredients": [ing("yogurt greco", 250, 170, aisle="frigo"), ing("uova", 3, 2, unit="pz")]}],
                 packs={"Yogurt greco": {"size": 500, "unit": "g"}, "uova": {"size": 6, "unit": "pz"},
                        "riso": {"size": 1000, "unit": "g"}})
        items = {it["name"]: it for it in meals.shopping(m)}
        self.assertEqual(items["yogurt greco"]["qty"], 2940)
        self.assertEqual(items["yogurt greco"]["packs"], 6)
        self.assertEqual(items["uova"]["packs"], 6)  # 35 uova → 6 confezioni da 6
        m2 = plan(plan=[{"days": [0], "slot": "pranzo", "dish": "x", "ingredients": [ing("riso", 500, 500)]}],
                  packs={"riso": {"size": 1000, "unit": "g"}})
        self.assertEqual(meals.shopping(m2)[0]["packs"], 1)  # esattamente una confezione

    def test_home_items_flagged_and_left_out_of_text(self):
        m = plan(plan=[{"days": [0], "slot": "pranzo", "dish": "x",
                        "ingredients": [ing("olio extravergine", 10, 10, unit="ml"), ing("riso", 100, 70)]}],
                 home=["Olio  Extravergine"])
        items = meals.shopping(m)
        self.assertTrue(next(i for i in items if i["name"] == "olio extravergine")["home"])
        text = meals.shopping_text(items, {"dispensa": "Dispensa"})
        self.assertEqual(text, "DISPENSA\n- riso 170 g")

    def test_removed_person_not_counted(self):
        m = plan(plan=[{"days": [0], "slot": "pranzo", "dish": "x",
                        "ingredients": [{"name": "riso", "qty": {"a": 100, "z": 999}, "unit": "g"}]}])
        self.assertEqual(meals.shopping(m)[0]["qty"], 100)

    def test_grouped_by_aisle_order(self):
        m = plan(plan=[{"days": [0], "slot": "pranzo", "dish": "x",
                        "ingredients": [ing("riso", 1, 1), ing("mela", 1, 1, unit="pz", aisle="frutta"),
                                        ing("zucchine", 1, 1, aisle="verdura")]}])
        self.assertEqual([i["name"] for i in meals.shopping(m)], ["zucchine", "mela", "riso"])


class Icons(unittest.TestCase):
    def test_food(self):
        cases = {"riso": "🍚", "pasta integrale": "🍝", "petto di pollo": "🍗", "merluzzo": "🐟",
                 "passata di pomodoro": "🍅", "fiocchi d'avena": "🥣", "fiocchi di latte": "🧀",
                 "lenticchie cotte": "🫘", "uova": "🥚", "mele": "🍎", "melanzane": "🍆", "olio extravergine": "🫒",
                 "verdure per il forno (zucca, carote, cavolfiore)": "🥗", "frutta di stagione": "🍏",
                 "frutta secca": "🥜", "uvetta": "🍇", "peperoncino": "🌶️"}
        for name, emoji in cases.items():
            self.assertEqual(meals.food_icon(name), emoji, name)

    def test_unknown_uses_aisle(self):
        self.assertEqual(meals.food_icon("quinoa", "dispensa"), "🥫")
        self.assertEqual(meals.food_icon("quinoa"), "🍽️")

    def test_dish_first_food_wins(self):
        d = lambda dish, **kw: meals.dish_icon({"dish": dish, "slot": "cena", "ingredients": [], **kw})
        self.assertEqual(d("Merluzzo con patate e insalata"), "🐟")
        self.assertEqual(d("Pasta e fagioli"), "🍲")
        self.assertEqual(d("Gnocchi al ragù"), "🥟")
        self.assertEqual(d("Qualcosa", ingredients=[{"name": "tofu"}, {"name": "riso"}]), "🍚")
        self.assertEqual(d("Qualcosa"), "🌙")
        self.assertEqual(d("Pizza", free=True), "🍕")


class Format(unittest.TestCase):
    def test_fmt(self):
        self.assertEqual(meals.fmt_qty(670, "g"), "670 g")
        self.assertEqual(meals.fmt_qty(1250, "g"), "1,2 kg")  # arrotondato a un decimale
        self.assertEqual(meals.fmt_qty(1500, "ml"), "1,5 l")
        self.assertEqual(meals.fmt_qty(6, "pz"), "6 pz")
        it = {"name": "riso", "qty": 670, "unit": "g", "packs": 1, "pack_size": 1000}
        self.assertEqual(meals.item_text(it), "riso 670 g (1 × conf. da 1 kg)")

    def test_normalize_garbage(self):
        m = meals.normalize({"plan": [{"days": [9]}, "x", {"days": [1], "slot": "brunch",
                                                          "ingredients": [{"name": "pane", "qty": "80"}]}]})
        self.assertEqual(len(m["plan"]), 1)
        self.assertEqual(m["plan"][0]["slot"], "pranzo")
        self.assertEqual(m["people"][0]["name"], "Io")
        self.assertEqual(meals.normalize(None)["plan"], [])


if __name__ == "__main__":
    unittest.main()
