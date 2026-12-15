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
  "rotation_start": "2024-01-01",                     # un lunedì della settimana 1 (facoltativo): da qui si alternano
  "start_date": {"date": "2026-12-10", "slot": "cena"}  # inizio della dieta (facoltativo, null se manca)
}

Con "weeks": 2 il piano è una rotazione di due settimane: ogni pasto e ogni voce delle preparazioni ha "week"
(1 o 2, di default 1). La settimana in corso si calcola dalla data (active_week); la spesa è sempre di una
settimana sola. Con "weeks": 1 la settimana in corso è sempre la 1 (i dati della 2 restano, nascosti).

Il piano sopra è il MODELLO. Da lui nasce il calendario dei pasti, per data, in "calendar":

  "calendar": {"2026-12-10": [{"slot": "cena", "dish": "…", "free": false, "ingredients": […],
                               "src": "id del pasto del modello", "manual": false}, …], …}

Si genera da start_date (o dal lunedì di oggi) seguendo l'alternanza, almeno 4 settimane avanti, e si estende da
solo (sync_calendar). I giorni passati restano com'erano; cambiare il modello aggiorna i giorni da oggi in poi
tranne le voci "manual" (cambiate a mano per quella data, anche «niente», "removed": true).

I momenti, nell'ordine della giornata, sono SLOTS: colazione, pranzo, spuntino, cena, secondo_spuntino. Il secondo
spuntino viene dopo la cena e appartiene alla data di quella cena, anche se si mangia dopo mezzanotte (food_day).

Un pasto (del modello o di una data) può avere "kcal": {"a": 620, "b": 480}, le calorie per persona stimate da chi
prepara la dieta. Quelle segnate su una data ("kcal_own") restano finché il piatto di quella data non cambia.

Con "start_date" il piano è legato al calendario: le settimane si contano da lì (rotation_start non conta più),
la settimana 1 comincia il primo lunedì da quella data (se si inizia a metà settimana, quei primi giorni sono
la coda della 2) e i pasti prima dell'inizio non si vedono né entrano nella spesa.
"""
import datetime as dt
import json
import math
import re

WEEKS = (1, 2)
ROTATION_DEFAULT = dt.date(2024, 1, 1)  # un lunedì: la settimana 1 è quella con un numero pari di settimane da qui

# il secondo spuntino è dopo la cena: appartiene alla data di quella cena, anche se si mangia dopo mezzanotte
SLOTS = ["colazione", "pranzo", "spuntino", "cena", "secondo_spuntino"]
LATE = "secondo_spuntino"
# a che ora si mangia (per gli eventi del calendario) e fino a quando un pasto di oggi è ancora «il prossimo»
SLOT_TIME = {"colazione": dt.time(8, 0), "pranzo": dt.time(13, 0), "spuntino": dt.time(16, 30),
             "cena": dt.time(20, 0), LATE: dt.time(22, 30)}
CALENDAR_AHEAD = 28  # giorni di calendario che si tengono generati davanti a oggi
SLOT_END = {"colazione": dt.time(10, 30), "pranzo": dt.time(14, 30), "spuntino": dt.time(18, 0),
            "cena": dt.time(22, 0), LATE: dt.time(2, 0)}  # le 2 di notte del giorno dopo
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
SLOT_ICONS = {"colazione": "☕", "pranzo": "🍽️", "spuntino": "🍎", "cena": "🌙", "secondo_spuntino": "🍵"}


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
            "weeks": 1, "rotation_start": "", "start_date": None, "calendar": {}}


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


def parse_start(value):
    """{"date": "AAAA-MM-GG", "slot": momento} se valido, altrimenti None."""
    if not isinstance(value, dict):
        return None
    try:
        day = dt.date.fromisoformat(str(value.get("date") or ""))
    except ValueError:
        return None
    slot = value.get("slot")
    return {"date": day.isoformat(), "slot": slot if slot in SLOTS else SLOTS[0]}


def start_day(m):
    """La data di inizio della dieta, o None."""
    start = parse_start(m.get("start_date"))
    return dt.date.fromisoformat(start["date"]) if start else None


def started(m, day, slot):
    """True se quel pasto di quel giorno è dall'inizio della dieta in poi."""
    start = parse_start(m.get("start_date"))
    if not start:
        return True
    return (day.isoformat(), SLOTS.index(slot)) >= (start["date"], SLOTS.index(start["slot"]))


