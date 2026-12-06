"""Piano alimentare settimanale e lista della spesa che ne deriva (senza Qt, si può provare da solo).

In data.json sta tutto sotto la chiave "meals":

{
  "people": [{"id": "a", "name": "Io"}, {"id": "b", "name": "Mamma"}],
  "plan": [                       # un pasto può valere per più giorni (0 = lunedì … 6 = domenica)
    {"id": "…", "days": [0], "slot": "pranzo", "dish": "Riso con verdure al forno", "free": false,
     "ingredients": [
       {"name": "riso", "qty": {"a": 100, "b": 70}, "unit": "g", "aisle": "dispensa"},
       {"name": "lenticchie cotte", "qty": {"a": 150, "b": 100}, "unit": "g", "aisle": "dispensa",
        "batch": true}            # viene dalle preparazioni del weekend: non va in spesa
     ]}
  ],
  "batch": [{"name": "lenticchie secche", "qty": 300, "unit": "g", "aisle": "dispensa"}],
  "packs": {"riso": {"size": 1000, "unit": "g"}},   # confezioni: la spesa arrotonda per eccesso
  "home": ["olio extravergine"],                      # "già in casa": fuori dalla spesa
  "avoid": ["ceci", "uova sode"],                     # cibi da non proporre: i pasti che li contengono si rifiutano
  "weeks": 2,                                         # settimane gestite: 1 (default) o 2 in rotazione
  "rotation_start": "2024-01-01"                      # un lunedì della settimana 1 (facoltativo): da qui si alternano
}

Con "weeks": 2 il piano è una rotazione di due settimane: ogni pasto e ogni voce delle preparazioni ha "week"
(1 o 2, di default 1). La settimana in corso si calcola dalla data (active_week); la spesa è sempre di una
settimana sola. Con "weeks": 1 la settimana in corso è sempre la 1 (i dati della 2 restano, nascosti).
"""
import datetime as dt
import math
import re

WEEKS = (1, 2)
ROTATION_DEFAULT = dt.date(2024, 1, 1)  # un lunedì: la settimana 1 è quella con un numero pari di settimane da qui

SLOTS = ["colazione", "pranzo", "spuntino", "cena"]
AISLES = ["verdura", "frutta", "carne_pesce", "frigo", "dispensa", "surgelati", "altro"]
UNITS = ["g", "ml", "pz"]


