"""SiDD per gli agenti: funzioni con nomi inglesi che leggono e modificano i dati di SiDD (data.json).

Solo libreria standard, niente Qt. Ogni funzione sta nel registro TOOLS con una descrizione e uno schema dei
parametri (stessa forma di un tool MCP), da cui nascono la riga di comando e, volendo, un server MCP.

    python sidd_api.py list-tools
    python sidd_api.py call get_plan '{"day": "mon"}'
    python sidd_api.py call set_meal @meal.json          (testi lunghi o con virgolette: da file)

Stampa sempre JSON: {"ok": true, ...} oppure {"ok": false, "error": "..."} (codice di uscita 1).
Le scritture sono atomiche (file temporaneo + replace, versione precedente in data.bak.json) e si rifanno da
capo se data.json cambia mentre le si prepara. SiDD, se è aperta, ricarica il file da sola.
Variabile SIDD_DATA = percorso di un data.json di prova.
"""
import json
import os
import shutil
import sys
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import meals  # noqa: E402

PANELS = ["notes", "carousel", "calendar", "tasks", "meals", "weather", "market", "apps"]
DAY_NAMES = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6,
             "lun": 0, "mar": 1, "mer": 2, "gio": 3, "ven": 4, "sab": 5, "dom": 6}
DAY_LABELS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
SLOT_ALIASES = {"breakfast": "colazione", "lunch": "pranzo", "snack": "spuntino", "dinner": "cena"}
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
        if path.stat().st_mtime_ns != stamp:
            tmp.unlink(missing_ok=True)
            return False
        try:
            shutil.copyfile(path, path.with_suffix(".bak.json"))
        except OSError:
            pass
        tmp.replace(path)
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
    path = path or data_path()
    for _ in range(4):
        data, stamp = load(path)
        result = t["fn"](data, **args)
        if not t["write"] or save(path, data, stamp):
            return result
    raise ApiError("data.json keeps changing under us; try again in a moment")


# ---------------------------------------------------------------- aiuti per i pasti
def get_meals(data):
    return meals.normalize(data.get("meals"))


def put_meals(data, m):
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
        raise ApiError(f"Invalid slot {s!r}: use breakfast, lunch, snack or dinner")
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


def meal_view(meal, m):
    names = {p["id"]: p["name"] for p in m["people"]}
    return {"id": meal["id"], "days": [DAY_LABELS[d] for d in meal["days"]],
            "slot": SLOT_LABELS.get(meal["slot"], meal["slot"]), "dish": meal["dish"], "free": meal["free"],
            "ingredients": [{"name": i["name"], "unit": i["unit"], "aisle": AISLE_LABELS.get(i["aisle"], i["aisle"]),
                             "qty": {names[p]: v for p, v in i["qty"].items() if p in names},
                             **({"batch": True} if i.get("batch") else {})} for i in meal["ingredients"]]}


def shopping_view(m):
    items = meals.shopping(m)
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
    return {"groups": groups, "text": text, "items": sum(len(g["items"]) for g in groups),
            "at_home": sum(1 for it in items if it["home"])}


def check_avoid(meal, m):
    hit = meals.violates_avoid(meal, m["avoid"])
    if hit:
        raise ApiError(f"Refused: «{meal.get('dish') or 'this meal'}» contains foods on the avoid list: "
                       f"{', '.join(hit)}. Change the dish or use set_avoid_list.")


# ---------------------------------------------------------------- Meals
@tool("Read the weekly meal plan: people, meals (with ids), weekend prep, foods already at home, avoid list.",
      {"day": {"type": ["string", "integer"], "description": "only this day: mon..sun or 0..6"}})
def get_plan(data, day=None):
    m = get_meals(data)
    d = parse_day(day) if day is not None else None
    plan = [x for x in m["plan"] if d is None or d in x["days"]]
    plan.sort(key=lambda x: (min(x["days"]), meals.SLOTS.index(x["slot"])))
    return {"ok": True, "people": m["people"], "panel_visible": "meals" not in data.get("hidden", []),
            "meals": [meal_view(x, m) for x in plan],
            "weekend_prep": [{"name": i["name"], "qty": i["qty"], "unit": i["unit"],
                              "aisle": AISLE_LABELS[i["aisle"]]} for i in m["batch"]],
            "at_home": m["home"], "avoid": m["avoid"]}


