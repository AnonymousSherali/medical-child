from django.db import migrations
from django.utils import timezone


def close_duplicates(apps, schema_editor):
    """Bemorda bir nechta faol sessiya bo'lsa, eng yangisi qoladi, qolganlari yakunlanadi."""
    Session = apps.get_model('monitoring', 'MonitoringSession')
    seen = set()
    for session in Session.objects.filter(is_active=True).order_by('-start_date', '-pk'):
        if session.patient_id in seen:
            session.is_active = False
            session.end_date = session.end_date or timezone.now()
            session.save(update_fields=['is_active', 'end_date'])
        seen.add(session.patient_id)


class Migration(migrations.Migration):
    dependencies = [('monitoring', '0002_initial')]
    operations = [migrations.RunPython(close_duplicates, migrations.RunPython.noop)]
