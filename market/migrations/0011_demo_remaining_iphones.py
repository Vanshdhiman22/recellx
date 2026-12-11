from django.db import migrations


def seed_remaining_demo_iphones(apps, schema_editor):
    Device = apps.get_model("market", "Device")
    models = [
        ("IP18PM", "iPhone 18 Pro Max", ("Black", "Burgundy", "Glacier", "Silver"), 174990),
        ("IPDUO", "iPhone Duo", ("Night Sky", "Star White"), 284990),
        ("IPAIR", "iPhone Air", ("Cloud White", "Light Gold", "Sky Blue", "Space Black"), 139990),
        ("IP17", "iPhone 17", ("Black", "Lavender", "Mist Blue", "Sage", "White"), 94990),
        ("IP17E", "iPhone 17e", ("Black", "Soft Pink", "White"), 74990),
    ]
    for code, model, colours, price in models:
        for colour in colours:
            finish_code = colour.upper().replace(" ", "-")
            Device.objects.get_or_create(
                unit=f"DEMO-{code}-{finish_code}-256",
                defaults={
                    "model": model, "brand": "Apple", "condition": "new",
                    "storage": "256 GB", "ram": "Not listed", "colour": colour,
                    "price": price, "original_price": price,
                    "battery": 100, "grade": "Very good", "age_months": 0,
                    "demo": True, "published": True,
                    "wear": "Example of a new, unused phone.",
                    "warranty": "Demo listing only", "accessories": "Demo box and cable",
                    "repairs": "None in this demo scenario",
                },
            )


class Migration(migrations.Migration):
    dependencies = [("market", "0010_demo_iphone_variants")]
    operations = [migrations.RunPython(seed_remaining_demo_iphones, migrations.RunPython.noop)]