MEAL_SCHEMA = {
    "type": "object", "required": ["days", "slot", "ingredients"],
    "properties": {
        "id": {"type": "string", "description": "id of an existing meal to replace; omit to add a new one"},
        "days": {"type": "array", "items": {"type": ["string", "integer"]}, "description": "mon..sun or 0..6"},
        "slot": {"type": "string", "enum": list(SLOT_ALIASES)},
        "dish": {"type": "string"}, "free": {"type": "boolean", "description": "free meal: shown, not on the list"},
        "ingredients": {"type": "array", "items": {"type": "object", "required": ["name", "qty"], "properties": {
            "name": {"type": "string"}, "qty": {"type": "object", "description": "{person name or id: amount}"},
            "unit": {"type": "string", "enum": meals.UNITS}, "aisle": {"type": "string", "enum": list(AISLE_ALIASES)},
            "batch": {"type": "boolean", "description": "comes from the weekend prep: not bought again"}}}}}}


@tool("Add a meal, or replace the one with the same id. Refused if it contains a food on the avoid list. "
      "The shopping list is recalculated by itself (see the returned count).",
      {"meal": MEAL_SCHEMA}, ["meal"], write=True)
def set_meal(data, meal):
    m = get_meals(data)
    if not isinstance(meal, dict):
        raise ApiError("meal must be an object")
    days = meal.get("days")
    if not isinstance(days, list) or not days:
        raise ApiError("meal.days must be a non-empty list (mon..sun)")
    dish = str(meal.get("dish") or "")
    new = {"id": str(meal.get("id") or uuid.uuid4().hex[:10]), "days": sorted({parse_day(d) for d in days}),
           "slot": parse_slot(meal.get("slot")), "dish": dish, "free": bool(meal.get("free")),
           "ingredients": [parse_ingredient(i, m, f"meal «{dish}»") for i in meal.get("ingredients", [])]}
    check_avoid(new, m)
    idx = next((k for k, x in enumerate(m["plan"]) if x["id"] == new["id"]), None)
    if idx is None:
        m["plan"].append(new)
    else:
        m["plan"][idx] = new
    put_meals(data, m)
    return {"ok": True, "replaced": idx is not None, "meal": meal_view(new, m),
            "shopping_items": shopping_view(m)["items"]}


@tool("Remove a meal from the plan.", {"id": {"type": "string"}}, ["id"], write=True)
def delete_meal(data, id):
    m = get_meals(data)
    meal = next((x for x in m["plan"] if x["id"] == id), None)
    if meal is None:
        raise ApiError(f"No meal with id {id}. Use get_plan to see the ids.")
    m["plan"].remove(meal)
    put_meals(data, m)
    return {"ok": True, "deleted": meal_view(meal, m), "shopping_items": shopping_view(m)["items"]}


@tool("Replace the weekend prep (pulses, ragù, gnocchi...): raw ingredients, counted once in the shopping list.",
      {"items": {"type": "array", "items": {"type": "object", "required": ["name", "qty"], "properties": {
          "name": {"type": "string"}, "qty": {"type": "number"}, "unit": {"type": "string", "enum": meals.UNITS},
          "aisle": {"type": "string", "enum": list(AISLE_ALIASES)}}}}}, ["items"], write=True)
def set_batch(data, items):
    m = get_meals(data)
    if not isinstance(items, list):
        raise ApiError("items must be a list")
    m["batch"] = [parse_ingredient(i, m, "weekend prep", single=True) for i in items]
    check_avoid({"ingredients": m["batch"]}, m)
    put_meals(data, m)
    return {"ok": True, "weekend_prep": len(m["batch"]), "shopping_items": shopping_view(m)["items"]}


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
                changed.append({"meal": meal["id"], "dish": meal["dish"], "was": old, "now": ing["qty"][pid]})
    if not changed:
        raise ApiError(f"No ingredient named {ingredient!r} " + ("in the plan" if only is None else f"in meal {only}"))
    put_meals(data, m)
    return {"ok": True, "changed": changed, "shopping_items": shopping_view(m)["items"]}


@tool("The shopping list worked out from the plan: grouped by aisle, rounded up to the pack size, with what is "
      "already at home marked. Packs only: no prices.")
def get_shopping_list(data):
    return {"ok": True, **shopping_view(get_meals(data))}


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
def main(argv):
    if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        if len(argv) >= 1 and argv[0] == "list-tools":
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
