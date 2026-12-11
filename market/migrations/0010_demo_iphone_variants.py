from django.db import migrations


def seed_new_phone_variants(apps, schema_editor):
    Device = apps.get_model("market", "Device")
    template = Device.objects.filter(pk="DEMO-NEW-IPHONE", demo=True).first()
    if not template:
        return

    variants = {
        "iPhone 16": (("Black", "Pink", "Ultramarine", "White"), {"128 GB": template.price}),
        "iPhone 18 Pro": (("Black", "Burgundy", "Glacier", "Silver"),
                          {"256 GB": 154990, "512 GB": 179990}),
    }
    for model, (colours, storage_prices) in variants.items():
        for colour in colours:
            for storage, price in storage_prices.items():
                model_code = "IP16" if model == "iPhone 16" else "IP18PRO"
                sku = f"DEMO-{model_code}-{colour.upper()}-{storage.split()[0]}"
                Device.objects.get_or_create(
                    unit=sku,
                    defaults=dict(
                        model=model, brand="Apple", storage=storage,
                        ram=template.ram if model == "iPhone 16" else "Not listed",
                        colour=colour, condition="new", price=price, original_price=price,
                        battery=100, grade="Very good", age_months=0, demo=True,
                        published=True, wear="Example of a new, unused phone.",
                        warranty="Demo listing only", accessories="Demo box and cable",
                        repairs="None in this demo scenario",
                    ),
                )


class Migration(migrations.Migration):
    dependencies = [("market", "0009_demo_phone_categories")]
    operations = [migrations.RunPython(seed_new_phone_variants, migrations.RunPython.noop)]
