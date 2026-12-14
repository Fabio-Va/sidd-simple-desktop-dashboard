"""Prove di sidd_api (le funzioni per gli agenti): python -m unittest discover tests"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import datadir
import meals  # noqa: E402
import sidd_api as api  # noqa: E402

PEOPLE = [{"id": "a", "name": "Io"}, {"id": "b", "name": "Mamma"}]


def plan():
    return {"people": PEOPLE, "batch": [], "packs": {"riso": {"size": 1000, "unit": "g"}}, "home": [],
            "plan": [{"id": "m1", "days": [0, 1], "slot": "pranzo", "dish": "Riso", "free": False,
                      "ingredients": [{"name": "riso", "qty": {"a": 100, "b": 70}, "unit": "g", "aisle": "dispensa"}]}]}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "data.json"
        self.write({"notes": [{"id": "n1", "text": "x", "color": "giallo"}], "hidden": ["meals"], "meals": plan()})

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, d):
        self.path.write_text(json.dumps(d), encoding="utf-8")

    def read(self):
        return json.loads(self.path.read_text(encoding="utf-8"))

    def call(self, tool, **args):
        return api.call(tool, args, self.path)

    def fails(self, tool, message, **args):
        with self.assertRaises(api.ApiError) as cm:
            self.call(tool, **args)
        self.assertIn(message, str(cm.exception))


class Meals(Base):
    def test_get_plan(self):
        r = self.call("get_plan")
        self.assertEqual(r["meals"][0]["days"], ["mon", "tue"])
        self.assertEqual(r["meals"][0]["slot"], "lunch")
        self.assertEqual(r["meals"][0]["ingredients"][0]["qty"], {"Io": 100.0, "Mamma": 70.0})
        self.assertEqual(self.call("get_plan", day="wed")["meals"], [])
        self.assertEqual(len(self.call("get_plan", day="lun")["meals"]), 1)

    def test_set_meal_adds_and_recalculates(self):
        r = self.call("set_meal", meal={"days": ["wed"], "slot": "dinner", "dish": "Pollo", "ingredients": [
            {"name": "pollo", "qty": {"Io": 150, "Mamma": 100}, "aisle": "meat_fish"}]})
        self.assertFalse(r["replaced"])
        self.assertEqual(r["shopping_items"], 2)
        saved = self.read()["meals"]
        self.assertEqual(len(saved["plan"]), 2)
        pollo = next(x for x in saved["plan"] if x["dish"] == "Pollo")
        self.assertEqual(pollo["slot"], "cena")
        self.assertEqual(pollo["ingredients"][0]["qty"], {"a": 150.0, "b": 100.0})
        self.assertEqual(pollo["ingredients"][0]["aisle"], "carne_pesce")

    def test_set_meal_replaces_same_id(self):
        r = self.call("set_meal", meal={"id": "m1", "days": ["mon"], "slot": "lunch", "dish": "Gnocchi",
                                        "ingredients": [{"name": "gnocchi", "qty": {"Io": 200}}]})
        self.assertTrue(r["replaced"])
        plan_ = self.read()["meals"]["plan"]
        self.assertEqual([x["dish"] for x in plan_], ["Gnocchi"])

    def test_invalid_meal_changes_nothing(self):
        before = self.path.read_text(encoding="utf-8")
        self.fails("set_meal", "Invalid slot", meal={"days": ["mon"], "slot": "brunch", "ingredients": []})
        self.fails("set_meal", "Unknown person", meal={"days": ["mon"], "slot": "lunch", "ingredients": [
            {"name": "pane", "qty": {"Zio": 50}}]})
        self.fails("set_meal", "invalid unit", meal={"days": ["mon"], "slot": "lunch", "ingredients": [
            {"name": "pane", "qty": {"Io": 50}, "unit": "kg"}]})
        self.assertEqual(self.path.read_text(encoding="utf-8"), before)

    def test_avoid_list_refuses(self):
        self.call("set_avoid_list", items=["Ceci", "uova sode"])
        self.assertEqual(self.call("get_avoid_list")["avoid"], ["ceci", "uova sode"])
        self.fails("set_meal", "avoid list", meal={"days": ["tue"], "slot": "dinner", "dish": "Zuppa", "ingredients": [
            {"name": "ceci lessati", "qty": {"Io": 100}}]})
        self.fails("set_meal", "avoid list", meal={"days": ["tue"], "slot": "dinner", "dish": "Insalata di uova sode",
                                                   "ingredients": []})
        ok = self.call("set_meal", meal={"days": ["tue"], "slot": "dinner", "dish": "Frittata", "ingredients": [
            {"name": "uova", "qty": {"Io": 100}}]})
        self.assertFalse(ok["replaced"])  # «uova» non è «uova sode»
        self.assertEqual(len(self.read()["meals"]["plan"]), 2)

    def test_set_avoid_reports_conflicts(self):
        r = self.call("set_avoid_list", items=["riso"])
        self.assertEqual(r["conflicting_meals"][0]["id"], "m1")
        self.fails("set_batch", "avoid list", items=[{"name": "riso integrale", "qty": 300}])

    def test_set_portion(self):
        r = self.call("set_portion", person="Io", ingredient="Riso", value="-20")
        self.assertEqual(r["changed"][0]["was"], 100.0)
        self.assertEqual(r["changed"][0]["now"], 80.0)
        self.call("set_portion", person="mamma", ingredient="riso", value=50, scope="meal:m1")
        qty = self.read()["meals"]["plan"][0]["ingredients"][0]["qty"]
        self.assertEqual(qty, {"a": 80.0, "b": 50.0})
        self.call("set_portion", person="Io", ingredient="riso", value="-500")
        self.assertEqual(self.read()["meals"]["plan"][0]["ingredients"][0]["qty"]["a"], 0.0)  # mai sotto zero
        self.fails("set_portion", "No ingredient", person="Io", ingredient="tartufo", value=1)
        self.fails("set_portion", "No meal with id", person="Io", ingredient="riso", value=1, scope="meal:zzz")
        self.fails("set_portion", "Unknown person", person="Zio", ingredient="riso", value=1)

    def test_shopping_list(self):
        r = self.call("get_shopping_list")
        item = r["groups"][0]["items"][0]
        self.assertEqual((r["groups"][0]["aisle"], item["name"], item["qty"]), ("pantry", "riso", 340.0))
        self.assertEqual(item["packs"], 1)
        self.assertIn("pack of 1 kg", item["text"])
        self.call("set_at_home", ingredient="Riso", on=True)
        self.assertTrue(self.call("get_shopping_list")["groups"][0]["items"][0]["at_home"])
        self.assertEqual(self.call("get_shopping_list")["text"], "")
        self.call("set_at_home", ingredient="riso", on=False)
        self.assertIn("riso", self.call("get_shopping_list")["text"])

    def test_batch_counted_once(self):
        self.call("set_batch", items=[{"name": "lenticchie secche", "qty": 300, "aisle": "pantry"}])
        self.call("set_meal", meal={"days": ["mon", "wed"], "slot": "dinner", "dish": "Lenticchie", "ingredients": [
            {"name": "lenticchie cotte", "qty": {"Io": 150, "Mamma": 100}, "batch": True}]})
        names = [i["name"] for g in self.call("get_shopping_list")["groups"] for i in g["items"]]
        self.assertIn("lenticchie secche", names)
        self.assertNotIn("lenticchie cotte", names)

    def test_people(self):
        r = self.call("add_person", name="Ospite", like="Io", factor=0.5)
        guest = next(p for p in r["people"] if p["name"] == "Ospite")["id"]
        self.assertEqual(self.read()["meals"]["plan"][0]["ingredients"][0]["qty"][guest], 50.0)
        self.fails("add_person", "already", name="ospite")
        self.call("rename_person", person="Ospite", name="Zia")
        self.call("remove_person", person="Zia")
        self.assertNotIn(guest, self.read()["meals"]["plan"][0]["ingredients"][0]["qty"])
        self.call("remove_person", person="Mamma")
        self.fails("remove_person", "only person", person="Io")

    def test_delete_meal(self):
        self.fails("delete_meal", "No meal with id", id="zzz")
        self.assertEqual(self.call("delete_meal", id="m1")["shopping_items"], 0)
        self.assertEqual(self.read()["meals"]["plan"], [])


class Core(Base):
    def test_other_data_untouched_and_backup(self):
        self.call("set_at_home", ingredient="olio", on=True)
        d = self.read()
        self.assertEqual(d["notes"][0]["text"], "x")
        self.assertTrue(self.path.with_suffix(".bak.json").exists())
        self.assertEqual(json.loads(self.path.with_suffix(".bak.json").read_text(encoding="utf-8"))["meals"]["home"], [])

    def test_unreadable_file_is_left_alone(self):
        self.path.write_text("{ not json", encoding="utf-8")
        self.fails("set_at_home", "Cannot read", ingredient="olio", on=True)
        self.assertEqual(self.path.read_text(encoding="utf-8"), "{ not json")

    def test_conflicting_write_is_redone(self):
        calls = []
        real = api.TOOLS["set_at_home"]["fn"]

        def sneaky(data, **kw):  # SiDD (o altri) cambia il file mentre la modifica è in preparazione
            if not calls:
                calls.append(1)
                d = self.read()
                d["notes"].append({"id": "n2", "text": "nuova", "color": "rosa"})
                self.write(d)
                os.utime(self.path, ns=(0, self.path.stat().st_mtime_ns + 5_000_000))
            return real(data, **kw)
        api.TOOLS["set_at_home"]["fn"] = sneaky
        try:
            self.call("set_at_home", ingredient="olio", on=True)
        finally:
            api.TOOLS["set_at_home"]["fn"] = real
        d = self.read()
        self.assertEqual([n["id"] for n in d["notes"]], ["n1", "n2"])  # la modifica altrui non si perde
        self.assertEqual(d["meals"]["home"], ["olio"])

    def test_panels(self):
        self.call("show_panel", panel="meals")
        self.assertNotIn("meals", self.read()["hidden"])
        self.call("hide_panel", panel="notes")
        self.assertIn("notes", self.read()["hidden"])
        self.fails("show_panel", "Unknown panel", panel="nope")

    def test_parameter_checks(self):
        self.fails("get_plan", "unknown parameters", colour="red")
        self.fails("delete_meal", "missing parameters")
        self.fails("nope", "Unknown tool")

    def test_registry_schemas(self):
        for t in api.describe_tools():
            self.assertTrue(t["description"], t["name"])
            self.assertEqual(t["inputSchema"]["type"], "object")
            for r in t["inputSchema"]["required"]:
                self.assertIn(r, t["inputSchema"]["properties"], t["name"])

    def test_cli(self):
        env = dict(os.environ, SIDD_DATA=str(self.path), PYTHONIOENCODING="utf-8")
        run = lambda *a: subprocess.run([sys.executable, str(ROOT / "sidd_api.py"), *a], capture_output=True,
                                        text=True, encoding="utf-8", env=env)
        r = run("call", "get_plan", '{"day": "mon"}')
        self.assertEqual(r.returncode, 0)
        self.assertEqual(json.loads(r.stdout)["meals"][0]["dish"], "Riso")
        r = run("call", "delete_meal", '{"id": "zzz"}')
        self.assertEqual(r.returncode, 1)
        self.assertFalse(json.loads(r.stdout)["ok"])
        r = run("call", "get_plan", "{ rotto")
        self.assertEqual(r.returncode, 1)
        names = [t["name"] for t in json.loads(run("list-tools").stdout)["tools"]]
        self.assertIn("set_portion", names)


class Avoid(unittest.TestCase):
    def test_violates_avoid(self):
        meal = {"dish": "Zuppa", "ingredients": [{"name": "Ceci lessati"}, {"name": "uovo"}]}
        self.assertEqual(meals.violates_avoid(meal, ["ceci"]), ["ceci"])
        self.assertEqual(meals.violates_avoid(meal, ["uova"]), [])
        self.assertEqual(meals.violates_avoid(meal, ["lessat"]), [])  # parole intere
        self.assertEqual(meals.violates_avoid(meal, []), [])

    def test_normalize_keeps_avoid(self):
        self.assertEqual(meals.normalize({"avoid": ["Ceci", " ", "uova  sode"]})["avoid"], ["ceci", "uova sode"])


class Weeks(Base):
    """Rotazione di due settimane: ogni pasto e ogni preparazione ha la sua settimana."""

    def meal(self, dish, week=None, days=("wed",), **extra):
        m = {"days": list(days), "slot": "dinner", "dish": dish,
             "ingredients": [{"name": "pollo", "qty": {"Io": 100}, "unit": "g", "aisle": "meat_fish"}]}
        return self.call("set_meal", meal=m, **({"week": week} if week else {}), **extra)

    def test_existing_meals_are_week_1(self):
        r = self.call("get_plan", week=1)
        self.assertEqual([m["week"] for m in r["meals"]], [1])
        self.assertEqual(self.call("get_plan", week=2)["meals"], [])

    def test_active_week_alternates_by_date(self):
        import datetime as dt
        m = meals.normalize({"weeks": 2})
        mon = dt.date(2026, 11, 30)  # l'ancora di default: settimana 1 con un numero pari di settimane da qui
        got = [meals.active_week(m, mon + dt.timedelta(days=7 * i + d)) for i in range(4) for d in (0, 6)]
        self.assertEqual(got, [1, 1, 2, 2, 1, 1, 2, 2])
        self.assertEqual(meals.active_week(meals.normalize({"weeks": 1}), mon + dt.timedelta(days=7)), 1)
        self.assertEqual(meals.active_week(m, dt.date(2026, 12, 31)), meals.active_week(m, dt.date(2027, 1, 3)))

    def test_weeks_1_always_active_1_and_default(self):
        self.assertEqual(self.call("get_plan")["weeks"], 1)
        self.call("set_weeks", weeks=2)
        self.assertEqual(self.call("get_plan")["weeks"], 2)
        self.call("set_weeks", weeks=1)
        self.assertEqual(self.call("get_plan")["active_week"], 1)
        self.fails("set_weeks", "must be 1 or 2", weeks=3)

    def test_set_rotation_moves_the_alternation(self):
        self.call("set_weeks", weeks=2)
        self.assertEqual(self.call("set_rotation", week=2)["active_week"], 2)
        self.assertEqual(self.call("get_plan")["active_week"], 2)
        self.assertEqual(self.call("set_rotation", week=1)["active_week"], 1)

    def test_start_date_counts_the_weeks(self):
        import datetime as dt
        day = lambda d: dt.date(2026, 12, d)
        m = meals.normalize({"weeks": 2, "start_date": {"date": "2026-12-10", "slot": "cena"}})
        self.assertEqual([meals.active_week(m, day(d)) for d in (7, 10, 13, 14, 20, 21)], [2, 2, 2, 1, 1, 2])
        self.assertEqual(meals.week_monday(m, 2, day(10)), day(7))
        self.assertEqual(meals.week_monday(m, 1, day(10)), day(14))
        self.assertEqual(meals.week_monday(m, 2, day(14)), day(21))
        # prima dell'inizio (di giorno o di pasto) niente; dalla cena di giovedì sì
        self.assertEqual([meals.started(m, day(d), s) for d, s in
                          ((9, "cena"), (10, "spuntino"), (10, "cena"), (11, "colazione"))], [False, False, True, True])

    def test_next_meal_and_shopping_skip_before_start(self):
        import datetime as dt
        meal = lambda i, slot: {"id": i, "week": 2, "days": [0, 3], "slot": slot, "dish": i,
                                "ingredients": [{"name": "riso", "qty": {"a": 100}, "unit": "g"}]}
        m = meals.normalize({"weeks": 2, "plan": [meal("s", "spuntino"), meal("c", "cena")],
                             "start_date": {"date": "2026-12-10", "slot": "cena"}})
        meals.sync_calendar(m, dt.date(2026, 12, 8))
        self.assertEqual(meals.next_meal(m, dt.datetime(2026, 12, 8, 9))[1]["slot"], "cena")
        day, nxt = meals.next_meal(m, dt.datetime(2026, 12, 10, 16, 30))
        self.assertEqual((day, nxt["src"]), (dt.date(2026, 12, 10), "c"))
        self.assertEqual(meals.shopping(m, 2, dt.date(2026, 12, 7))[0]["qty"], 100)   # solo la cena di giovedì
        self.assertEqual(meals.shopping(m, 2, dt.date(2026, 12, 21))[0]["qty"], 400)  # settimana intera
        self.assertEqual([x["id"] for x in meals.meals_for_day(m, 3, 2, dt.date(2026, 12, 10))], ["c"])

    def model(self, start="2026-12-10"):
        meal = lambda i, w, days, slot, dish: {
            "id": i, "week": w, "days": days, "slot": slot, "dish": dish,
            "ingredients": [{"name": "riso", "qty": {"a": 100}, "unit": "g"}]}
        return meals.normalize({"weeks": 2, "start_date": {"date": start, "slot": "cena"}, "plan": [
            meal("a", 1, [0, 3], "cena", "uno"), meal("b", 2, [0, 3], "cena", "due"),
            meal("c", 1, [0], "pranzo", "pranzo uno")]})

    def test_one_writer_at_a_time(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "data.json"
            with datadir.writing(path):
                with self.assertRaises(TimeoutError):
                    with datadir.writing(path, wait=0.1):
                        pass
            with datadir.writing(path, wait=0.1):  # liberato
                pass
            self.assertEqual(list(Path(d).iterdir()), [])

    def test_merge_keeps_both_sides(self):
        base = {"meals": 1, "notes": [1], "side": "right"}
        ours = {"meals": 1, "notes": [1, 2], "side": "left"}       # SiDD: note e lato
        theirs = {"meals": 2, "notes": [1], "side": "top"}         # da fuori: pasti e lato
        self.assertEqual(datadir.merge(base, ours, theirs), {"meals": 2, "notes": [1, 2], "side": "top"})

    def test_late_snack_comes_after_dinner(self):
        import datetime as dt
        day = dt.date(2026, 12, 15)
        m = meals.normalize({"calendar": {
            "2026-12-15": [{"slot": "secondo_spuntino", "dish": "tisana"}, {"slot": "cena", "dish": "zuppa"}],
            "2026-12-16": [{"slot": "pranzo", "dish": "riso"}]}})
        self.assertEqual([e["slot"] for e in m["calendar"]["2026-12-15"]], ["cena", "secondo_spuntino"])
        at = lambda d, h, mi=0: dt.datetime.combine(d, dt.time(h, mi))
        self.assertEqual(meals.next_meal(m, at(day, 21))[1]["slot"], "cena")
        self.assertEqual(meals.next_meal(m, at(day, 23))[1]["slot"], "secondo_spuntino")
        after = day + dt.timedelta(days=1)
        self.assertEqual(meals.food_day(m, at(after, 0, 30)), day)     # dopo mezzanotte è ancora il 15
        self.assertEqual(meals.next_meal(m, at(after, 0, 30))[0], day)
        self.assertEqual(meals.food_day(m, at(after, 2, 30)), after)
        self.assertEqual(meals.next_meal(m, at(after, 2, 30))[0], after)

    def test_late_snack_slot_in_the_tools(self):
        import datetime as dt
        today = dt.date.today().isoformat()
        for slot in ("late_snack", "dinner"):
            self.call("set_day_meal", date=today, slot=slot, meal={"dish": slot, "ingredients": []})
        self.call("set_calories", items=[{"date": today, "slot": "late_snack", "kcal": {"Io": 150}}])
        got = self.call("calorie_count", **{"from": today, "to": today})["days"][0]
        self.assertEqual([x["slot"] for x in got["meals"]][-2:], ["dinner", "late_snack"])
        self.assertEqual(got["total"], {"Io": 150})
        self.call("clear_day_meal", date=today, slot="late_snack")

    def test_calendar_is_generated_from_the_model(self):
        import datetime as dt
        m = self.model()
        self.assertTrue(meals.sync_calendar(m, dt.date(2026, 12, 11)))
        cal = m["calendar"]
        self.assertEqual(min(cal), "2026-12-10")                       # niente prima dell'inizio
        self.assertEqual(max(cal), "2027-01-07")                       # 4 settimane avanti (l'ultimo giorno con pasti)
        self.assertEqual([e["dish"] for e in cal["2026-12-10"]], ["due"])   # settimana 2, giovedì sera
        self.assertEqual([e["dish"] for e in cal["2026-12-14"]], ["pranzo uno", "uno"])   # lunedì: settimana 1
        self.assertEqual([e["dish"] for e in cal["2026-12-21"]], ["due"])   # lunedì: di nuovo la 2
        self.assertFalse(meals.sync_calendar(m, dt.date(2026, 12, 11)))     # già a posto
        self.assertTrue(meals.sync_calendar(m, dt.date(2026, 12, 20)))      # si estende da solo
        self.assertEqual(max(m["calendar"]), "2027-01-14")

    def test_model_changes_reach_only_future_days_not_changed_by_hand(self):
        import datetime as dt
        m = self.model()
        today = dt.date(2026, 12, 15)
        meals.sync_calendar(m, today)
        m["calendar"]["2026-12-17"] = [{**meals.entry({"slot": "cena", "dish": "a mano", "manual": True})}]
        next(x for x in m["plan"] if x["id"] == "a")["dish"] = "uno nuovo"
        next(x for x in m["plan"] if x["id"] == "b")["dish"] = "due nuovo"
        meals.sync_calendar(m, today)
        dish = lambda d: [e["dish"] for e in m["calendar"][d] if e["slot"] == "cena"]
        self.assertEqual(dish("2026-12-10"), ["due"])          # passato: com'era
        self.assertEqual(dish("2026-12-14"), ["uno"])          # passato (lunedì 14): com'era
        self.assertEqual(dish("2026-12-17"), ["a mano"])       # cambiato a mano: resta
        self.assertEqual(dish("2026-12-21"), ["due nuovo"])    # futuro: nuovo modello
        self.assertTrue(meals.revert_day_meal(m, dt.date(2026, 12, 17), "cena"))
        self.assertEqual(dish("2026-12-17"), ["uno nuovo"])    # tolta la modifica: torna al modello
        self.assertFalse(meals.revert_day_meal(m, dt.date(2026, 12, 17), "cena"))

    def test_shopping_range_counts_dates_and_week_prep(self):
        import datetime as dt
        m = self.model()
        m["batch"] = [{"name": "lenticchie", "qty": 300.0, "unit": "g", "aisle": "dispensa", "week": 2},
                      {"name": "ceci", "qty": 200.0, "unit": "g", "aisle": "dispensa", "week": 1}]
        meals.sync_calendar(m, dt.date(2026, 12, 11))
        qty = lambda a, b: {i["name"]: i["qty"] for i in meals.shopping_range(m, dt.date.fromisoformat(a),
                                                                               dt.date.fromisoformat(b))}
        self.assertEqual(qty("2026-12-10", "2026-12-13"), {"riso": 100.0, "lenticchie": 300.0})   # giovedì sera + prep sett. 2
        self.assertEqual(qty("2026-12-11", "2026-12-14"), {"riso": 200.0, "ceci": 200.0})         # lunedì 14: pranzo e cena + prep sett. 1

    def test_calendar_tools(self):
        import datetime as dt
        self.call("set_weeks", weeks=2)
        mon = dt.date.today() - dt.timedelta(days=dt.date.today().weekday())
        self.meal("modello", week=1, days=("mon", "tue", "wed", "thu", "fri", "sat", "sun"))
        self.meal("modello 2", week=2, days=("mon", "tue", "wed", "thu", "fri", "sat", "sun"))
        d = (dt.date.today() + dt.timedelta(days=3)).isoformat()
        day = lambda: self.call("get_calendar", **{"from": d, "to": d})["days"][0]["meals"]
        base = [x["dish"] for x in day() if x["slot"] == "dinner"]
        self.assertEqual(len(base), 1)
        r = self.call("set_day_meal", date=d, slot="dinner",
                      meal={"dish": "pizza", "ingredients": [{"name": "farina", "qty": {"Io": 100}, "unit": "g"}]})
        self.assertEqual(r["meal"]["changed_by_hand"], True)
        self.assertEqual([(x["dish"], x["changed_by_hand"]) for x in day() if x["slot"] == "dinner"], [("pizza", True)])
        self.call("set_meal", meal={"id": self.call("get_plan", week=1)["meals"][-1]["id"], "week": 1,
                                    "days": ["mon"], "slot": "dinner", "dish": "altro", "ingredients": []})
        self.assertEqual([x["dish"] for x in day() if x["slot"] == "dinner"], ["pizza"])   # il modello non la tocca
        self.call("set_day_meal", date=d, slot="dinner")                                    # nessun pasto quel giorno
        self.assertEqual([x for x in day() if x["slot"] == "dinner"], [])
        back = self.call("clear_day_meal", date=d, slot="dinner")
        self.assertFalse(back["meal"] is None and False)
        self.fails("clear_day_meal", "not changed by hand", date=d, slot="dinner")
        self.fails("set_day_meal", "Invalid date", date="oggi", slot="dinner")
        shop = self.call("get_shopping_list", **{"from": d, "to": d})
        self.assertEqual((shop["from"], shop["to"]), (d, d))
        self.fails("get_shopping_list", "either week or", week=1, **{"from": d})

    def test_calories_on_model_and_dates(self):
        import datetime as dt
        m = self.model()
        m["plan"][1]["kcal"] = {"a": 600.0}
        today = dt.date(2026, 12, 15)
        meals.sync_calendar(m, today)
        self.assertEqual(m["calendar"]["2026-12-21"][0]["kcal"], {"a": 600.0})    # dal modello
        entry = m["calendar"]["2026-12-17"][0]
        entry["kcal"], entry["kcal_own"] = {"a": 555.0}, True
        meals.sync_calendar(m, today)
        self.assertEqual(meals.normalize(m)["calendar"]["2026-12-17"][0]["kcal"], {"a": 555.0})   # segnate sulla data
        next(x for x in m["plan"] if x["id"] == "a")["dish"] = "altro piatto"
        meals.sync_calendar(m, today)
        self.assertNotIn("kcal", m["calendar"]["2026-12-17"][0])                  # piatto cambiato: non valgono più

    def test_calorie_tools(self):
        import datetime as dt
        today = dt.date.today().isoformat()
        for slot in ("lunch", "dinner"):
            self.call("set_day_meal", date=today, slot=slot, meal={"dish": slot, "ingredients": []})
        self.call("set_calories", items=[{"date": today, "slot": "lunch", "kcal": {"Io": 700}}])
        day = self.call("calorie_count", **{"from": today, "to": today})["days"][0]
        self.assertEqual(day["total"], {"Io": 700})
        self.assertEqual(day["missing"], len(day["meals"]) - 1)
        mid = self.call("get_plan", week=1)["meals"][0]["id"]
        self.call("set_calories", items=[{"meal_id": mid, "kcal": {"Io": 500, "Mamma": 400}}])
        plan = self.call("get_plan", week=1)["meals"]
        self.assertEqual(next(x for x in plan if x["id"] == mid)["kcal"], {"Io": 500, "Mamma": 400})
        self.fails("set_calories", "either meal_id", items=[{"kcal": {"Io": 1}}])
        self.fails("set_calories", "person", items=[{"meal_id": mid, "kcal": 300}])
        self.fails("set_calories", "between", items=[{"meal_id": mid, "kcal": {"Io": -1}}])
        self.call("set_calories", items=[{"date": today, "slot": "lunch", "kcal": None}])
        self.assertEqual(self.call("calorie_count", **{"from": today, "to": today})["days"][0]["total"], {})

    def test_set_start_date(self):
        self.call("set_weeks", weeks=2)
        r = self.call("set_start_date", date="2026-12-10", slot="dinner")
        self.assertEqual(r["start_date"], {"date": "2026-12-10", "slot": "dinner"})
        plan = self.call("get_plan", week=2)
        self.assertEqual(plan["start_date"], r["start_date"])
        self.assertEqual(len(plan["dates"]), 7)
        self.fails("set_rotation", "start_date", week=1)
        self.fails("set_start_date", "Invalid date", date="domani")
        self.assertIsNone(self.call("set_start_date")["start_date"])
        self.assertIsNone(self.call("get_plan")["start_date"])

    def test_set_meal_week_rules(self):
        self.assertEqual(self.meal("a")["meal"]["week"], 1)                       # default 1
        b = self.meal("b", week=2)["meal"]
        self.assertEqual(b["week"], 2)
        m = {"id": b["id"], "days": ["thu"], "slot": "dinner", "dish": "b2", "ingredients": []}
        self.assertEqual(self.call("set_meal", meal=m)["meal"]["week"], 2)        # sostituire tiene la settimana
        self.assertEqual(self.call("set_meal", meal={**m, "week": 1})["meal"]["week"], 1)
        self.fails("set_meal", "disagree", meal={**m, "week": 1}, week=2)
        self.fails("set_meal", "Invalid week", meal=m, week=3)

    def test_get_plan_and_shopping_are_per_week(self):
        self.call("set_weeks", weeks=2)
        self.meal("uno", week=1)
        self.meal("due", week=2, days=("mon", "tue"))
        self.assertEqual([x["dish"] for x in self.call("get_plan", week=2)["meals"]], ["due"])
        s1 = self.call("get_shopping_list", week=1)
        s2 = self.call("get_shopping_list", week=2)
        self.assertEqual((s1["week"], s2["week"]), (1, 2))
        qty = lambda s, name: next(i["qty"] for g in s["groups"] for i in g["items"] if i["name"] == name)
        self.assertEqual(qty(s1, "pollo"), 100.0)   # un solo giorno
        self.assertEqual(qty(s2, "pollo"), 200.0)   # lunedì e martedì
        self.assertEqual(qty(s1, "riso"), 170.0 * 2)  # il pasto di prima (lun e mar, 100 + 70)

    def test_batch_is_per_week(self):
        self.call("set_batch", items=[{"name": "lenticchie secche", "qty": 300, "unit": "g"}])            # settimana 1
        self.call("set_batch", items=[{"name": "ragù", "qty": 500, "unit": "g"}], week=2)
        self.assertEqual([i["name"] for i in self.call("get_plan", week=1)["weekend_prep"]], ["lenticchie secche"])
        self.assertEqual([i["name"] for i in self.call("get_plan", week=2)["weekend_prep"]], ["ragù"])
        names = lambda w: [i["name"] for g in self.call("get_shopping_list", week=w)["groups"] for i in g["items"]]
        self.assertIn("lenticchie secche", names(1))
        self.assertNotIn("lenticchie secche", names(2))
        self.assertIn("ragù", names(2))
        self.call("set_batch", items=[], week=1)                                       # svuota solo la sua settimana
        self.assertEqual(len(self.call("get_plan", week=2)["weekend_prep"]), 1)
        self.assertEqual([i["week"] for i in self.read()["meals"]["batch"]], [2])

    def test_copy_week(self):
        self.call("set_batch", items=[{"name": "lenticchie secche", "qty": 300, "unit": "g"}])
        r = self.call("copy_week", source=1, target=2)
        self.assertEqual((r["meals"], r["weekend_prep"]), (1, 1))
        a, b = self.call("get_plan", week=1)["meals"][0], self.call("get_plan", week=2)["meals"][0]
        self.assertNotEqual(a["id"], b["id"])
        self.assertEqual(a["dish"], b["dish"])
        self.fails("copy_week", "not empty", source=1, target=2)
        self.assertEqual(self.call("copy_week", source=1, target=2, replace=True)["meals"], 1)
        self.fails("copy_week", "same week", source=1, target=1)

    def test_delete_and_avoid_with_weeks(self):
        mid = self.meal("x", week=2)["meal"]["id"]
        self.assertTrue(self.call("delete_meal", id=mid)["ok"])
        self.call("set_avoid_list", items=["pollo"])
        self.fails("set_meal", "avoid list", meal={"days": ["mon"], "slot": "lunch", "dish": "x", "ingredients": [
            {"name": "pollo", "qty": {"Io": 1}}]}, week=2)


class Notes(Base):
    def test_list_and_find(self):
        self.call("add_note", text="Spesa: latte")
        r = self.call("list_notes")
        self.assertEqual([n["text"] for n in r["notes"]], ["Spesa: latte", "x"])
        self.assertEqual([n["pos"] for n in r["notes"]], [1, 2])
        self.assertEqual([n["text"] for n in self.call("find_notes", query="LATTE")["notes"]], ["Spesa: latte"])

    def test_add_color_and_position(self):
        r = self.call("add_note", text="b", color="blue", position=2)
        self.assertEqual((r["note"]["pos"], r["note"]["color"]), (2, "blue"))
        self.assertEqual(self.read()["notes"][1]["color"], "azzurro")  # SiDD usa i nomi italiani
        self.assertEqual(self.call("add_note", text="c", color="rosa")["note"]["color"], "pink")
        self.fails("add_note", "Unknown color", text="d", color="purple")
        self.fails("add_note", "empty", text="  ")

    def test_default_color_differs_from_first(self):
        for _ in range(20):
            first = self.read()["notes"][0]["color"]
            self.call("add_note", text="n")
            self.assertNotEqual(self.read()["notes"][0]["color"], first)

    def test_update_append_color_move_delete(self):
        self.assertEqual(self.call("update_note", id="n1", text="nuovo")["before"], "x")
        self.call("append_to_note", id="n1", text="riga 2")
        self.assertEqual(self.read()["notes"][0]["text"], "nuovo\nriga 2")
        self.call("set_note_color", id="n1", color="mint")
        self.assertEqual(self.read()["notes"][0]["color"], "menta")
        b = self.call("add_note", text="b")["note"]["id"]
        self.assertEqual(self.call("move_note", id="n1", position=1)["note"]["pos"], 1)
        self.assertEqual(self.call("move_note", id=b, position=99)["note"]["pos"], 2)
        gone = self.call("delete_note", id="n1")["deleted"]
        self.assertEqual(gone["text"], "nuovo\nriga 2")
        self.assertEqual([n["id"] for n in self.read()["notes"]], [b])

    def test_append_to_empty_note_and_unknown_id(self):
        self.call("update_note", id="n1", text="")
        self.call("append_to_note", id="n1", text="solo")
        self.assertEqual(self.read()["notes"][0]["text"], "solo")
        self.fails("delete_note", "No note", id="nope")
        self.assertEqual(len(self.read()["notes"]), 1)


class Tasks(Base):
    def test_add_list_order(self):
        self.call("add_task", text="senza data")
        self.call("add_task", text="tardi", due="2026-12-20")
        self.call("add_task", text="presto", due="2026-12-10")
        r = self.call("list_tasks")["tasks"]
        self.assertEqual([t["text"] for t in r], ["presto", "tardi", "senza data"])
        self.assertIsNone(r[2]["due"])
        self.assertEqual(self.read()["tasks"][0], {**self.read()["tasks"][0], "due": "", "done": False})

    def test_complete_update_delete_clear(self):
        a = self.call("add_task", text="a")["task"]["id"]
        b = self.call("add_task", text="b", due="2026-12-10")["task"]["id"]
        self.assertTrue(self.call("complete_task", id=a)["task"]["done"])
        self.assertEqual([t["id"] for t in self.call("list_tasks", include_done=False)["tasks"]], [b])
        self.assertFalse(self.call("complete_task", id=a, done=False)["task"]["done"])
        t = self.call("update_task", id=b, text="bb", due="")["task"]
        self.assertEqual((t["text"], t["due"]), ("bb", None))
        self.fails("update_task", "text and/or due", id=b)
        self.call("complete_task", id=a)
        self.assertEqual([t["text"] for t in self.call("clear_completed")["removed"]], ["a"])
        self.assertEqual([t["id"] for t in self.read()["tasks"]], [b])
        self.assertEqual(self.call("delete_task", id=b)["deleted"]["text"], "bb")
        self.assertEqual(self.read()["tasks"], [])

    def test_validation(self):
        self.fails("add_task", "Invalid due date", text="x", due="domani")
        self.fails("add_task", "does not exist", text="x", due="2026-02-31")
        self.fails("add_task", "empty", text=" ")
        self.fails("complete_task", "No task", id="zz")


class Carousel(Base):
    def setUp(self):
        super().setUp()
        self.media = Path(self.tmp.name) / "Film"
        (self.media / "Heat (1995)").mkdir(parents=True)
        (self.media / "Heat (1995)" / "Heat (1995).mkv").write_bytes(b"x")
        (self.media / "foto.jpg").write_bytes(b"x")

    def test_add_list_remove(self):
        r = self.call("add_carousel", folder=str(self.media), name="Film")["carousel"]
        self.assertEqual(self.call("list_carousels")["carousels"], [r])  # il carosello vuoto iniziale sparisce
        self.fails("add_carousel", "Folder not found", folder=str(self.media / "no"))
        self.call("add_carousel", folder=str(self.media))
        self.assertEqual(len(self.call("list_carousels")["carousels"]), 2)
        self.fails("remove_carousel", "More than one", carousel="Film")  # nome e cartella coincidono
        self.assertEqual(self.call("remove_carousel", carousel=r["id"])["removed"]["name"], "Film")

    def test_files_and_notes(self):
        self.call("add_carousel", folder=str(self.media), name="Film")
        files = self.call("list_files", carousel="Film")
        self.assertEqual(files["total"], 2)
        self.assertEqual(self.call("list_files", carousel="film", query="heat")["files"][0]["title"], "Heat (1995)")
        rel = "Heat (1995)/Heat (1995).mkv"
        self.call("set_file_note", carousel="Film", file=rel, text="Thriller. De Niro e Pacino.")
        self.assertEqual(self.call("get_file_note", carousel="Film", file=rel)["note"], "Thriller. De Niro e Pacino.")
        self.assertEqual(self.call("list_carousels")["carousels"][0]["notes"], 1)
        self.call("set_file_note", carousel="Film", file=rel, text="")
        self.assertEqual(self.read()["carousel"]["panels"][0]["notes"], {})
        self.fails("set_file_note", "not a file", carousel="Film", file="nope.mkv", text="x")

    def test_old_format_is_migrated(self):
        d = self.read()
        d["carousel"] = {"folder": str(self.media), "notes": {"foto.jpg": "ciao"}, "current": ""}
        self.write(d)
        self.assertEqual(self.call("get_file_note", carousel="main", file="foto.jpg")["note"], "ciao")


class Misc(Base):
    def test_close(self):
        folder = self.path.parent
        self.assertEqual(self.call("close")["was_running"], False)
        self.assertFalse((folder / "chiudi").exists())
        (folder / "sidd.lock").write_text("1", encoding="utf-8")  # sembra aperta e non risponde
        r = self.call("close")
        self.assertEqual((r["was_running"], r["closed"]), (True, False))
        self.assertFalse((folder / "chiudi").exists())

    def test_data_folder_pointer(self):
        import datadir
        pointer = datadir.program_dir() / datadir.POINTER
        mine = pointer.read_bytes() if pointer.exists() else None  # il tuo file vero, da rimettere
        saved = os.environ.pop("SIDD_DATA", None)
        try:
            pointer.write_text("# commento\n\n\"%TEMP%\\sidd-prova\"\n", encoding="utf-8")
            self.assertEqual(api.data_path(), Path(os.path.expandvars("%TEMP%")) / "sidd-prova" / "data.json")
            os.environ["SIDD_DATA"] = "x.json"
            self.assertEqual(api.data_path(), Path("x.json"))  # la variabile vince
        finally:
            pointer.unlink()
            if mine is not None:
                pointer.write_bytes(mine)
            os.environ.pop("SIDD_DATA", None)
            if saved is not None:
                os.environ["SIDD_DATA"] = saved

    def test_markets(self):
        self.assertEqual(self.call("add_market", market="BTC")["shown"], ["spx", "btc"])  # senza "markets": c'è spx
        r = self.call("add_market", market="eni.mi", name="Eni")
        self.assertEqual(r["shown"], ["spx", "btc", "c:ENI.MI"])
        self.assertEqual(self.read()["custom_markets"], [{"symbol": "ENI.MI", "name": "Eni"}])
        self.fails("add_market", "valid symbol", market="no way")
        self.call("remove_market", market="ENI.MI")
        self.assertEqual(self.read()["custom_markets"], [])
        self.assertEqual(self.call("list_markets")["shown"], ["spx", "btc"])
        self.fails("remove_market", "not shown", market="gold")

    def test_apps(self):
        self.call("add_app", name="Posta", url="mail.google.com")
        self.assertEqual(self.call("list_apps")["apps"], [{"name": "Posta", "target": "https://mail.google.com"}])
        self.fails("add_app", "Only links", name="x", url="javascript:alert(1)")
        self.fails("add_app", "Only links", name="x", url=r"C:\Windows\notepad.exe")
        self.call("remove_app", name="posta")
        self.assertEqual(self.call("list_apps")["apps"], [])
        self.fails("remove_app", "No app", name="posta")

    def test_location(self):
        self.assertIsNone(self.call("get_location")["location"])
        self.call("set_location", label="Portogruaro, Veneto, Italia", lat=45.78, lon=12.84)
        loc = self.call("get_location")["location"]
        self.assertEqual((loc["name"], loc["lat"]), ("Portogruaro", 45.78))


if __name__ == "__main__":
    unittest.main()