# icone: la prima voce il cui inizio di parola compare nel nome vince (le più specifiche prima)
FOOD_ICONS = [
    (("melanzan",), "🍆"), (("pomodor", "passata", "pelati"), "🍅"), (("patat",), "🥔"),
    (("pasta e fagioli", "minestr", "vellutat", "brodo", "zupp", "ragù", "sugo"), "🍲"),
    (("pasta", "spaghett", "penne", "lasagn", "tagliatell"), "🍝"), (("gnocch", "ravioli", "tortellin"), "🥟"),
    (("riso", "risott"), "🍚"), (("pane", "focacc", "crackers", "grissin", "fette biscottate"), "🍞"),
    (("pizza",), "🍕"), (("farina",), "🌾"), (("verdur",), "🥗"), (("avena", "porridge", "muesli", "cereali", "granola"), "🥣"),
    (("lenticch", "fagiol", "ceci", "legum", "soia", "edamame", "piselli"), "🫘"),
    (("uova", "uovo", "frittata", "album"), "🥚"),
    (("yogurt", "latte", "kefir"), "🥛"), (("burro",), "🧈"),
    (("ricotta", "feta", "parmigian", "grana", "mozzarell", "formagg", "stracchin", "scamorz", "pecorin",
      "fiocchi di latte", "skyr"), "🧀"),
    (("pollo", "tacchino"), "🍗"), (("prosciutt", "bresaola", "speck", "salum"), "🥓"),
    (("macinat", "manzo", "vitell", "maiale", "carne", "bistecc", "hamburger", "salsicc"), "🥩"),
    (("gamber", "scamp"), "🦐"), (("cozze", "vongole", "calamar", "polp", "seppi"), "🦑"),
    (("merluzz", "nasell", "salmon", "tonno", "pesce", "orata", "branzin", "sgombr", "platess", "alici",
      "sardin", "baccalà"), "🐟"),
    (("olio",), "🫒"), (("olive",), "🫒"), (("noci", "nocciol", "castagn"), "🌰"),
    (("mandorl", "arachid", "pistacch", "frutta secca", "semi"), "🥜"),
    (("mela", "mele"), "🍎"), (("pera", "pere"), "🍐"), (("aranc", "mandarin", "clementin"), "🍊"),
    (("limon", "lime"), "🍋"), (("banan",), "🍌"), (("kiwi",), "🥝"), (("fragol",), "🍓"),
    (("uva", "uvetta"), "🍇"), (("ananas",), "🍍"), (("pesca", "pesche", "albicocc"), "🍑"),
    (("ciliegi",), "🍒"), (("anguri", "melon"), "🍉"), (("mirtill", "frutti di bosco", "lampon"), "🫐"),
    (("avocado",), "🥑"), (("frutta", "frutto"), "🍏"),
    (("insalat", "lattug", "rucola", "spinac", "bietol", "valerian", "radicchi", "cavolo nero", "verza"), "🥬"),
    (("broccol", "cavolfior", "cavol", "cime di rapa"), "🥦"), (("carot",), "🥕"), (("zucchin", "cetriol"), "🥒"),
    (("zucca",), "🎃"), (("cipoll", "porr", "scalogn"), "🧅"), (("aglio",), "🧄"), (("fungh",), "🍄"),
    (("peperoncin",), "🌶️"), (("peperon",), "🫑"), (("mais",), "🌽"),
    (("sedano", "finocch", "asparag", "rosmarin", "basilic", "prezzemol", "origan", "salvia", "erbe"), "🌿"),
    (("miele", "marmellat"), "🍯"), (("cioccolat", "cacao"), "🍫"), (("caffè", "caffe"), "☕"), (("tè ", "tisan"), "🍵"),
    (("sale", "pepe", "spezie", "curcuma", "paprika"), "🧂"), (("acqua",), "💧"),
]
AISLE_ICONS = {"verdura": "🥦", "frutta": "🍎", "carne_pesce": "🥩", "frigo": "🧀", "dispensa": "🥫",
               "surgelati": "❄️", "altro": "🛒"}
SLOT_ICONS = {"colazione": "☕", "pranzo": "🍽️", "spuntino": "🍎", "cena": "🌙"}


def food_icon(name, aisle=None):
    """Emoji di un alimento dal suo nome: conta la parola che compare per prima («merluzzo con patate» è
    pesce, «passata di pomodoro» è pomodoro); a pari posizione vince l'ordine di FOOD_ICONS.
    Se non conosco nessuna parola, l'emoji del reparto."""
    n = " " + key(name).replace("'", " ").replace("(", " ") + " "
    best = None
    for rank, (words, emoji) in enumerate(FOOD_ICONS):
        pos = min((n.find(" " + w) for w in words if " " + w in n), default=-1)
        if pos >= 0 and (best is None or (pos, rank) < best[:2]):
            best = (pos, rank, emoji)
    return best[2] if best else AISLE_ICONS.get(aisle, "🍽️")


def dish_icon(meal):
    """Emoji di un piatto: dal suo nome, altrimenti dal primo ingrediente che conosco, altrimenti il momento."""
    if meal.get("free"):
        return "🍕"
    fallback = SLOT_ICONS.get(meal.get("slot"), "🍽️")
    for text in [meal.get("dish", "")] + [i["name"] for i in meal.get("ingredients", [])]:
        e = food_icon(text, "")
        if e != "🍽️":
            return e
    return fallback


def empty():
    return {"people": [{"id": "a", "name": "Io"}], "plan": [], "batch": [], "packs": {}, "home": [], "avoid": [],
            "weeks": 1, "rotation_start": ""}


