from django.db import migrations


def promote(apps, schema_editor):
    """Admins that predate page permissions keep the full access they had."""
    apps.get_model("accounts", "User").objects.filter(role="admin").update(is_super_admin=True)


class Migration(migrations.Migration):
    dependencies = [("accounts", "0002_admin_team")]
    operations = [migrations.RunPython(promote, migrations.RunPython.noop)]
