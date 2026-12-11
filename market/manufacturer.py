import json
from functools import lru_cache

from django.conf import settings


# Manufacturer India list/MRP references checked on 5 December 2026.
# Keys include storage so a different SKU never inherits the wrong reference.
INDIA_LIST_PRICES = {
    ("iPhone 16", "128 GB"): 89900,
    ("iPhone 17e", "256 GB"): 79900,
    ("iPhone 17", "256 GB"): 99900,
    ("iPhone Air", "256 GB"): 149900,
    ("iPhone 18 Pro", "256 GB"): 164900,
    ("iPhone 18 Pro", "512 GB"): 189900,
    ("iPhone 18 Pro Max", "256 GB"): 179900,
    ("iPhone Duo", "256 GB"): 299900,
    ("Galaxy S26 Ultra", "512 GB"): 189999,
}


@lru_cache(maxsize=1)
def gallery():
    return json.loads((settings.BASE_DIR / "official-phones.json").read_text("utf8"))


def photo_for(model, colour):
    return next(
        (finish["image"] for phone in gallery() if phone["model"] == model
         for finish in phone["colours"] if finish["name"].casefold() == colour.casefold()),
        "",
    )


def unit_gallery(unit):
    photos = list(unit.photos.all())
    uploads = [photo for photo in photos if photo.image]
    usable = uploads or [photo for photo in photos if unit.demo and photo.demo_asset]
    slides = [
        {"url": photo.url, "angle": photo.angle, "caption": photo.caption, "image": bool(photo.image)}
        for photo in usable
    ]
    manufacturer = photo_for(unit.model, unit.colour) if unit.demo and not uploads else ""
    if not slides and manufacturer:
        slides.append({"url": manufacturer, "caption": "Manufacturer photo (illustrative)"})
    if manufacturer and unit.model == "iPhone 16" and unit.colour.casefold() == "teal":
        slides.extend({"url": manufacturer, "crop": crop, "caption": caption} for crop, caption in (
            ("screen", "Display crop (illustrative)"),
            ("camera", "Rear camera crop (illustrative)"),
            ("finish", "Teal back finish crop (illustrative)"),
        ))
    return slides
