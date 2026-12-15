"""SiDD per gli agenti: funzioni con nomi inglesi che leggono e modificano i dati di SiDD (data.json).

Solo libreria standard, niente Qt. Ogni funzione sta nel registro TOOLS con una descrizione e uno schema dei
parametri (stessa forma di un tool MCP), da cui nascono la riga di comando e, volendo, un server MCP.

    python sidd_api.py list-tools
    python sidd_api.py close                             (chiude SiDD)
    python sidd_api.py call get_plan '{"day": "mon"}'
    python sidd_api.py call set_meal @meal.json          (testi lunghi o con virgolette: da file)

Stampa sempre JSON: {"ok": true, ...} oppure {"ok": false, "error": "..."} (codice di uscita 1).
Le scritture sono atomiche (file temporaneo + replace, versione precedente in data.bak.json) e si rifanno da
capo se data.json cambia mentre le si prepara; una alla volta (datadir.writing), anche rispetto a SiDD. SiDD, se è aperta, ricarica il file da sola.
Variabile SIDD_DATA = percorso di un data.json di prova.
"""
import datetime as dt
import json
import os
import random
import re
import shutil
import sys
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import datadir  # noqa: E402
import meals  # noqa: E402

PANELS = ["notes", "carousel", "calendar", "tasks", "meals", "weather", "market", "apps"]
DAY_NAMES = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6,
             "lun": 0, "mar": 1, "mer": 2, "gio": 3, "ven": 4, "sab": 5, "dom": 6}
DAY_LABELS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
SLOT_ALIASES = {"breakfast": "colazione", "lunch": "pranzo", "snack": "spuntino", "dinner": "cena",
                "late_snack": "secondo_spuntino"}
SLOT_LABELS = {v: k for k, v in SLOT_ALIASES.items()}
AISLE_ALIASES = {"vegetables": "verdura", "fruit": "frutta", "meat_fish": "carne_pesce", "fridge": "frigo",
                 "pantry": "dispensa", "frozen": "surgelati", "other": "altro"}
AISLE_LABELS = {v: k for k, v in AISLE_ALIASES.items()}


class ApiError(Exception):
    """Errore da riportare all'agente così com'è (messaggio chiaro, niente traceback)."""


# ---------------------------------------------------------------- dati
def data_path():
    if os.environ.get("SIDD_DATA"):
        return Path(os.environ["SIDD_DATA"])
    moved = datadir.override()  # sidd_dir.txt accanto al programma: cartella dati fuori da AppData
    if moved:
        return moved / "data.json"
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData/Roaming"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library/Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
    return base / "SiDD" / "data.json"


def load(path):
    """(dati, firma del file). La firma serve a accorgersi che il file è cambiato prima di scrivere."""
    if not path.exists():
        raise ApiError(f"SiDD data not found at {path}. Is SiDD installed and opened at least once?")
    try:
        stamp = path.stat().st_mtime_ns
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        raise ApiError(f"Cannot read {path}: {e}")
    if not isinstance(data, dict):
        raise ApiError(f"{path} has an unexpected format")
    return data, stamp


