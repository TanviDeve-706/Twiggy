"""Turns "Chilli Paneer from Chaat Darbar 92" or "the first one" into a dish id in code,
so choosing a dish never depends on the model remembering IDs."""
import csv, re
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "dataset"
FILLER = set("""a an the from se wala wali ka ki ke please pls plz add order kar karo do de dedo dijiye karna hai to toh
woh wo vo yeh ye mujhe muzhe mera meri mere liye cart mein me into my i want would like get take chahiye bhai yaar ok okay
haan yes one ek just then phir also and usual hoga ho jo available koi bhi any sa si""".split())
NUMBERS = {"two": 2, "three": 3, "four": 4, "five": 5}
ORDINALS = {0: ("first", "pehla", "pehle", "pahla", "1st"), 1: ("second", "doosra", "dusra", "2nd"), 2: ("third", "teesra", "tisra", "3rd")}

def words(text):
    return " ".join(re.sub(r"[^\w\s]", " ", text.lower()).split())

def has(text, phrase):
    return f" {phrase} " in f" {text} "

@lru_cache
def catalogue():
    with (DATA / "restaurants.csv").open(encoding="utf-8") as f:
        places = {r["id"]: r["name"] for r in csv.DictReader(f)}
    menus = {}
    with (DATA / "dishes.csv").open(encoding="utf-8") as f:
        for d in csv.DictReader(f):
            menus.setdefault(d["restaurant_id"], []).append(
                {"dish_id": d["id"], "name": d["name"], "key": words(d["name"]), "price": int(d["price"]), "restaurant": places[d["restaurant_id"]]})
    return places, menus

def restaurant_in(text):
    places, _ = catalogue()
    found = [(len(words(n)), rid) for rid, n in places.items() if has(text, words(n))]
    return max(found)[1] if found else None

def dishes_in(text, dishes):
    """Dishes named in the text, longest name first, without shorter names inside them."""
    out, rest = [], f" {text} "
    for d in sorted(dishes, key=lambda d: (-len(d["key"]), d["price"])):
        if f" {d['key']} " in rest:
            out.append(d)
            rest = rest.replace(f" {d['key']} ", " | ")
    return out

def offered(answer):
    """The dishes the last reply listed, in the order shown."""
    _, menus = catalogue()
    current, out = None, []
    for line in answer.splitlines():
        text = words(line)
        current = restaurant_in(text) or current
        if current:
            for d in dishes_in(text, menus[current]):
                if d["dish_id"] not in [o["dish_id"] for o in out]:
                    out.append(d)
    return out

def pick(message, last_answer):
    """Returns (candidate dishes, quantity), or ([], 1) unless the message is clearly just a choice."""
    text = words(message)
    if "?" in message or re.search(r"\b(no|not|nahi|mat|dont|don t|without|bina|remove|hata)\b", text):
        return [], 1
    _, menus = catalogue()
    shown = offered(last_answer)
    rid = restaurant_in(text)
    quantity = 1
    if rid:
        rest = f" {text} ".replace(f" {words(catalogue()[0][rid])} ", " ")
        named = dishes_in(" ".join(rest.split()), menus[rid])
    else:
        rest = f" {text} "
        named = dishes_in(text, shown)
    candidates = named[:1]
    if named:
        key = named[0]["key"]
        count = re.search(rf"\b(\d{{1,2}}|two|three|four|five|(?<!kar )(?<!de )do) {re.escape(key)}\b", rest)
        if count:
            value = count.group(1)
            quantity = 2 if value == "do" else NUMBERS.get(value) or int(value)
            rest = rest.replace(f" {value} {key} ", " ")
        else:
            rest = rest.replace(f" {key} ", " ")
    else:
        for index, names in ORDINALS.items():
            hit = next((n for n in names if has(text, n)), None)
            if hit and index < len(shown):
                candidates, rest = [shown[index]], rest.replace(f" {hit} ", " ")
        if not candidates and re.search(r"\b(jo available|koi bhi|any one|anyone|any of)\b", text) and re.search(r"\b(order|add|kar do|de do)\b", text):
            candidates = shown
    if any(w not in FILLER for w in rest.split()) or not 1 <= quantity <= 20:
        return [], 1
    return candidates, quantity
