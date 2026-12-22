import random
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.laboratory.models import LabTest, NeuroProteinResult
from apps.monitoring.models import MonitoringSession, NeurologicalAssessment, VitalSigns
from apps.patients.models import MedicalHistory, Patient

FIRST = {'M': ['Amir', 'Jasur', 'Bekzod', 'Otabek', 'Sardor'], 'F': ['Sevara', 'Madina', 'Zarina', 'Nilufar', 'Laylo']}
LAST = ['Karimov', 'Toshmatov', 'Nazarov', 'Sobirov', 'Aliyev', 'Yusupov', 'Qodirov', 'Ergashev']
# Me'yorlar faqat namoyish uchun — klinik manba emas
PROTEINS = {'nse': (20, 'ng/ml', '3.5', '25'), 's100b': (1.4, 'µg/L', '0.2', '2'), 'gfap': (0.4, 'ng/ml', None, '0.6')}


class Command(BaseCommand):
    help = "O'ylab topilgan demo bemorlar qo'shadi (faqat DEBUG rejimida)."

    def add_arguments(self, parser):
        parser.add_argument('--patients', type=int, default=12)

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Demo ma'lumot production bazasiga qo'shilmaydi (DJANGO_DEBUG=0).")
        now = timezone.now()
        start = Patient.objects.filter(medical_record_number__startswith='DEMO-').count()
        for index in range(start, start + options['patients']):
            gender = random.choice('MF')
            weeks = random.randint(25, 40)
            birth = now - timedelta(days=random.randint(10, 30))
            last = random.choice(LAST) + ('a' if gender == 'F' else '')
            patient = Patient.objects.create(
                medical_record_number=f'DEMO-{index + 1:04}', first_name=random.choice(FIRST[gender]),
                last_name=last, gender=gender, birth_date=birth, gestational_age=weeks,
                birth_weight=Decimal(str(round(0.7 + (weeks - 24) * 0.17, 2))), birth_length=weeks + 8,
                head_circumference=weeks - 4, apgar_score_1min=random.randint(3, 8),
                apgar_score_5min=random.randint(6, 9), mother_name=f'Malika {random.choice(LAST)}a',
                mother_age=random.randint(20, 38), mother_phone='+998 90 000 00 00',
                diagnosis='Demo tashxis', is_active=index % 6 != 5,
                discharge_date=now if index % 6 == 5 else None,
            )
            MedicalHistory.objects.create(patient=patient, description='Demo: qabul qilindi.')
            for step in range(3):
                for kind, (base, unit, low, high) in PROTEINS.items():
                    when = birth + timedelta(days=1 + step * 3)
                    test = LabTest.objects.create(
                        patient=patient, test_type=kind, test_date=when,
                        sample_collected_date=when - timedelta(hours=1), is_completed=True,
                    )
                    value = base * random.uniform(0.6, 1.5) * (1 - 0.15 * step)
                    NeuroProteinResult.objects.create(
                        lab_test=test, protein_type=kind, value=Decimal(str(round(value, 2))), unit=unit,
                        reference_range_min=Decimal(low) if low else None, reference_range_max=Decimal(high),
                    )
            if patient.is_active and index % 2 == 0:
                session = MonitoringSession.objects.create(patient=patient)
                rows = VitalSigns.objects.bulk_create([VitalSigns(
                    session=session, heart_rate=random.randint(125, 165), respiratory_rate=random.randint(35, 58),
                    temperature=Decimal(str(round(random.uniform(36.3, 37.3), 1))),
                    oxygen_saturation=random.randint(90, 99), blood_pressure_systolic=random.randint(55, 70),
                    blood_pressure_diastolic=random.randint(30, 45),
                ) for _ in range(12)])
                for hours, row in enumerate(rows):
                    VitalSigns.objects.filter(pk=row.pk).update(timestamp=now - timedelta(hours=6 * (12 - hours)))
                NeurologicalAssessment.objects.create(
                    session=session, consciousness_level='Uyquchanlik', muscle_tone='Pasaygan',
                    reflexes="So'rish refleksi sust",
                )
        self.stdout.write(self.style.SUCCESS(f"{options['patients']} ta demo bemor qo'shildi"))