def save(path, data, stamp):
    """Scrive in modo atomico. False se nel frattempo il file è cambiato (si deve rifare da capo)."""
    tmp = path.with_suffix(".api.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        with datadir.writing(path):
            if path.stat().st_mtime_ns != stamp:
                tmp.unlink(missing_ok=True)
                return False
            try:
                shutil.copyfile(path, path.with_suffix(".bak.json"))
            except OSError:
                pass
            datadir.replace(tmp, path)
    except OSError as e:
        tmp.unlink(missing_ok=True)
        raise ApiError(f"Cannot write {path}: {e}")
    return True


# ---------------------------------------------------------------- registro
TOOLS = {}


def tool(description, params=None, required=(), write=False):
    """Registra una funzione fn(data, **args) -> dict. write=True: i dati modificati vengono salvati."""
    def wrap(fn):
        TOOLS[fn.__name__] = {"fn": fn, "write": write, "description": description,
                              "inputSchema": {"type": "object", "properties": params or {},
                                              "required": list(required), "additionalProperties": False}}
        return fn
    return wrap


CURRENT_PATH = None  # il data.json della chiamata in corso


def describe_tools():
    return [{"name": n, "description": t["description"], "inputSchema": t["inputSchema"], "writes": t["write"]}
            for n, t in TOOLS.items()]


def call(name, args=None, path=None):
    """Esegue un tool e restituisce il suo risultato (dict); ApiError se qualcosa non va."""
    if name not in TOOLS:
        raise ApiError(f"Unknown tool '{name}'. Use list-tools.")
    t, args = TOOLS[name], dict(args or {})
    schema = t["inputSchema"]
    unknown = set(args) - set(schema["properties"])
    if unknown:
        raise ApiError(f"{name}: unknown parameters: {', '.join(sorted(unknown))}")
    missing = [k for k in schema["required"] if k not in args]
    if missing:
        raise ApiError(f"{name}: missing parameters: {', '.join(missing)}")
    global CURRENT_PATH
    path = CURRENT_PATH = path or data_path()
    for _ in range(4):
        data, stamp = load(path)
        result = t["fn"](data, **args)
        if not t["write"] or save(path, data, stamp):
            return result
    raise ApiError("data.json keeps changing under us; try again in a moment")


# ---------------------------------------------------------------- aiuti per i pasti
def get_meals(data):
    """Il piano (modello) con il calendario aggiornato: si genera da solo, nei dati in memoria."""
    m = meals.normalize(data.get("meals"))
    meals.sync_calendar(m)
    return m


def put_meals(data, m):
    meals.sync_calendar(m)  # cambiare il modello aggiorna i giorni da oggi in poi
    data["meals"] = m


def parse_day(d):
    if isinstance(d, bool):
        raise ApiError(f"Invalid day {d!r}")
    if isinstance(d, int) and 0 <= d <= 6:
        return d
    if isinstance(d, str):
        k = d.strip().casefold()[:3]
        if k in DAY_NAMES:
            return DAY_NAMES[k]
        if k.isdigit() and 0 <= int(k) <= 6:
            return int(k)
    raise ApiError(f"Invalid day {d!r}: use mon..sun (or 0 = Monday .. 6 = Sunday)")


def parse_slot(s):
    s = str(s or "").strip().casefold()
    s = SLOT_ALIASES.get(s, s)
    if s not in meals.SLOTS:
        raise ApiError(f"Invalid slot {s!r}: use breakfast, lunch, snack, dinner or late_snack")
    return s


def parse_aisle(a):
    a = str(a or "other").strip().casefold()
    a = AISLE_ALIASES.get(a, a)
    if a not in meals.AISLES:
        raise ApiError(f"Invalid aisle {a!r}: use {', '.join(AISLE_ALIASES)}")
    return a


def find_person(m, ref):
    ref = str(ref).strip().casefold()
    for p in m["people"]:
        if p["id"].casefold() == ref or p["name"].casefold() == ref:
            return p
    names = ", ".join(p["name"] for p in m["people"])
    raise ApiError(f"Unknown person {ref!r}. People: {names}")


def parse_ingredient(i, m, where, single=False):
    if not isinstance(i, dict) or not str(i.get("name", "")).strip():
        raise ApiError(f"{where}: every ingredient needs a name")
    unit = i.get("unit", "g")
    if unit not in meals.UNITS:
        raise ApiError(f"{where}: invalid unit {unit!r} (use {', '.join(meals.UNITS)})")
    out = {"name": str(i["name"]).strip(), "unit": unit, "aisle": parse_aisle(i.get("aisle"))}
    q = i.get("qty")
    if single:
        if isinstance(q, bool) or not isinstance(q, (int, float)):
            raise ApiError(f"{where}: qty of {out['name']} must be a number")
        out["qty"] = float(q)
        return out
    if not isinstance(q, dict):
        raise ApiError(f"{where}: qty of {out['name']} must be an object {{person: amount}}")
    out["qty"] = {}
    for who, v in q.items():
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0:
            raise ApiError(f"{where}: qty of {out['name']} for {who} must be a number >= 0")
        out["qty"][find_person(m, who)["id"]] = float(v)
    if i.get("batch"):
        out["batch"] = True
    return out


WEEK = {"type": "integer", "enum": [1, 2], "description": "rotation week, 1 or 2"}


def parse_week(week, default):
    """1 o 2; se manca, `default` (None = la settimana in corso, calcolata dalla data)."""
    if week is None:
        return default
    if isinstance(week, bool) or week not in (1, 2, "1", "2"):
        raise ApiError(f"Invalid week {week!r}: use 1 or 2")
    return int(week)


def kcal_view(kcal, m):
    return {p["name"]: round(kcal[p["id"]]) for p in m["people"] if p["id"] in kcal}


def parse_kcal(value, m):
    """{id: kcal} da un numero (solo con una persona) o da {nome o id: kcal}."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if len(m["people"]) != 1:
            raise ApiError("More than one person eats: give kcal as {person: amount}")
        value = {m["people"][0]["id"]: value}
    if not isinstance(value, dict) or not value:
        raise ApiError("kcal must be a number or {person: amount}")
    out = {}
    for who, v in value.items():
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 < v < 20000:
            raise ApiError(f"kcal for {who} must be a number between 0 and 20000")
        out[find_person(m, who)["id"]] = float(v)
    return out


def meal_view(meal, m):
    names = {p["id"]: p["name"] for p in m["people"]}
    return {**({"kcal": kcal_view(meal["kcal"], m)} if meal.get("kcal") else {}),"id": meal["id"], "week": meal["week"], "days": [DAY_LABELS[d] for d in meal["days"]],
            "slot": SLOT_LABELS.get(meal["slot"], meal["slot"]), "dish": meal["dish"], "free": meal["free"],
            "ingredients": [{"name": i["name"], "unit": i["unit"], "aisle": AISLE_LABELS.get(i["aisle"], i["aisle"]),
                             "qty": {names[p]: v for p, v in i["qty"].items() if p in names},
                             **({"batch": True} if i.get("batch") else {})} for i in meal["ingredients"]]}


def parse_date(value, name="date"):
    try:
        return dt.date.fromisoformat(str(value))
    except ValueError:
        raise ApiError(f"Invalid {name} {value!r}: use YYYY-MM-DD")


def shopping_view(m, week=None, first=None, last=None):
    """Spesa di un intervallo di date del calendario o, con `week`, del modello di quella settimana."""
    if first is not None:
        items = meals.shopping_range(m, first, last)
        head = {"from": first.isoformat(), "to": last.isoformat()}
    else:
        week = week or meals.active_week(m)
        items = meals.shopping(m, week, meals.week_monday(m, week))
        head = {"week": week}
    groups = []
    for a in meals.AISLES:
        rows = [it for it in items if it["aisle"] == a]
        if rows:
            groups.append({"aisle": AISLE_LABELS[a], "items": [
                {"name": it["name"], "qty": round(it["qty"], 1), "unit": it["unit"],
                 "text": meals.item_text(it, "pack of"), "at_home": it["home"],
                 **({"packs": it["packs"], "pack_size": it["pack_size"]} if it.get("packs") else {})}
                for it in rows]})
    text = meals.shopping_text(items, {a: AISLE_LABELS[a] for a in meals.AISLES}, "pack of")
    return {**head, "groups": groups, "text": text, "items": sum(len(g["items"]) for g in groups),
            "at_home": sum(1 for it in items if it["home"])}


def entry_view(e, m, day):
    names = {p["id"]: p["name"] for p in m["people"]}
    return {**({"kcal": kcal_view(e["kcal"], m)} if e.get("kcal") else {}),
            "slot": SLOT_LABELS.get(e["slot"], e["slot"]), "time": meals.SLOT_TIME[e["slot"]].strftime("%H:%M"),
            "dish": e["dish"], "free": e["free"], "changed_by_hand": e["manual"],
            "ingredients": [{"name": i["name"], "unit": i["unit"], "aisle": AISLE_LABELS.get(i["aisle"], i["aisle"]),
                             "qty": {names[p]: v for p, v in i["qty"].items() if p in names},
                             **({"batch": True} if i.get("batch") else {})} for i in e["ingredients"]]}


def start_view(m):
    start = m["start_date"]
    return {"date": start["date"], "slot": SLOT_LABELS[start["slot"]]} if start else None


def check_avoid(meal, m):
    hit = meals.violates_avoid(meal, m["avoid"])
    if hit:
        raise ApiError(f"Refused: «{meal.get('dish') or 'this meal'}» contains foods on the avoid list: "
                       f"{', '.join(hit)}. Change the dish or use set_avoid_list.")


# ---------------------------------------------------------------- Meals
@tool("Read the meal plan of one week of the rotation (default: the current week, worked out from the date): "
      "people, meals (with ids), that week's weekend prep, foods already at home, avoid list. "
      "weeks says how many weeks the plan has (1 or 2); active_week is the one in progress today. "
      "start_date is when the diet begins (or null); dates are the calendar days of the returned week. "
      "All meals are listed, also those before the start (SiDD does not show them).",
      {"day": {"type": ["string", "integer"], "description": "only this day: mon..sun or 0..6"}, "week": WEEK})
def get_plan(data, day=None, week=None):
    m = get_meals(data)
    active = meals.active_week(m)
    week = parse_week(week, active)
    d = parse_day(day) if day is not None else None
    plan = [x for x in meals.week_meals(m, week) if d is None or d in x["days"]]
    plan.sort(key=lambda x: (min(x["days"]), meals.SLOTS.index(x["slot"])))
    return {"ok": True, "weeks": m["weeks"], "week": week, "active_week": active,
            "rotation_start": m["rotation_start"] or meals.ROTATION_DEFAULT.isoformat(),
            "start_date": start_view(m),
            "dates": {DAY_LABELS[i]: (meals.week_monday(m, week) + dt.timedelta(days=i)).isoformat()
                      for i in range(7)},
            "people": m["people"], "panel_visible": "meals" not in data.get("hidden", []),
            "meals": [meal_view(x, m) for x in plan],
            "weekend_prep": [{"name": i["name"], "qty": i["qty"], "unit": i["unit"],
                              "aisle": AISLE_LABELS[i["aisle"]]} for i in meals.week_batch(m, week)],
            "at_home": m["home"], "avoid": m["avoid"]}


MEAL_SCHEMA = {
    "type": "object", "required": ["days", "slot", "ingredients"],
    "properties": {
        "id": {"type": "string", "description": "id of an existing meal to replace; omit to add a new one"},
        "week": WEEK,
        "days": {"type": "array", "items": {"type": ["string", "integer"]}, "description": "mon..sun or 0..6"},
        "slot": {"type": "string", "enum": list(SLOT_ALIASES)},
        "dish": {"type": "string"}, "free": {"type": "boolean", "description": "free meal: shown, not on the list"},
        "ingredients": {"type": "array", "items": {"type": "object", "required": ["name", "qty"], "properties": {
            "name": {"type": "string"}, "qty": {"type": "object", "description": "{person name or id: amount}"},
            "unit": {"type": "string", "enum": meals.UNITS}, "aisle": {"type": "string", "enum": list(AISLE_ALIASES)},
            "batch": {"type": "boolean", "description": "comes from the weekend prep: not bought again"}}}}}}


@tool("Add a meal, or replace the one with the same id. Refused if it contains a food on the avoid list. "
      "The week is meal.week, else the week parameter, else the week of the meal being replaced, else 1. "
      "The shopping list of that week is recalculated by itself (see the returned count).",
      {"meal": MEAL_SCHEMA, "week": WEEK}, ["meal"], write=True)
def set_meal(data, meal, week=None):
    m = get_meals(data)
    if not isinstance(meal, dict):
        raise ApiError("meal must be an object")
    days = meal.get("days")
    if not isinstance(days, list) or not days:
        raise ApiError("meal.days must be a non-empty list (mon..sun)")
    dish = str(meal.get("dish") or "")
    in_meal, as_param = parse_week(meal.get("week"), None), parse_week(week, None)
    if in_meal and as_param and in_meal != as_param:
        raise ApiError(f"meal.week ({in_meal}) and week ({as_param}) disagree")
    mid = str(meal.get("id") or uuid.uuid4().hex[:10])
    idx = next((k for k, x in enumerate(m["plan"]) if x["id"] == mid), None)
    wk = in_meal or as_param or (m["plan"][idx]["week"] if idx is not None else 1)
    new = {"id": mid, "week": wk, "days": sorted({parse_day(d) for d in days}),
           "slot": parse_slot(meal.get("slot")), "dish": dish, "free": bool(meal.get("free")),
           "ingredients": [parse_ingredient(i, m, f"meal «{dish}»") for i in meal.get("ingredients", [])]}
    check_avoid(new, m)
    if meal.get("kcal") is not None:
        new["kcal"] = parse_kcal(meal["kcal"], m)
    if idx is None:
        m["plan"].append(new)
    else:
        m["plan"][idx] = new
    put_meals(data, m)
    return {"ok": True, "replaced": idx is not None, "meal": meal_view(new, m),
            "shopping_items": shopping_view(m, wk)["items"]}


@tool("Remove a meal from the plan.", {"id": {"type": "string"}}, ["id"], write=True)
def delete_meal(data, id):
    m = get_meals(data)
    meal = next((x for x in m["plan"] if x["id"] == id), None)
    if meal is None:
        raise ApiError(f"No meal with id {id}. Use get_plan to see the ids.")
    m["plan"].remove(meal)
    put_meals(data, m)
    return {"ok": True, "deleted": meal_view(meal, m), "shopping_items": shopping_view(m, meal["week"])["items"]}


@tool("Replace the weekend prep (pulses, ragù, gnocchi...) of one week: raw ingredients, counted once in that "
      "week's shopping list. The other week's prep is untouched. Default week: 1.",
      {"items": {"type": "array", "items": {"type": "object", "required": ["name", "qty"], "properties": {
          "name": {"type": "string"}, "qty": {"type": "number"}, "unit": {"type": "string", "enum": meals.UNITS},
          "aisle": {"type": "string", "enum": list(AISLE_ALIASES)}}}}, "week": WEEK}, ["items"], write=True)
def set_batch(data, items, week=None):
    m = get_meals(data)
    if not isinstance(items, list):
        raise ApiError("items must be a list")
    wk = parse_week(week, 1)
    new = [{**parse_ingredient(i, m, "weekend prep", single=True), "week": wk} for i in items]
    check_avoid({"ingredients": new}, m)
    m["batch"] = [i for i in m["batch"] if i["week"] != wk] + new
    put_meals(data, m)
    return {"ok": True, "week": wk, "weekend_prep": len(new), "shopping_items": shopping_view(m, wk)["items"]}


@tool("Mark a food as already at home (out of the shopping list) or put it back.",
      {"ingredient": {"type": "string"}, "on": {"type": "boolean", "description": "true = at home"}},
      ["ingredient", "on"], write=True)
def set_at_home(data, ingredient, on):
    m = get_meals(data)
    home = set(m["home"])
    home.add(meals.key(ingredient)) if on else home.discard(meals.key(ingredient))
    m["home"] = sorted(home)
    put_meals(data, m)
    return {"ok": True, "at_home": m["home"], "shopping_items": shopping_view(m)["items"]}


@tool("Change one person's portion of an ingredient, on a single meal or everywhere. value is the new amount, "
      "or a change when it starts with + or - (\"-20\" = 20 less).",
      {"person": {"type": "string"}, "ingredient": {"type": "string"},
       "value": {"type": ["number", "string"]},
       "scope": {"type": "string", "description": "\"all\" (default) or \"meal:<id>\""}},
      ["person", "ingredient", "value"], write=True)
def set_portion(data, person, ingredient, value, scope="all"):
    m = get_meals(data)
    pid = find_person(m, person)["id"]
    if isinstance(value, str):
        v = value.strip().replace(",", ".")
        try:
            amount, relative = float(v), v[:1] in "+-"
        except ValueError:
            raise ApiError(f"Invalid value {value!r}")
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        amount, relative = float(value), False
    else:
        raise ApiError(f"Invalid value {value!r}")
    if scope != "all" and not str(scope).startswith("meal:"):
        raise ApiError("scope must be \"all\" or \"meal:<id>\"")
    only = None if scope == "all" else scope[5:]
    if only is not None and not any(x["id"] == only for x in m["plan"]):
        raise ApiError(f"No meal with id {only}. Use get_plan to see the ids.")
    k, changed = meals.key(ingredient), []
    for meal in m["plan"]:
        if only is not None and meal["id"] != only:
            continue
        for ing in meal["ingredients"]:
            if meals.key(ing["name"]) == k:
                old = ing["qty"].get(pid, 0.0)
                ing["qty"][pid] = max(0.0, old + amount if relative else amount)
                if ing["qty"][pid] != old:
                    meal.get("kcal", {}).pop(pid, None)  # porzione cambiata: le calorie di prima non valgono più
                changed.append({"meal": meal["id"], "dish": meal["dish"], "was": old, "now": ing["qty"][pid]})
    if not changed:
        raise ApiError(f"No ingredient named {ingredient!r} " + ("in the plan" if only is None else f"in meal {only}"))
    put_meals(data, m)
    return {"ok": True, "changed": changed, "shopping_items": shopping_view(m)["items"]}


@tool("The shopping list for a range of dates of the meal calendar (default: the current week), grouped by aisle, "
      "rounded up to the pack size, with what is already at home marked. A week's weekend prep is counted when "
      "the range includes the first day of that week. Packs only: no prices. With week (1 or 2) and no dates it "
      "gives instead the list of that plan week, as in the model.",
      {"from": {"type": "string", "description": "YYYY-MM-DD"}, "to": {"type": "string", "description": "YYYY-MM-DD, included"},
       "week": WEEK})
def get_shopping_list(data, week=None, **kw):
    m = get_meals(data)
    a, b = kw.get("from"), kw.get("to")
    if week is not None and (a or b):
        raise ApiError("Use either week or from/to, not both")
    if week is not None:
        return {"ok": True, **shopping_view(m, parse_week(week, None))}
    first, last = meals.current_range(m)
    first, last = parse_date(a, "from") if a else first, parse_date(b, "to") if b else last
    if last < first or (last - first).days > 99:
        raise ApiError("The range must be 1 to 100 days, from <= to")
    return {"ok": True, **shopping_view(m, first=first, last=last)}


@tool("How many weeks the plan has: 1, or 2 in rotation (the current week alternates by date). Data of week 2 is "
      "kept when going back to 1.", {"weeks": {"type": "integer", "enum": [1, 2]}}, ["weeks"], write=True)
def set_weeks(data, weeks):
    m = get_meals(data)
    if isinstance(weeks, bool) or weeks not in (1, 2):
        raise ApiError("weeks must be 1 or 2")
    m["weeks"] = weeks
    put_meals(data, m)
    return {"ok": True, "weeks": weeks, "active_week": meals.active_week(m)}


@tool("Say which rotation week the current calendar week is (moves the alternation: next week will be the other "
      "one). Only matters with 2 weeks.", {"week": WEEK}, ["week"], write=True)
def set_rotation(data, week):
    m = get_meals(data)
    if m["start_date"]:
        raise ApiError("The rotation is counted from start_date: change it with set_start_date")
    start = meals.start_rotation(m, parse_week(week, 1))
    put_meals(data, m)
    return {"ok": True, "rotation_start": start, "active_week": meals.active_week(m)}


@tool("The meal calendar, day by day, for a range of dates (default: the current week, max 100 days). It is built "
      "from the plan (the model) following the rotation and starting at start_date, and extends itself. "
      "changed_by_hand marks meals changed for that date only. Days before start_date have no meals.",
      {"from": {"type": "string", "description": "YYYY-MM-DD (default: Monday of this week)"},
       "to": {"type": "string", "description": "YYYY-MM-DD, included (default: 6 days after from)"}})
def get_calendar(data, **kw):
    m = get_meals(data)
    a, b = kw.get("from"), kw.get("to")
    first = parse_date(a, "from") if a else meals.monday(dt.date.today())
    last = parse_date(b, "to") if b else first + dt.timedelta(days=6)
    if last < first or (last - first).days > 99:
        raise ApiError("The range must be 1 to 100 days, from <= to")
    days, today = [], dt.date.today()
    for n in range((last - first).days + 1):
        day = first + dt.timedelta(days=n)
        days.append({"date": day.isoformat(), "weekday": DAY_LABELS[day.weekday()], "today": day == today,
                     "rotation_week": meals.active_week(m, day),
                     "meals": [entry_view(e, m, day) for e in meals.day_meals(m, day)]})
    return {"ok": True, "from": first.isoformat(), "to": last.isoformat(), "start_date": start_view(m),
            "days": days}


@tool("Change the meal of one date and slot, only for that day (the plan/model is untouched and the day is "
      "marked changed_by_hand, so later plan changes do not overwrite it). meal has dish, free and ingredients "
      "like set_meal (no days/slot/week); meal null or omitted = nothing at that meal on that date. "
      "Refused if it contains a food on the avoid list or the date is before start_date.",
      {"date": {"type": "string", "description": "YYYY-MM-DD"},
       "slot": {"type": "string", "enum": list(SLOT_ALIASES)},
       "meal": {"type": ["object", "null"], "description": "{dish, free, ingredients: [...]} as in set_meal"}},
      ["date", "slot"], write=True)
def set_day_meal(data, date, slot, meal=None):
    m = get_meals(data)
    day, slot_key = parse_date(date), parse_slot(slot)
    start = meals.start_day(m)
    if start and day < start:
        raise ApiError(f"{day.isoformat()} is before the start of the diet ({start.isoformat()})")
    if meal is None:
        new = {"slot": slot_key, "dish": "", "free": False, "ingredients": [], "src": "", "manual": True,
               "removed": True}
    else:
        if not isinstance(meal, dict):
            raise ApiError("meal must be an object or null")
        dish = str(meal.get("dish") or "")
        new = {"slot": slot_key, "dish": dish, "free": bool(meal.get("free")), "src": "", "manual": True,
               "ingredients": [parse_ingredient(i, m, f"meal «{dish}»") for i in meal.get("ingredients", [])]}
        check_avoid(new, m)
        if meal.get("kcal") is not None:
            new["kcal"], new["kcal_own"] = parse_kcal(meal["kcal"], m), True
    entries = [e for e in m["calendar"].get(day.isoformat(), []) if e["slot"] != slot_key] + [new]
    m["calendar"][day.isoformat()] = sorted(entries, key=lambda e: meals.SLOTS.index(e["slot"]))
    put_meals(data, m)
    return {"ok": True, "date": day.isoformat(), "slot": SLOT_LABELS[slot_key],
            "meal": None if meal is None else entry_view(new, m, day)}


@tool("Undo the change made by hand to one date and slot: the meal goes back to what the plan (model) says.",
      {"date": {"type": "string", "description": "YYYY-MM-DD"}, "slot": {"type": "string", "enum": list(SLOT_ALIASES)}},
      ["date", "slot"], write=True)
def clear_day_meal(data, date, slot):
    m = get_meals(data)
    day, slot_key = parse_date(date), parse_slot(slot)
    if not meals.revert_day_meal(m, day, slot_key):
        raise ApiError(f"{day.isoformat()} {SLOT_LABELS[slot_key]} was not changed by hand")
    put_meals(data, m)
    back = next((e for e in meals.day_meals(m, day) if e["slot"] == slot_key), None)
    return {"ok": True, "date": day.isoformat(), "slot": SLOT_LABELS[slot_key],
            "meal": None if back is None else entry_view(back, m, day)}


@tool("Record the calories of meals (estimated by whoever makes the diet). Each item is {kcal, meal_id} for a meal "
      "of the plan/model (it shows on every later day of that meal) or {kcal, date, slot} for the meal of one date "
      "(past dates too; it stays until that day's dish or portions change). kcal is {person: amount}, or a number "
      "when only one person eats; null removes it. All items are saved, or none.",
      {"items": {"type": "array", "items": {"type": "object", "properties": {
          "kcal": {"type": ["number", "object", "null"]}, "meal_id": {"type": "string"},
          "date": {"type": "string", "description": "YYYY-MM-DD"},
          "slot": {"type": "string", "enum": list(SLOT_ALIASES)}}}}}, ["items"], write=True)
def set_calories(data, items):
    m = get_meals(data)
    if not isinstance(items, list) or not items:
        raise ApiError("items must be a non-empty list")
    for n, item in enumerate(items, 1):
        if not isinstance(item, dict) or "kcal" not in item:
            raise ApiError(f"item {n}: needs kcal and meal_id, or date and slot")
        kcal = None if item["kcal"] is None else parse_kcal(item["kcal"], m)
        if item.get("meal_id") and not (item.get("date") or item.get("slot")):
            target = next((x for x in m["plan"] if x["id"] == item["meal_id"]), None)
            if target is None:
                raise ApiError(f"item {n}: no meal with id {item['meal_id']}. Use get_plan to see the ids.")
            own = {}
        elif item.get("date") and item.get("slot") and not item.get("meal_id"):
            day, slot = parse_date(item["date"]), parse_slot(item["slot"])
            target = next((e for e in meals.day_meals(m, day) if e["slot"] == slot), None)
            if target is None:
                raise ApiError(f"item {n}: no meal at {SLOT_LABELS[slot]} on {day.isoformat()} in the calendar")
            own = {"kcal_own": True}
        else:
            raise ApiError(f"item {n}: give either meal_id, or date and slot")
        target.pop("kcal", None)
        target.pop("kcal_own", None)
        if kcal:
            target.update(kcal=kcal, **own)
    put_meals(data, m)
    return {"ok": True, "saved": len(items)}


@tool("Calorie count of the meal calendar for a range of dates (default: the current week): each meal with its "
      "recorded kcal (null = not recorded), the total of each day per person and how many meals still miss it.",
      {"from": {"type": "string", "description": "YYYY-MM-DD"},
       "to": {"type": "string", "description": "YYYY-MM-DD, included"}})
def calorie_count(data, **kw):
    m = get_meals(data)
    a, b = kw.get("from"), kw.get("to")
    first = parse_date(a, "from") if a else meals.monday(dt.date.today())
    last = parse_date(b, "to") if b else first + dt.timedelta(days=6)
    if last < first or (last - first).days > 99:
        raise ApiError("The range must be 1 to 100 days, from <= to")
    days, missing = [], 0
    for n in range((last - first).days + 1):
        day = first + dt.timedelta(days=n)
        entries = meals.day_meals(m, day)
        lacking = sum(1 for e in entries if not e.get("kcal"))
        missing += lacking
        days.append({"date": day.isoformat(), "total": kcal_view(meals.day_calories(entries), m), "missing": lacking,
                     "meals": [{"slot": SLOT_LABELS[e["slot"]], "dish": e["dish"],
                                "kcal": kcal_view(e["kcal"], m) if e.get("kcal") else None} for e in entries]})
    return {"ok": True, "from": first.isoformat(), "to": last.isoformat(), "missing": missing, "days": days}


@tool("Say when the diet begins: date and first meal. Rotation weeks are then counted from there (week 1 starts "
      "on the first Monday on or after the date; the days before that Monday are week 2), and meals before the "
      "start are not shown or bought. Omit date to remove it.",
      {"date": {"type": "string", "description": "YYYY-MM-DD"},
       "slot": {"type": "string", "enum": list(SLOT_ALIASES), "description": "first meal (default breakfast)"}},
      write=True)
def set_start_date(data, date=None, slot=None):
    m = get_meals(data)
    if date:
        try:
            day = dt.date.fromisoformat(str(date))
        except ValueError:
            raise ApiError(f"Invalid date {date!r}: use YYYY-MM-DD")
        m["start_date"] = {"date": day.isoformat(), "slot": parse_slot(slot or "colazione")}
    else:
        m["start_date"] = None
    put_meals(data, m)
    return {"ok": True, "start_date": start_view(m), "active_week": meals.active_week(m)}


@tool("Copy all meals and the weekend prep of one week into the other (new ids), to start a rotation from a "
      "week already planned. Refused if the target week has meals, unless replace is true.",
      {"source": WEEK, "target": WEEK, "replace": {"type": "boolean"}}, ["source", "target"], write=True)
def copy_week(data, source, target, replace=False):
    m = get_meals(data)
    src, dst = parse_week(source, None), parse_week(target, None)
    if src == dst:
        raise ApiError("source and target are the same week")
    if (meals.week_meals(m, dst) or meals.week_batch(m, dst)) and not replace:
        raise ApiError(f"Week {dst} is not empty: pass replace=true to overwrite it")
    m["plan"] = [x for x in m["plan"] if x["week"] != dst] + [
        {**json.loads(json.dumps(x)), "id": uuid.uuid4().hex[:10], "week": dst} for x in meals.week_meals(m, src)]
    m["batch"] = [i for i in m["batch"] if i["week"] != dst] + [
        {**i, "week": dst} for i in meals.week_batch(m, src)]
    put_meals(data, m)
    return {"ok": True, "meals": len(meals.week_meals(m, dst)), "weekend_prep": len(meals.week_batch(m, dst)),
            "shopping_items": shopping_view(m, dst)["items"]}


@tool("Add a person who eats. like + factor copies the portions of another person, scaled (once; "
      "afterwards they are independent).",
      {"name": {"type": "string"}, "like": {"type": "string", "description": "copy the portions of this person"},
       "factor": {"type": "number", "description": "scale for the copied portions (default 1)"}}, ["name"], write=True)
def add_person(data, name, like=None, factor=1.0):
    m = get_meals(data)
    name = str(name).strip()
    if not name:
        raise ApiError("name is empty")
    if any(p["name"].casefold() == name.casefold() for p in m["people"]):
        raise ApiError(f"{name} is already in the list")
    pid = uuid.uuid4().hex[:6]
    m["people"].append({"id": pid, "name": name})
    if like is not None:
        src = find_person(m, like)["id"]
        for ing in [i for x in m["plan"] for i in x["ingredients"]]:
            if src in ing["qty"]:
                ing["qty"][pid] = round(ing["qty"][src] * float(factor), 1)
    put_meals(data, m)
    return {"ok": True, "people": m["people"], "shopping_items": shopping_view(m)["items"]}


@tool("Rename a person (portions are kept).", {"person": {"type": "string"}, "name": {"type": "string"}},
      ["person", "name"], write=True)
def rename_person(data, person, name):
    m = get_meals(data)
    p = find_person(m, person)
    if not str(name).strip():
        raise ApiError("name is empty")
    p["name"] = str(name).strip()
    put_meals(data, m)
    return {"ok": True, "people": m["people"]}


@tool("Remove a person and their portions (the last person cannot be removed).", {"person": {"type": "string"}},
      ["person"], write=True)
def remove_person(data, person):
    m = get_meals(data)
    p = find_person(m, person)
    if len(m["people"]) == 1:
        raise ApiError("Cannot remove the only person")
    m["people"].remove(p)
    for ing in [i for x in m["plan"] for i in x["ingredients"]]:
        ing["qty"].pop(p["id"], None)
    put_meals(data, m)
    return {"ok": True, "people": m["people"], "shopping_items": shopping_view(m)["items"]}


@tool("Foods that must not appear in the plan (allergies, things nobody eats).")
def get_avoid_list(data):
    return {"ok": True, "avoid": get_meals(data)["avoid"]}


@tool("Replace the avoid list. set_meal and set_batch refuse anything that contains these foods (whole words). "
      "Meals already in the plan are not changed: the result lists those that conflict.",
      {"items": {"type": "array", "items": {"type": "string"}}}, ["items"], write=True)
def set_avoid_list(data, items):
    m = get_meals(data)
    if not isinstance(items, list):
        raise ApiError("items must be a list of foods")
    m["avoid"] = sorted({meals.key(i) for i in items if str(i).strip()})
    conflicts = [{"id": x["id"], "dish": x["dish"], "contains": hit} for x in m["plan"]
                 if (hit := meals.violates_avoid(x, m["avoid"]))]
    put_meals(data, m)
    return {"ok": True, "avoid": m["avoid"], "conflicting_meals": conflicts}


# ---------------------------------------------------------------- Note
# SiDD salva i colori con il nome italiano; qui si accettano anche quelli inglesi.
NOTE_COLORS = {"giallo": "yellow", "rosa": "pink", "menta": "mint", "azzurro": "blue"}
COLOR_ALIASES = {**{k: k for k in NOTE_COLORS}, **{v: k for k, v in NOTE_COLORS.items()},
                 "green": "menta", "red": "rosa", "orange": "giallo"}
COLOR_ENUM = sorted(COLOR_ALIASES)


def parse_color(c):
    k = COLOR_ALIASES.get(str(c).strip().casefold())
    if not k:
        raise ApiError(f"Unknown color {c!r}: use {', '.join(NOTE_COLORS.values())}")
    return k


def get_notes(data):
    notes = data.get("notes")
    if not isinstance(notes, list):
        notes = data["notes"] = []
    return notes


def note_view(notes, n):
    return {"pos": notes.index(n) + 1, "id": n.get("id"), "color": NOTE_COLORS.get(n.get("color"), "yellow"),
            "text": n.get("text", "")}


def find_note(notes, nid):
    for n in notes:
        if n.get("id") == nid:
            return n
    raise ApiError(f"No note with id {nid!r}. Use list_notes or find_notes to see the ids.")


def clamp_pos(notes, pos):
    return max(0, min(len(notes), int(pos) - 1))


ID = {"type": "string"}
TEXT = {"type": "string"}


@tool("All notes on the board, in order (pos 1 = top left). Colors: yellow, pink, mint, blue.")
def list_notes(data):
    notes = get_notes(data)
    return {"ok": True, "notes": [note_view(notes, n) for n in notes]}


@tool("Notes whose text contains the given words (case-insensitive).", {"query": TEXT}, ["query"])
def find_notes(data, query):
    notes, q = get_notes(data), str(query).casefold()
    return {"ok": True, "notes": [note_view(notes, n) for n in notes if q in n.get("text", "").casefold()]}


@tool("Add a note. Default: first position, a random color different from the first note's.",
      {"text": TEXT, "color": {"type": "string", "enum": COLOR_ENUM}, "position": {"type": "integer", "minimum": 1}},
      ["text"], write=True)
def add_note(data, text, color=None, position=1):
    notes = get_notes(data)
    if not str(text).strip():
        raise ApiError("The note is empty")
    if color:
        color = parse_color(color)
    else:
        last = notes[0].get("color") if notes else None
        color = random.choice([c for c in NOTE_COLORS if c != last] or list(NOTE_COLORS))
    n = {"id": uuid.uuid4().hex[:10], "text": str(text), "color": color}
    notes.insert(clamp_pos(notes, position), n)
    return {"ok": True, "note": note_view(notes, n)}


@tool("Replace the whole text of a note.", {"id": ID, "text": TEXT}, ["id", "text"], write=True)
def update_note(data, id, text):
    notes = get_notes(data)
    n = find_note(notes, id)
    before = n.get("text", "")
    n["text"] = str(text)
    return {"ok": True, "before": before, "note": note_view(notes, n)}


@tool("Add a line at the end of a note (use this for 'add X to the note Y').", {"id": ID, "text": TEXT},
      ["id", "text"], write=True)
def append_to_note(data, id, text):
    notes = get_notes(data)
    n = find_note(notes, id)
    old = n.get("text", "")
    n["text"] = (old.rstrip("\n") + "\n" + str(text)) if old.strip() else str(text)
    return {"ok": True, "note": note_view(notes, n)}


@tool("Change the color of a note.", {"id": ID, "color": {"type": "string", "enum": COLOR_ENUM}},
      ["id", "color"], write=True)
def set_note_color(data, id, color):
    notes = get_notes(data)
    n = find_note(notes, id)
    n["color"] = parse_color(color)
    return {"ok": True, "note": note_view(notes, n)}


@tool("Move a note to a position (1 = first, top left).", {"id": ID, "position": {"type": "integer", "minimum": 1}},
      ["id", "position"], write=True)
def move_note(data, id, position):
    notes = get_notes(data)
    n = find_note(notes, id)
    notes.remove(n)
    notes.insert(clamp_pos(notes, position), n)
    return {"ok": True, "note": note_view(notes, n)}


@tool("Delete a note for good. The result carries the deleted text so it can be recreated.", {"id": ID}, ["id"],
      write=True)
def delete_note(data, id):
    notes = get_notes(data)
    n = find_note(notes, id)
    view = note_view(notes, n)
    notes.remove(n)
    return {"ok": True, "deleted": view}


# ---------------------------------------------------------------- Task
def get_tasks(data):
    tasks = data.get("tasks")
    if not isinstance(tasks, list):
        tasks = data["tasks"] = []
    return tasks


def parse_due(due):
    """'' / None = nessuna scadenza; altrimenti AAAA-MM-GG."""
    if due in (None, ""):
        return ""
    s = str(due).strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        raise ApiError(f"Invalid due date {due!r}: use YYYY-MM-DD (or an empty string for none)")
    try:
        import datetime
        datetime.date.fromisoformat(s)
    except ValueError:
        raise ApiError(f"Invalid due date {due!r}: that day does not exist")
    return s


def task_view(t):
    return {"id": t.get("id"), "text": t.get("text", ""), "due": t.get("due") or None, "done": bool(t.get("done"))}


def find_task(tasks, tid):
    for t in tasks:
        if t.get("id") == tid:
            return t
    raise ApiError(f"No task with id {tid!r}. Use list_tasks to see the ids.")


@tool("Tasks, open ones first by due date, then the completed ones. include_done=false hides the completed.",
      {"include_done": {"type": "boolean"}})
def list_tasks(data, include_done=True):
    tasks = get_tasks(data)
    open_ = sorted((t for t in tasks if not t.get("done")), key=lambda t: t.get("due") or "9999")
    done = [t for t in tasks if t.get("done")] if include_done else []
    return {"ok": True, "tasks": [task_view(t) for t in open_ + done]}


@tool("Add a task, with an optional due date (YYYY-MM-DD).", {"text": TEXT, "due": {"type": "string"}}, ["text"],
      write=True)
def add_task(data, text, due=None):
    if not str(text).strip():
        raise ApiError("The task is empty")
    t = {"id": uuid.uuid4().hex[:10], "text": str(text).strip(), "due": parse_due(due), "done": False}
    get_tasks(data).append(t)
    return {"ok": True, "task": task_view(t)}


@tool("Mark a task done (or open again with done=false).", {"id": ID, "done": {"type": "boolean"}}, ["id"],
      write=True)
def complete_task(data, id, done=True):
    t = find_task(get_tasks(data), id)
    t["done"] = bool(done)
    return {"ok": True, "task": task_view(t)}


@tool("Change the text and/or the due date of a task (due '' removes the date).",
      {"id": ID, "text": TEXT, "due": {"type": "string"}}, ["id"], write=True)
def update_task(data, id, text=None, due=None):
    t = find_task(get_tasks(data), id)
    if text is None and due is None:
        raise ApiError("Give text and/or due")
    if text is not None:
        if not str(text).strip():
            raise ApiError("The task is empty")
        t["text"] = str(text).strip()
    if due is not None:
        t["due"] = parse_due(due)
    return {"ok": True, "task": task_view(t)}


@tool("Delete a task for good.", {"id": ID}, ["id"], write=True)
def delete_task(data, id):
    tasks = get_tasks(data)
    t = find_task(tasks, id)
    tasks.remove(t)
    return {"ok": True, "deleted": task_view(t)}


@tool("Remove all completed tasks.", write=True)
def clear_completed(data):
    tasks = get_tasks(data)
    gone = [task_view(t) for t in tasks if t.get("done")]
    data["tasks"] = [t for t in tasks if not t.get("done")]
    return {"ok": True, "removed": gone}


# ---------------------------------------------------------------- Carosello
def get_carousel(data):
    """Come carousel_data di SiDD: sempre almeno un pannello, con i campi al loro posto."""
    c = data.get("carousel")
    c = c if isinstance(c, dict) else {}
    panels = [p for p in c.get("panels", []) if isinstance(p, dict) and p.get("id")]
    if "folder" in c or "notes" in c:  # vecchio formato, un solo carosello
        panels.insert(0, {"id": "main", "folder": c.pop("folder", ""), "notes": c.pop("notes", {}),
                          "current": c.pop("current", "")})
    if not panels:
        panels = [{"id": "main"}]
    for p in panels:
        p.setdefault("name", "")
        p.setdefault("folder", "")
        p.setdefault("current", "")
        if not isinstance(p.get("notes"), dict):
            p["notes"] = {}
    c["panels"] = panels
    data["carousel"] = c
    return c


def find_carousel(data, ref):
    panels = get_carousel(data)["panels"]
    ref = str(ref).strip()
    hit = [p for p in panels if p["id"] == ref] or \
          [p for p in panels if ref.casefold() in (p["name"].casefold(), os.path.basename(p["folder"]).casefold())]
    if len(hit) != 1:
        names = ", ".join(f"{p['id']} ({p['name'] or os.path.basename(p['folder']) or 'empty'})" for p in panels)
        raise ApiError(f"{'No' if not hit else 'More than one'} carousel matches {ref!r}. Carousels: {names}")
    return hit[0]


def carousel_view(p):
    return {"id": p["id"], "name": p["name"], "folder": p["folder"], "notes": len(p["notes"]),
            "current": p["current"] or None}


CAROUSEL = {"type": "string", "description": "carousel id, name or folder name"}


@tool("The carousels (photo/video folders): id, name, folder, how many files have a note.")
def list_carousels(data):
    return {"ok": True, "carousels": [carousel_view(p) for p in get_carousel(data)["panels"]]}


@tool("Add a carousel on a folder of photos and videos (it must exist).",
      {"folder": {"type": "string"}, "name": {"type": "string"}}, ["folder"], write=True)
def add_carousel(data, folder, name=""):
    f = os.path.normpath(str(folder))
    if not os.path.isdir(f):
        raise ApiError(f"Folder not found: {f}")
    c = get_carousel(data)
    p = {"id": uuid.uuid4().hex[:8], "name": str(name).strip(), "folder": f, "notes": {}, "current": ""}
    if len(c["panels"]) == 1 and not c["panels"][0]["folder"] and not c["panels"][0]["notes"]:
        c["panels"] = []  # il carosello vuoto di partenza lascia il posto a questo
    c["panels"].append(p)
    return {"ok": True, "carousel": carousel_view(p)}


@tool("Remove a carousel. Its file notes are lost: the result says how many.", {"carousel": CAROUSEL}, ["carousel"],
      write=True)
def remove_carousel(data, carousel):
    p = find_carousel(data, carousel)
    get_carousel(data)["panels"].remove(p)
    return {"ok": True, "removed": carousel_view(p)}


@tool("Files of a carousel's folder (photos and videos, sorted) with their note, optionally filtered by text "
      "in the path. Large folders: use query and limit.",
      {"carousel": CAROUSEL, "query": {"type": "string"}, "limit": {"type": "integer", "minimum": 1}},
      ["carousel"])
def list_files(data, carousel, query="", limit=200):
    import media
    p = find_carousel(data, carousel)
    if not p["folder"] or not os.path.isdir(p["folder"]):
        raise ApiError("This carousel has no folder (or it is missing)")
    q = str(query).casefold()
    items = [i for i in media.scan(p["folder"]) if q in i["rel"].casefold()]
    out = [{"file": i["rel"], "kind": i["kind"], "title": media.title(i["rel"]), "note": p["notes"].get(i["rel"], "")}
           for i in items[:int(limit)]]
    return {"ok": True, "total": len(items), "files": out}


@tool("The note of one file of a carousel (empty if none).", {"carousel": CAROUSEL, "file": {"type": "string"}},
      ["carousel", "file"])
def get_file_note(data, carousel, file):
    p = find_carousel(data, carousel)
    return {"ok": True, "file": file, "note": p["notes"].get(file, "")}


@tool("Write the note of a file (path relative to the carousel folder, as list_files gives it). "
      "An empty text removes the note.", {"carousel": CAROUSEL, "file": {"type": "string"}, "text": TEXT},
      ["carousel", "file", "text"], write=True)
def set_file_note(data, carousel, file, text):
    import media
    p = find_carousel(data, carousel)
    file = str(file).replace("\\", "/")
    if not p["folder"] or not os.path.isdir(p["folder"]):
        raise ApiError("This carousel has no folder (or it is missing)")
    if file not in {i["rel"] for i in media.scan(p["folder"])}:
        raise ApiError(f"{file!r} is not a file of this carousel. Use list_files to see them.")
    before = p["notes"].get(file, "")
    if str(text).strip():
        p["notes"][file] = str(text)
    else:
        p["notes"].pop(file, None)
    return {"ok": True, "file": file, "before": before, "note": p["notes"].get(file, "")}


# ---------------------------------------------------------------- Mercati, app, meteo
BUILTIN_MARKETS = {"spx": "S&P 500", "ndx": "Nasdaq 100", "dji": "Dow Jones", "ftsemib": "FTSE MIB", "btc": "Bitcoin",
                   "gold": "Gold", "gsci": "Commodities (S&P GSCI)", "world": "MSCI World",
                   "spxt": "S&P 500 ex tech", "china": "China (Shanghai)", "em": "Emerging markets"}


@tool("Markets shown in the Markets panel, the built-in ones available and the custom symbols.")
def list_markets(data):
    custom = [c for c in data.get("custom_markets", []) if isinstance(c, dict) and c.get("symbol")]
    return {"ok": True, "shown": data.get("markets", ["spx"]), "available": BUILTIN_MARKETS,
            "custom": custom}


@tool("Show a market: a built-in key (see list_markets) or a Yahoo Finance symbol (e.g. AAPL, ENI.MI) with an "
      "optional display name.", {"market": {"type": "string"}, "name": {"type": "string"}}, ["market"], write=True)
def add_market(data, market, name=""):
    shown = data.setdefault("markets", ["spx"])
    key = str(market).strip()
    if key.casefold() in BUILTIN_MARKETS:
        key = key.casefold()
    else:
        sym = key.upper()
        if not re.fullmatch(r"[\^A-Z0-9.=\-]{1,20}", sym):
            raise ApiError(f"{market!r} is neither a built-in market nor a valid symbol")
        customs = data.setdefault("custom_markets", [])
        if not any(c.get("symbol") == sym for c in customs):
            customs.append({"symbol": sym, "name": str(name).strip() or sym})
        key = "c:" + sym
    if key not in shown:
        shown.append(key)
    return {"ok": True, "shown": shown}


@tool("Stop showing a market (a custom symbol is forgotten too).", {"market": {"type": "string"}}, ["market"],
      write=True)
def remove_market(data, market):
    key = str(market).strip()
    key = key.casefold() if key.casefold() in BUILTIN_MARKETS else "c:" + key.removeprefix("c:").upper()
    shown = data.get("markets", ["spx"])
    if key not in shown:
        raise ApiError(f"{market!r} is not shown. Use list_markets.")
    data["markets"] = [k for k in shown if k != key]
    if key.startswith("c:"):
        data["custom_markets"] = [c for c in data.get("custom_markets", []) if c.get("symbol") != key[2:]]
    return {"ok": True, "shown": data["markets"]}


def get_apps(data):
    apps = data.get("apps")
    if not isinstance(apps, list):
        apps = data["apps"] = []
    return apps


@tool("The shortcuts of the Apps panel (programs, files, links).")
def list_apps(data):
    return {"ok": True, "apps": [{"name": a.get("name", ""), "target": a.get("target", "")} for a in get_apps(data)]}


@tool("Add a link (https://..., spotify:, steam://...) to the Apps panel. Programs and files are added by the "
      "user from the app, not here.", {"name": {"type": "string"}, "url": {"type": "string"}}, ["name", "url"],
      write=True)
def add_app(data, name, url):
    url = str(url).strip()
    if not url:
        raise ApiError("Empty address")
    if "://" not in url and ":" not in url.split("/")[0]:
        url = "https://" + url
    if url.lower().startswith(("javascript:", "data:", "file:")) or re.match(r"^[a-zA-Z]:[\\/]", url):
        raise ApiError("Only links are accepted (not programs, files, javascript: or data:)")
    app = {"name": str(name).strip() or url.split("://")[-1].split("/")[0], "target": url}
    get_apps(data).append(app)
    return {"ok": True, "app": app}


@tool("Remove a shortcut from the Apps panel, by name.", {"name": {"type": "string"}}, ["name"], write=True)
def remove_app(data, name):
    apps = get_apps(data)
    hit = [a for a in apps if a.get("name", "").casefold() == str(name).strip().casefold()]
    if len(hit) != 1:
        raise ApiError(f"{'No' if not hit else 'More than one'} app named {name!r}. Use list_apps.")
    apps.remove(hit[0])
    return {"ok": True, "removed": hit[0]}


@tool("Set the place for the weather. Give the label and its coordinates (decimal degrees).",
      {"label": {"type": "string"}, "lat": {"type": "number", "minimum": -90, "maximum": 90},
       "lon": {"type": "number", "minimum": -180, "maximum": 180}}, ["label", "lat", "lon"], write=True)
def set_location(data, label, lat, lon):
    if not str(label).strip():
        raise ApiError("Empty label")
    loc = {"name": str(label).split(",")[0].strip(), "lat": float(lat), "lon": float(lon), "label": str(label).strip()}
    data["weather_loc"] = loc
    return {"ok": True, "location": loc}


@tool("The place used for the weather (null if none).")
def get_location(data):
    loc = data.get("weather_loc")
    return {"ok": True, "location": loc if isinstance(loc, dict) and "lat" in loc else None}


# ---------------------------------------------------------------- Pannelli
def panel_tool(show):
    verb = "show" if show else "hide"

    @tool(f"{verb.capitalize()} a panel of the dashboard.", {"panel": {"type": "string", "enum": PANELS}},
          ["panel"], write=True)
    def fn(data, panel):
        if panel not in PANELS:
            raise ApiError(f"Unknown panel {panel!r}: use {', '.join(PANELS)}")
        hidden = [k for k in data.get("hidden", []) if k != panel]
        if not show:
            hidden.append(panel)
        data["hidden"] = hidden
        return {"ok": True, "panel": panel, "visible": show}
    fn.__name__ = f"{verb}_panel"
    TOOLS[fn.__name__] = TOOLS.pop("fn")


panel_tool(True)
panel_tool(False)


# ---------------------------------------------------------------- riga di comando
# ---------------------------------------------------------------- programma
@tool("Close the SiDD program if it is running: it saves and quits by itself. closed is true once it has exited.")
def close(data):
    folder = CURRENT_PATH.parent
    lock, flag = folder / "sidd.lock", folder / "chiudi"
    if not lock.exists():
        return {"ok": True, "was_running": False, "closed": True}
    flag.write_text("", encoding="utf-8")
    for _ in range(100):  # SiDD si accorge del file entro un secondo
        if not lock.exists():
            return {"ok": True, "was_running": True, "closed": True}
        time.sleep(0.1)
    flag.unlink(missing_ok=True)
    return {"ok": True, "was_running": True, "closed": False}


def main(argv):
    if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        if argv == ["close"]:
            out = call("close")
        elif len(argv) >= 1 and argv[0] == "list-tools":
            out = {"ok": True, "tools": describe_tools()}
        elif len(argv) >= 2 and argv[0] == "call":
            raw = argv[2] if len(argv) > 2 else "{}"
            if raw.startswith("@"):
                try:
                    raw = Path(raw[1:]).read_text(encoding="utf-8-sig")
                except OSError as e:
                    raise ApiError(f"Cannot read {raw[1:]}: {e}")
            try:
                args = json.loads(raw)
            except ValueError as e:
                raise ApiError(f"Arguments are not valid JSON: {e}")
            if not isinstance(args, dict):
                raise ApiError("Arguments must be a JSON object")
            out = call(argv[1], args)
        else:
            print(__doc__)
            return 2
    except ApiError as e:
        print(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False))
        return 1
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
