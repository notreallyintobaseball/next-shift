from django.db import migrations

GROUP_NAME = "Shift Manager"


def create_shift_manager_group(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    Group.objects.get_or_create(name=GROUP_NAME)


def delete_shift_manager_group(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    Group.objects.filter(name=GROUP_NAME).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("shared", "0001_create_employee_group"),
    ]

    operations = [
        migrations.RunPython(create_shift_manager_group, delete_shift_manager_group),
    ]
