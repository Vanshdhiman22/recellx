from django.db import migrations


def seed_demo_categories(apps, schema_editor):
    Device = apps.get_model("market", "Device")
    Photo = apps.get_model("market", "Photo")
    examples = [
        ("DEMO-NEW-IPHONE", "AR-105", "new", "Example of a new, unused unit."),
        ("DEMO-NEW-GALAXY", "AR-104", "new", "Example of a new, unused unit."),
        ("DEMO-REFURB-FLIP", "AR-106", "refurbished",
         "Example of a refurbished unit with light frame wear after testing."),
    ]
    for unit, source_id, condition, wear in examples:
        source = Device.objects.filter(pk=source_id, demo=True).first()
        if source is None:
            continue
        is_new = condition == "new"
        price = source.original_price if is_new else min(source.original_price, round(source.price * 1.1))
        phone, created = Device.objects.get_or_create(
            unit=unit,
            defaults=dict(
                brand=source.brand, model=source.model, colour=source.colour,
                storage=source.storage, ram=source.ram, price=price,
                original_price=source.original_price, condition=condition,
                battery=100 if is_new else 93, grade="Very good",
                age_months=0 if is_new else 6, wear=wear, demo=True, published=True,
                bill=False, accessories="Demo box and cable", warranty="Demo listing only",
                repairs="None in this demo scenario" if is_new else "Battery replaced in this demo scenario",
            ),
        )
        if created:
            for photo in Photo.objects.filter(device=source, image=""):
                Photo.objects.create(device=phone, demo_asset=photo.demo_asset, caption=photo.caption)


class Migration(migrations.Migration):
    dependencies = [("market", "0008_device_condition")]
    operations = [migrations.RunPython(seed_demo_categories)]
