from django.db import migrations


def seed(apps, schema_editor):
    device=apps.get_model("market","Device")
    # These flags describe sample scenarios only, restricted to the original seeded rows.
    for unit, values in {
        "DEMO-REFURB-FLIP":{"certified":True,"display_test":"pass","camera_test":"pass","speaker_test":"pass",
            "other_tests":"Sample inspection: charging and hinge checked.","finance_options":"Demo EMI enquiry; partner approval required."},
        "DEMO-IP17E-SOFT-PINK-256":{"packaging":"open"},
        "DEMO-IP17-WHITE-256":{"packaging":"display"},
        "DEMO-IP16-BLACK-128":{"steal_deal":True},
    }.items():
        device.objects.filter(unit=unit,demo=True).update(**values)


class Migration(migrations.Migration):
    dependencies=[("market","0017_reservation_payment_tracking")]
    operations=[migrations.RunPython(seed,migrations.RunPython.noop)]
