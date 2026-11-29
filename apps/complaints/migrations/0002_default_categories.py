from django.db import migrations

# Structural labels only (editable in the admin). These are not sample complaints.
DEFAULTS = [
    ("Accommodation", "Hostels, rooms, off-campus housing", "home"),
    ("Academics", "Courses, lecturers, registration, results", "book"),
    ("Fees and payments", "Charges, receipts, portal payments", "wallet"),
    ("Health and wellbeing", "Clinic, counselling, welfare", "heart"),
    ("Safety and security", "Theft, threats, unsafe areas", "shield"),
    ("Harassment or abuse", "Bullying, extortion, misconduct", "lock"),
    ("Facilities and services", "Water, power, lecture halls, roads", "building"),
    ("Students' Union services", "Union dues, ID cards, orientation", "users"),
    ("Something else", "If nothing above fits", "message"),
]


def create(apps, schema_editor):
    Category = apps.get_model("complaints", "Category")
    for i, (name, desc, icon) in enumerate(DEFAULTS):
        Category.objects.get_or_create(name=name, defaults={"description": desc, "icon": icon, "order": i})


class Migration(migrations.Migration):
    dependencies = [("complaints", "0001_initial")]
    operations = [migrations.RunPython(create, migrations.RunPython.noop)]
