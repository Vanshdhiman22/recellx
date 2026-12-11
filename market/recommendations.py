import re

from django import forms

from .models import Device


FINDER_CONDITIONS = (Device.Condition.NEW, Device.Condition.REFURBISHED)


class PhoneFinderForm(forms.Form):
    budget = forms.IntegerField(
        label="Maximum budget (₹)", min_value=1, max_value=10000000, required=False,
        widget=forms.NumberInput(attrs={"placeholder": "e.g. 50000", "inputmode": "numeric"}),
    )
    condition = forms.ChoiceField(
        widget=forms.RadioSelect,
        label="Phone condition", choices=[("", "Open to either"), *((c.value, c.label) for c in FINDER_CONDITIONS)],
        required=False,
    )
    brand = forms.ChoiceField(
        widget=forms.RadioSelect,
        label="Do you have a brand in mind?",
        choices=[("", "Open to any brand"), ("Apple", "Apple iPhone"), ("Samsung", "Samsung Galaxy")],
        required=False,
    )
    priority = forms.ChoiceField(
        widget=forms.RadioSelect,
        label="How will you use your phone?",
        choices=[
            ("value", "Everyday calls and browsing — keep the price low"),
            ("storage", "Saving photos, videos and large apps"),
            ("battery", "Higher battery health on a refurbished phone"),
            ("foldable", "Multitasking on a foldable phone"),
        ],
    )


GRADE_ORDER = {"Very good": 0, "Good": 1, "Fair": 2}


def storage_gb(phone):
    match = re.fullmatch(r"(\d+)\s*(GB|TB)", phone.storage.strip(), re.IGNORECASE)
    if not match:
        return 0
    return int(match[1]) * (1024 if match[2].upper() == "TB" else 1)


def recommend(available, answers):
    available = available.filter(condition__in=FINDER_CONDITIONS)
    if answers["budget"]:
        available = available.filter(price__lte=answers["budget"])
    if answers["condition"]:
        available = available.filter(condition=answers["condition"])

    if answers.get("brand"):
        available = available.filter(brand__iexact=answers["brand"])

    priority = answers["priority"]
    phones = list(available)
    if priority == "foldable":
        phones = [phone for phone in phones if re.search(r"\b(?:fold|flip|duo)", phone.model, re.IGNORECASE)]
    elif priority == "battery":
        phones = [phone for phone in phones if phone.condition != Device.Condition.NEW]

    def rank(phone):
        return (
            -storage_gb(phone) if priority == "storage" else 0,
            -phone.battery if priority == "battery" else 0,
            phone.price,
            GRADE_ORDER.get(phone.grade, len(GRADE_ORDER)),
            phone.unit,
        )

    seen = set()
    results = []
    for phone in sorted(phones, key=rank):
        model = (phone.brand.casefold(), phone.model.casefold())
        if model in seen:
            continue
        seen.add(model)
        reasons = {
            "value": "Among the lowest-priced models matching your choices.",
            "storage": f"{phone.storage} for your apps and media." if storage_gb(phone) else "Storage capacity is unlisted.",
            "battery": f"{phone.battery}% battery health listed for this unit.",
            "foldable": "A foldable model within your selected filters.",
        }
        details = [reasons[priority]]
        if answers["budget"]:
            remaining = answers["budget"] - phone.price
            details.append(f"₹{remaining:,} under budget." if remaining else "Right on your budget.")
        results.append({"phone": phone, "reason": " ".join(details)})
        if len(results) == 3:
            break
    return results
