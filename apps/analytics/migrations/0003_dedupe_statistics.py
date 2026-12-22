from django.db import migrations


def dedupe(apps, schema_editor):
    """Bir kun uchun bir nechta yozuv bo'lsa, eng oxirgisi qoladi (date endi unique)."""
    Statistics = apps.get_model('analytics', 'Statistics')
    seen = set()
    for stat in Statistics.objects.order_by('-pk'):
        if stat.date in seen:
            stat.delete()
        seen.add(stat.date)


class Migration(migrations.Migration):
    dependencies = [('analytics', '0002_initial')]
    operations = [migrations.RunPython(dedupe, migrations.RunPython.noop)]
