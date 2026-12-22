"""CSV va Excel fayllarni xavfsiz tayyorlash."""
import csv
from io import BytesIO
from itertools import islice

from django.http import StreamingHttpResponse
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from apps.laboratory.models import LabTest, NeuroProteinResult
from apps.monitoring.models import VitalSigns
from apps.patients.models import Patient


def fmt(value):
    return timezone.localtime(value).strftime('%Y-%m-%d %H:%M') if value else ''


def csv_safe(value):
    """Excel "=", "+", "-", "@" bilan boshlangan matnni formula deb bajaradi — zararsizlantirish."""
    if isinstance(value, str) and value[:1] in ('=', '+', '-', '@', '\t', '\r'):
        return "'" + value
    return value


class _Echo:
    def write(self, value):
        return value


def csv_response(filename, header, rows):
    """Oqim bilan yuboradi: fayl hajmi xotirani egallamaydi."""
    writer = csv.writer(_Echo())

    def stream():
        yield '\ufeff'  # BOM: Excel UTF-8 ni to'g'ri o'qishi uchun
        yield writer.writerow(header)
        rows_iter = iter(rows)
        # Satrma-satr emas, bo'laklab: gzip samaraliroq va tezroq
        while chunk := list(islice(rows_iter, 500)):
            yield ''.join(writer.writerow([csv_safe(cell) for cell in row]) for row in chunk)

    response = StreamingHttpResponse(stream(), content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response


PATIENT_HEADER = [
    'Karta raqami', 'Ism', 'Familiya', 'Jinsi', "Tug'ilgan sana",
    'Gestatsion yoshi (hafta)', "Og'irligi (kg)", "Bo'yi (sm)",
    'Apgar 1 daq', 'Apgar 5 daq', 'Ona FIO', 'Holat',
]
RESULT_HEADER = [
    'Bemor', 'Karta raqami', 'Oqsil turi', 'Qiymat', "O'lchov birligi",
    "Me'yor min", "Me'yor max", 'Baho', 'Tahlil sanasi',
]


def patient_row(p):
    return [
        p.medical_record_number, p.first_name, p.last_name, p.get_gender_display(), fmt(p.birth_date),
        p.gestational_age, p.birth_weight, p.birth_length, p.apgar_score_1min, p.apgar_score_5min,
        p.mother_name, 'Faol' if p.is_active else 'Chiqarilgan',
    ]


def assessment_label(result):
    if result.reference_range_min is None and result.reference_range_max is None:
        return 'Baholanmagan'  # avval me'yorsiz natija ham "Me'yorda" deb eksport qilinardi
    return {'high': "Me'yordan yuqori", 'low': "Me'yordan past"}.get(result.deviation, "Me'yorda")


def result_row(r):
    patient = r.lab_test.patient
    return [
        patient.full_name, patient.medical_record_number, r.get_protein_type_display(), r.value, r.unit,
        r.reference_range_min, r.reference_range_max, assessment_label(r), fmt(r.lab_test.test_date),
    ]


def _add_sheet(workbook, title, header, rows):
    sheet = workbook.create_sheet(title)
    sheet.append(header)
    for cell in sheet[1]:
        cell.font = Font(bold=True, color='FFFFFF')
        cell.fill = PatternFill('solid', fgColor='1D4ED8')
    for row in rows:
        sheet.append(['' if value is None else value for value in row])
        for cell in sheet[sheet.max_row]:
            if isinstance(cell.value, str):
                cell.data_type = 's'  # "=..." formula emas, oddiy matn
    sheet.freeze_panes = 'A2'
    for index, column in enumerate(sheet.columns, start=1):
        width = max(len(str(cell.value or '')) for cell in column)
        sheet.column_dimensions[get_column_letter(index)].width = min(width + 3, 50)


def _between(queryset, field, report):
    if report.date_from:
        queryset = queryset.filter(**{f'{field}__date__gte': report.date_from})
    if report.date_to:
        queryset = queryset.filter(**{f'{field}__date__lte': report.date_to})
    return queryset


def build_report(report):
    """Report obyektiga mos .xlsx fayl baytlarini qaytaradi."""
    workbook = Workbook()
    workbook.remove(workbook.active)
    results = _between(
        NeuroProteinResult.objects.select_related('lab_test__patient'), 'lab_test__test_date', report
    ).order_by('lab_test__test_date')
    tests = _between(LabTest.objects.all(), 'test_date', report)
    patients = Patient.objects.all()
    if report.patient_id:
        results = results.filter(lab_test__patient=report.patient_id)
        tests = tests.filter(patient=report.patient_id)
        patients = patients.filter(pk=report.patient_id)

    if report.report_type == 'patient_summary':
        patient = report.patient
        info = list(zip(PATIENT_HEADER, patient_row(patient))) + [
            ('Tashxis', patient.diagnosis), ('Asoratlar', patient.complications),
            ('Davolash rejasi', patient.treatment_plan),
            ('Qabul qilingan', fmt(patient.admission_date)), ('Chiqarilgan', fmt(patient.discharge_date)),
        ]
        _add_sheet(workbook, 'Bemor', ["Ko'rsatkich", 'Qiymat'], info)
        vitals = _between(
            VitalSigns.objects.filter(session__patient=patient), 'timestamp', report
        ).order_by('timestamp')
        _add_sheet(workbook, "Hayotiy ko'rsatkichlar", [
            'Vaqt', 'Yurak (bpm)', 'Nafas (rpm)', 'Harorat', 'Sistolik', 'Diastolik', 'SpO2',
        ], ([fmt(v.timestamp), v.heart_rate, v.respiratory_rate, v.temperature,
             v.blood_pressure_systolic, v.blood_pressure_diastolic, v.oxygen_saturation] for v in vitals))
    elif report.report_type == 'statistical':
        _add_sheet(workbook, 'Statistika', ["Ko'rsatkich", 'Qiymat'], [
            ('Jami bemorlar', patients.count()),
            ('Faol bemorlar', patients.filter(is_active=True).count()),
            ("Chala tug'ilgan (< 37 hafta)", patients.filter(gestational_age__lt=37).count()),
            ('Davrdagi tahlillar', tests.count()),
            ('Tugallangan tahlillar', tests.filter(is_completed=True).count()),
            ('Neyro-oqsil natijalari', results.count()),
            ('Chetlashgan natijalar', results.filter(is_abnormal=True).count()),
        ])
    _add_sheet(workbook, 'Neyro-oqsillar', RESULT_HEADER, (result_row(r) for r in results))

    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
