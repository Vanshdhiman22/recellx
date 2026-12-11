"""Independent model and condition guide for trade-in estimates."""
import json
import os
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB = Path(os.environ.get("APERTURE_TRADE_DB",ROOT/"store.sqlite3"))
PORT = 8764
CATALOG = json.loads((ROOT / "catalog.json").read_text("utf-8"))
CHOICES = json.loads((ROOT / "choices.json").read_text("utf-8"))
UNITS = {item["unit"]: item for item in CATALOG}


def encode(value):
    return json.dumps(value, ensure_ascii=False).encode()


def lookup(field, key):
    for value, label, weight in CHOICES[field]:
        if value == key:
            return weight
    raise ValueError(f"Choose a valid {field} option.")


def valuation(answers):
    if not isinstance(answers, dict) or not isinstance(answers.get("unit"), str):
        raise ValueError("Choose a phone.")
    phone = UNITS.get(answers["unit"])
    if not phone:
        raise ValueError("Unknown phone.")
    foldable = "Foldable" in phone["chips"] or "Fold" in phone["name"] or "Flip" in phone["name"]
    fields = {"unit", "memory", "bodyGrade", "working", "access", "screen", "battery", "charge"}
    if foldable:
        fields.update(("hinge", "cover"))
    if set(answers) != fields:
        raise ValueError("The condition answers do not match the selected phone.")
    base = phone["price"] * .49
    for field in ("memory", "bodyGrade", "working", "access"):
        base *= lookup(field, answers[field])
    if foldable:
        base *= lookup("hinge", answers["hinge"])
    unknown = 0

    def bounds(field, options):
        nonlocal unknown
        weight = lookup(options, answers[field])
        if weight is not None:
            return (weight, weight)
        unknown += 1
        weights = [row[2] for row in CHOICES[options] if row[2] is not None]
        return min(weights), max(weights)

    screen = bounds("screen", "screen")
    cover = bounds("cover", "screen") if foldable else (1, 1)
    battery = bounds("battery", "appleBattery" if phone["type"] == "Apple" else "samsungBattery")
    charging = bounds("charge", "charge")

    def price(index):
        display = .72 * screen[index] + .28 * cover[index] if foldable else screen[index]
        return 100 * math.floor(base * display * min(battery[index], charging[index]) / 100 + .5)

    return {"low": price(0), "high": price(1), "unchecked": unknown, "currency": "INR"}