def week_of(x):
    """1 o 2; qualunque altra cosa (assente, sbagliata) vale 1: i piani di prima sono la settimana 1."""
    try:
        w = int(x)
    except (TypeError, ValueError):
        return 1
    return w if w in WEEKS else 1


def monday(d):
    return d - dt.timedelta(days=d.weekday())


def rotation_anchor(m):
    try:
        return monday(dt.date.fromisoformat(str(m.get("rotation_start") or "")))
    except ValueError:
        return ROTATION_DEFAULT


def active_week(m, today=None):
    """La settimana (1 o 2) in corso, dalla data: le due si alternano, una a settimana, a partire da
    rotation_start (o da un'ancora fissa). Con una sola settimana gestita è sempre la 1."""
    if m.get("weeks") != 2:
        return 1
    today = today or dt.date.today()
    return 1 + ((monday(today) - rotation_anchor(m)).days // 7) % 2


def start_rotation(m, week, today=None):
    """Fa sì che la settimana in corso sia la `week`: sposta l'ancora e restituisce rotation_start."""
    today = today or dt.date.today()
    start = monday(today) - dt.timedelta(days=7 * (week_of(week) - 1))
    m["rotation_start"] = start.isoformat()
    return m["rotation_start"]


def week_meals(m, week):
    return [x for x in m["plan"] if x["week"] == week]


def week_batch(m, week):
    return [i for i in m["batch"] if i["week"] == week]


def normalize(data):
    """Completa un piano letto da file: chiavi mancanti, tipi sbagliati, valori sconosciuti."""
    m = data if isinstance(data, dict) else {}
    out = empty()
    people = [p for p in m.get("people", []) if isinstance(p, dict) and p.get("id")]
    out["people"] = [{"id": str(p["id"]), "name": str(p.get("name") or p["id"])} for p in people] or out["people"]
    for meal in m.get("plan", []):
        if not isinstance(meal, dict):
            continue
        days = [d for d in meal.get("days", []) if isinstance(d, int) and 0 <= d <= 6]
        if not days:
            continue
        out["plan"].append({
            "id": str(meal.get("id") or ""), "week": week_of(meal.get("week")), "days": sorted(set(days)),
            "slot": meal.get("slot") if meal.get("slot") in SLOTS else "pranzo",
            "dish": str(meal.get("dish") or ""), "free": bool(meal.get("free")),
            "ingredients": [ingredient(i) for i in meal.get("ingredients", []) if isinstance(i, dict) and i.get("name")],
        })
    out["batch"] = [ingredient(i, single=True) for i in m.get("batch", []) if isinstance(i, dict) and i.get("name")]
    packs = m.get("packs", {})
    out["packs"] = {key(k): {"size": float(v["size"]), "unit": v.get("unit", "g")}
                    for k, v in (packs.items() if isinstance(packs, dict) else [])
                    if isinstance(v, dict) and _num(v.get("size")) > 0}
    out["home"] = sorted({key(h) for h in m.get("home", []) if isinstance(h, str) and h.strip()})
    out["avoid"] = sorted({key(h) for h in m.get("avoid", []) if isinstance(h, str) and h.strip()})
    out["weeks"] = 2 if m.get("weeks") == 2 else 1
    try:
        out["rotation_start"] = dt.date.fromisoformat(str(m.get("rotation_start") or "")).isoformat()
    except ValueError:
        out["rotation_start"] = ""
    return out


def violates_avoid(meal, avoid):
    """Voci della lista «da evitare» (allergie, cibi che non si mangiano) presenti nel pasto, nel nome del
    piatto o in un ingrediente, come parole intere: «ceci» c'è in «ceci lessati» ma «uova» non in «uovo»."""
    texts = [key(meal.get("dish", ""))] + [key(i.get("name", "")) for i in meal.get("ingredients", [])]
    found = []
    for a in avoid:
        pat = re.compile(r"(?<!\w)" + re.escape(key(a)) + r"(?!\w)")
        if a and any(pat.search(t) for t in texts) and a not in found:
            found.append(a)
    return found


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


def ingredient(i, single=False):
    q = i.get("qty")
    out = {"name": str(i["name"]).strip(),
           "unit": i.get("unit") if i.get("unit") in UNITS else "g",
           "aisle": i.get("aisle") if i.get("aisle") in AISLES else "altro"}
    if single:
        out["qty"] = _num(q)
        out["week"] = week_of(i.get("week"))
    else:
        out["qty"] = {str(k): _num(v) for k, v in q.items()} if isinstance(q, dict) else {}
        if i.get("batch"):
            out["batch"] = True
    return out


def key(name):
    """Nome confrontabile: minuscolo, spazi singoli."""
    return " ".join(str(name).casefold().split())


def meals_for_day(m, day, week=1):
    """Pasti di un giorno di una settimana, nell'ordine colazione, pranzo, spuntino, cena."""
    meals = [x for x in week_meals(m, week) if day in x["days"]]
    return sorted(meals, key=lambda x: SLOTS.index(x["slot"]))


def shopping(m, week=1):
    """Lista della spesa di una settimana: una voce per ingrediente (e unità), con il totale di tutte
    le persone e di tutti i giorni. Salta i pasti liberi e gli ingredienti che vengono dalle
    preparazioni del weekend, aggiunge le preparazioni di quella settimana, arrotonda alle confezioni."""
    ids = {p["id"] for p in m["people"]}
    tot = {}

    def add(name, qty, unit, aisle):
        if qty <= 0:
            return
        k = (key(name), unit)
        if k not in tot:
            tot[k] = {"name": name.strip(), "qty": 0.0, "unit": unit, "aisle": aisle}
        tot[k]["qty"] += qty

    for meal in week_meals(m, week):
        if meal["free"]:
            continue
        for ing in meal["ingredients"]:
            if ing.get("batch"):
                continue
            per_day = sum(v for p, v in ing["qty"].items() if p in ids)
            add(ing["name"], per_day * len(meal["days"]), ing["unit"], ing["aisle"])
    for ing in week_batch(m, week):
        add(ing["name"], ing["qty"], ing["unit"], ing["aisle"])

    home = set(m["home"])
    items = []
    for (k, unit), it in tot.items():
        pack = m["packs"].get(k)
        if pack and pack["unit"] == unit:
            it["packs"] = math.ceil(it["qty"] / pack["size"] - 1e-9)
            it["pack_size"] = pack["size"]
        it["home"] = k in home
        it["key"] = k
        items.append(it)
    items.sort(key=lambda it: (AISLES.index(it["aisle"]), it["home"], it["key"]))
    return items


def fmt_qty(qty, unit):
    """350 g, 1,2 kg, 750 ml, 1,5 l, 6 pz."""
    if unit in ("g", "ml") and qty >= 1000:
        big = "kg" if unit == "g" else "l"
        v = round(qty / 1000, 1)
        return f"{v:g} {big}".replace(".", ",")
    v = round(qty) if unit != "pz" or qty == int(qty) else round(qty, 1)
    return f"{v:g} {unit}".replace(".", ",")


def item_text(it, pack_word="conf. da"):
    """Testo di una voce: «riso 670 g (1 × conf. da 1 kg)»."""
    s = f"{it['name']} {fmt_qty(it['qty'], it['unit'])}"
    if it.get("packs"):
        s += f" ({it['packs']} × {pack_word} {fmt_qty(it['pack_size'], it['unit'])})"
    return s


def shopping_text(items, aisle_names, pack_word="conf. da"):
    """Lista da copiare: per reparto, senza le voci già in casa."""
    lines = []
    for a in AISLES:
        group = [it for it in items if it["aisle"] == a and not it["home"]]
        if not group:
            continue
        if lines:
            lines.append("")
        lines.append(aisle_names.get(a, a).upper())
        lines += [f"- {item_text(it, pack_word)}" for it in group]
    return "\n".join(lines)
