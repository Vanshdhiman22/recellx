import json
from django.conf import settings
from django.db import migrations

def seed(apps,schema_editor):
    Device=apps.get_model("market","Device")
    Photo=apps.get_model("market","Photo")
    Settings=apps.get_model("market","StoreSettings")
    data=json.loads((settings.BASE_DIR/"catalog.json").read_text("utf8"))
    for i,(item,state) in enumerate(zip(data+[data[0],data[5]],["available"]*6+["reserved","sold"])):
        unit=item["unit"] if i<6 else f"DEMO-{i+1}"
        from django.utils import timezone
        phone=Device.objects.create(unit=unit,brand=item["type"],model=item["name"],ram=["8 GB","12 GB","12 GB","12 GB","8 GB","12 GB","8 GB","12 GB"][i],storage=item["f"],colour=dict(item["spec"])["Finish"],original_price=round(item["price"]*1.4/100)*100,price=item["price"],battery=item["battery"],grade=item["grade"],age_months=i+2,warranty="30-day sample store cover",bill=i%2==0,accessories="USB-C cable; original box "+("included" if i%2==0 else "unavailable"),repairs="No repairs reported by the demo seller; history unverified.",wear=item["desc"],state=state,published=True,featured=i in (0,1),sold_at=timezone.now() if state=="sold" else None)
        for suffix,label in [("","Studio view"),("-alternate","Alternate model view")]:
            Photo.objects.create(device=phone,demo_asset=item["unit"]+suffix+".webp",caption=item["name"]+" · "+label+" (illustrative)")
    Settings.objects.create(banner="Demo inventory · Individual pre-owned units · Prices in INR")
class Migration(migrations.Migration):
    dependencies=[("market","0001_initial")]
    operations=[migrations.RunPython(seed,migrations.RunPython.noop)]