def active_week(m, today=None):
    """La settimana (1 o 2) in corso, dalla data: le due si alternano, una a settimana. Con start_date la 1
    comincia il primo lunedì dall'inizio; senza, si conta da rotation_start (o da un'ancora fissa).
    Con una sola settimana gestita è sempre la 1."""
    if m.get("weeks") != 2:
        return 1
    today = today or dt.date.today()
    start = start_day(m)
    anchor = start + dt.timedelta(days=-start.weekday() % 7) if start else rotation_anchor(m)
    return 1 + ((monday(today) - anchor).days // 7) % 2


def week_monday(m, week, today=None):
    """Il lunedì in cui si mangia quella settimana: quella corrente, o la prossima volta che capita.
    Se la dieta non è ancora cominciata si parte dalla settimana dell'inizio."""
    today = today or dt.date.today()
    base = monday(max(today, start_day(m) or today))
    if m.get("weeks") == 2 and week_of(week) != active_week(m, base):
        base += dt.timedelta(days=7)
    return base


def food_day(m, now=None):
    """Il giorno «di oggi» per i pasti: dopo mezzanotte è ancora ieri, finché c'è il suo secondo spuntino da fare."""
    now = now or dt.datetime.now()
    before = now.date() - dt.timedelta(days=1)
    if now.time() < SLOT_END[LATE] and any(e["slot"] == LATE for e in day_meals(m, before)):
        return before
    return now.date()


def slot_end(day, slot):
    """Fino a quando quel pasto di quel giorno è ancora da fare."""
    after_midnight = SLOT_END[slot] < SLOT_TIME["colazione"]
    return dt.datetime.combine(day + dt.timedelta(days=int(after_midnight)), SLOT_END[slot])


def next_meal(m, now=None):
    """(data, voce del calendario) del prossimo pasto da fare, o None."""
    now = now or dt.datetime.now()
    today = food_day(m, now)
    first = max(today, start_day(m) or today)
    for offset in range(15):
        day = first + dt.timedelta(days=offset)
        for e in day_meals(m, day):
            if now < slot_end(day, e["slot"]):
                return day, e
    return None


def current_range(m, today=None):
    """Da lunedì a domenica della settimana in corso (dall'inizio della dieta, se comincia in quella settimana)."""
    today = today or dt.date.today()
    mon = monday(today)
    return max(mon, start_day(m) or mon), mon + dt.timedelta(days=6)


def shopping_range(m, first, last):
    """Spesa di un intervallo di date, dal calendario: salta i pasti liberi e gli ingredienti che vengono dalle
    preparazioni del weekend. Le preparazioni di una settimana si contano se l'intervallo ne comprende il primo
    giorno (il lunedì, o l'inizio della dieta): si preparano prima della settimana."""
    ids = {p["id"] for p in m["people"]}
    tot = {}

    def add(name, qty, unit, aisle):
        if qty <= 0:
            return
        k = (key(name), unit)
        if k not in tot:
            tot[k] = {"name": name.strip(), "qty": 0.0, "unit": unit, "aisle": aisle}
        tot[k]["qty"] += qty

    day = first
    while day <= last:
        for e in day_meals(m, day):
            if e["free"]:
                continue
            for ing in e["ingredients"]:
                if not ing.get("batch"):
                    add(ing["name"], sum(v for p, v in ing["qty"].items() if p in ids), ing["unit"], ing["aisle"])
        week_start = max(monday(day), start_day(m) or monday(day))
        if day == week_start:
            for ing in week_batch(m, active_week(m, day)):
                add(ing["name"], ing["qty"], ing["unit"], ing["aisle"])
        day += dt.timedelta(days=1)
    return _items(m, tot)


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
        kcal = calories(meal.get("kcal"))
        out["plan"].append({
            **({"kcal": kcal} if kcal else {}),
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
    out["start_date"] = parse_start(m.get("start_date"))
    out["calendar"] = _calendar(m.get("calendar"))
    return out


def _calendar(raw):
    """Calendario letto da file: solo date valide, voci con un momento valido."""
    out = {}
    for day, entries in (raw.items() if isinstance(raw, dict) else []):
        try:
            day = dt.date.fromisoformat(str(day)).isoformat()
        except ValueError:
            continue
        out[day] = sorted((entry(e) for e in entries if isinstance(e, dict) and e.get("slot") in SLOTS),
                          key=lambda e: SLOTS.index(e["slot"])) if isinstance(entries, list) else []
    return out


def entry(e):
    """Una voce del calendario: un pasto di una data."""
    out = {"slot": e["slot"], "dish": str(e.get("dish") or ""), "free": bool(e.get("free")),
           "ingredients": [ingredient(i) for i in e.get("ingredients", []) if isinstance(i, dict) and i.get("name")],
           "src": str(e.get("src") or ""), "manual": bool(e.get("manual"))}
    if e.get("removed"):
        out["removed"] = True
        out["manual"] = True
    if calories(e.get("kcal")):
        out["kcal"] = calories(e["kcal"])
        if e.get("kcal_own"):
            out["kcal_own"] = True
    return out


def calories(value):
    """{id persona: kcal} con i soli valori sensati."""
    return {str(k): _num(v) for k, v in value.items() if 0 < _num(v) < math.inf} if isinstance(value, dict) else {}


def from_model(meal):
    """La voce di calendario di un pasto del modello."""
    out = {"slot": meal["slot"], "dish": meal["dish"], "free": meal["free"], "src": meal["id"], "manual": False,
           "ingredients": json.loads(json.dumps(meal["ingredients"]))}
    if meal.get("kcal"):
        out["kcal"] = dict(meal["kcal"])
    return out


def same_food(a, b):
    """True se due voci sono lo stesso piatto con le stesse porzioni (le calorie segnate valgono ancora)."""
    return (a["dish"], a["free"], a["ingredients"]) == (b["dish"], b["free"], b["ingredients"])


def day_calories(entries):
    """Totale per persona delle calorie segnate nei pasti di un giorno."""
    total = {}
    for e in entries:
        for p, v in e.get("kcal", {}).items():
            total[p] = total.get(p, 0.0) + v
    return total


def sync_calendar(m, today=None, ahead=CALENDAR_AHEAD):
    """Genera ed estende il calendario dal modello; True se è cambiato qualcosa.
    Giorni passati: restano come sono (se mancano si creano una volta dal modello). Da oggi in poi: le voci non
    cambiate a mano si rifanno dal modello, quelle cambiate a mano restano."""
    today = today or dt.date.today()
    cal = m["calendar"]
    before = json.dumps(cal, sort_keys=True)
    start = start_day(m)
    if start:
        for day in [d for d in cal if d < start.isoformat()]:
            del cal[day]  # prima dell'inizio della dieta non c'è niente
    day, last = start or monday(today), monday(today + dt.timedelta(days=ahead)) + dt.timedelta(days=6)
    while day <= last:
        key, current = day.isoformat(), cal.get(day.isoformat())
        if not (day < today and current is not None):  # il passato già fatto non si tocca
            kept = [e for e in current or [] if e["manual"]]
            taken = {e["slot"] for e in kept}
            fresh = [from_model(x) for x in meals_for_day(m, day.weekday(), active_week(m, day), day)
                     if x["slot"] not in taken]
            noted = {e["slot"]: e for e in current or [] if e.get("kcal_own")}
            for f in fresh:  # le calorie segnate per questa data restano, se il piatto è lo stesso
                old = noted.get(f["slot"])
                if old and same_food(old, f):
                    f["kcal"], f["kcal_own"] = old["kcal"], True
            new = sorted(kept + fresh, key=lambda e: SLOTS.index(e["slot"]))
            if new or day < today:
                cal[key] = new
            else:
                cal.pop(key, None)
        day += dt.timedelta(days=1)
    return json.dumps(cal, sort_keys=True) != before


def day_meals(m, day):
    """Le voci di una data, in ordine di pasto (senza quelle tolte a mano). `day` è una data."""
    return [e for e in m["calendar"].get(day.isoformat(), []) if not e.get("removed")]


def revert_day_meal(m, day, slot, today=None):
    """Toglie la modifica a mano di quel pasto e lo rifà dal modello. True se c'era una modifica."""
    cal = m["calendar"]
    entries = cal.get(day.isoformat(), [])
    left = [e for e in entries if not (e["slot"] == slot and e["manual"])]
    if len(left) == len(entries):
        return False
    cal[day.isoformat()] = left
    for x in meals_for_day(m, day.weekday(), active_week(m, day), day):
        if x["slot"] == slot:
            cal[day.isoformat()].append(from_model(x))
    cal[day.isoformat()].sort(key=lambda e: SLOTS.index(e["slot"]))
    return True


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


def meals_for_day(m, day, week=1, date=None):
    """Pasti di un giorno di una settimana, nell'ordine di SLOTS (colazione … secondo spuntino).
    Con la data di quel giorno, quelli prima dell'inizio della dieta non ci sono."""
    meals = [x for x in week_meals(m, week) if day in x["days"] and (date is None or started(m, date, x["slot"]))]
    return sorted(meals, key=lambda x: SLOTS.index(x["slot"]))


def shopping(m, week=1, monday_date=None):
    """Lista della spesa di una settimana: una voce per ingrediente (e unità), con il totale di tutte
    le persone e di tutti i giorni. Salta i pasti liberi e gli ingredienti che vengono dalle
    preparazioni del weekend, aggiunge le preparazioni di quella settimana, arrotonda alle confezioni.
    Con il lunedì di quella settimana, i giorni prima dell'inizio della dieta non si contano."""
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
            days = [d for d in meal["days"]
                    if monday_date is None or started(m, monday_date + dt.timedelta(days=d), meal["slot"])]
            add(ing["name"], per_day * len(days), ing["unit"], ing["aisle"])
    for ing in week_batch(m, week):
        add(ing["name"], ing["qty"], ing["unit"], ing["aisle"])

    return _items(m, tot)


def _items(m, tot):
    """Voci della spesa dai totali: confezioni, «già in casa», ordine per reparto."""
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
