from django.db import migrations

# Official UI'SU emergency contacts, supplied and verified by the Union.
# Names and numbers are copied exactly as given. They can be edited, re-ordered
# or switched off at any time from the admin (Core > Emergency contacts); this
# migration only creates them once and never overwrites later edits.
CONTACTS = [
    # (name shown in bold, description under it, phone)
    ("UI'SU President", "Mr Paradigm", "09065114114"),
    ("UI'SU AGS", "CAPACITY", "08050691723"),
    ("UI'SU VP", "Margret", "09043800249"),
    ("UI'SU House Secretary", "Statesman", "09017904312"),
]


def add(apps, schema_editor):
    EmergencyContact = apps.get_model("core", "EmergencyContact")
    for order, (name, description, phone) in enumerate(CONTACTS):
        EmergencyContact.objects.get_or_create(
            phone=phone,
            defaults={"name": name, "description": description, "order": order, "is_active": True},
        )


def remove(apps, schema_editor):
    EmergencyContact = apps.get_model("core", "EmergencyContact")
    EmergencyContact.objects.filter(phone__in=[c[2] for c in CONTACTS]).delete()


class Migration(migrations.Migration):
    dependencies = [("core", "0001_initial")]
    operations = [migrations.RunPython(add, remove)]
