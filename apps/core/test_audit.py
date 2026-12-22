"""2026-12 auditi: xavfsizlik, ruxsatlar, ma'lumot yaxlitligi va so'rovlar soni."""
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import timedelta
from decimal import Decimal
from io import BytesIO, StringIO

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.db import IntegrityError, connection, transaction
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from apps.analytics.exports import csv_safe
from apps.analytics.models import Report, Statistics
from apps.core.middleware import client_ip
from apps.core.models import AuditLog
from apps.laboratory.models import LabTest, NeuroProteinResult
from apps.monitoring.models import MonitoringSession, VitalSigns
from apps.patients.models import Patient
from apps.patients.tests import make_patient

User = get_user_model()
VITALS = {'heart_rate': 140, 'respiratory_rate': 45, 'temperature': '36.6'}


def make_test(patient, **kwargs):
    now = timezone.now()
    return LabTest.objects.create(**{
        'patient': patient, 'test_type': 'nse', 'test_date': now, 'sample_collected_date': now, **kwargs,
    })


def make_result(test, value='12', **kwargs):
    return NeuroProteinResult.objects.create(**{
        'lab_test': test, 'protein_type': 'nse', 'value': Decimal(value), 'unit': 'ng/ml', **kwargs,
    })


class RoleTests(TestCase):
    """Rol faqat yorliq edi: laborant ham bemor tashxisini o'zgartira olardi."""

    def setUp(self):
        self.patient = make_patient()
        self.session = MonitoringSession.objects.create(patient=self.patient)
        self.lab_test = make_test(self.patient)
        self.result = make_result(self.lab_test)

    def test_matrix(self):
        p, s, t, r = self.patient.pk, self.session.pk, self.lab_test.pk, self.result.pk
        urls = {
            reverse('patient-create'): {'doctor', 'admin'},
            reverse('patient-update', args=[p]): {'doctor', 'admin'},
            reverse('history-create', args=[p]): {'doctor', 'nurse', 'admin'},
            reverse('monitoring-session-create'): {'doctor', 'nurse', 'admin'},
            reverse('vital-signs-create', args=[s]): {'doctor', 'nurse', 'admin'},
            reverse('neurological-assessment-create', args=[s]): {'doctor', 'admin'},
            reverse('labtest-create'): {'doctor', 'admin'},
            reverse('neuroprotein-create', args=[t]): {'doctor', 'lab_tech', 'admin'},
            reverse('blood-create', args=[t]): {'doctor', 'lab_tech', 'admin'},
            reverse('neuroprotein-update', args=[r]): {'doctor', 'lab_tech', 'admin'},
            reverse('report-create'): {'doctor', 'admin'},
            reverse('export-patients'): {'doctor', 'admin'},
            reverse('export-neuroprotein'): {'doctor', 'admin'},
            reverse('audit-log'): {'admin'},
            reverse('patient-detail', args=[p]): {'doctor', 'nurse', 'lab_tech', 'admin'},
            reverse('labtest-detail', args=[t]): {'doctor', 'nurse', 'lab_tech', 'admin'},
        }
        for role in ('doctor', 'nurse', 'lab_tech', 'admin'):
            self.client.force_login(User.objects.create_user(f'u-{role}', password='x', role=role))
            for url, allowed in urls.items():
                with self.subTest(role=role, url=url):
                    self.assertEqual(self.client.get(url).status_code, 200 if role in allowed else 403)
        self.client.logout()
        for url in urls:
            with self.subTest(anonymous=url):
                self.assertRedirects(self.client.get(url), f"{reverse('login')}?next={url}",
                                     fetch_redirect_response=False)

    def test_post_is_blocked_too(self):
        self.client.force_login(User.objects.create_user('nurse', password='x', role='nurse'))
        self.assertEqual(self.client.post(reverse('labtest-complete', args=[self.lab_test.pk])).status_code, 403)
        self.client.force_login(User.objects.create_user('lab', password='x', role='lab_tech'))
        self.assertEqual(
            self.client.post(reverse('monitoring-session-close', args=[self.session.pk])).status_code, 403)

    def test_buttons_hidden_without_permission(self):
        self.client.force_login(User.objects.create_user('lab', password='x', role='lab_tech'))
        page = self.client.get(reverse('patient-detail', args=[self.patient.pk]))
        self.assertNotContains(page, reverse('patient-update', args=[self.patient.pk]))
        self.assertNotContains(page, reverse('labtest-create'))


class LoginLockoutTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('doc', password='Togri-Parol-2026', is_staff=True)
        self.url = reverse('login')

    def attempt(self, password, url=None, **extra):
        return self.client.post(url or self.url, {'username': 'doc', 'password': password}, **extra)

    def test_locked_after_limit_even_with_right_password(self):
        for _ in range(settings.LOGIN_FAILURE_LIMIT):
            self.attempt('xato')
        response = self.attempt('Togri-Parol-2026')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "muvaffaqiyatsiz urinish")
        self.assertNotIn('_auth_user_id', self.client.session)
        # Admin panel orqali aylanib o'tib bo'lmaydi
        self.attempt('Togri-Parol-2026', reverse('admin:login'))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_other_ip_not_locked_and_lock_expires(self):
        for _ in range(settings.LOGIN_FAILURE_LIMIT):
            self.attempt('xato')
        self.assertEqual(self.attempt('Togri-Parol-2026', REMOTE_ADDR='10.0.0.9').status_code, 302)
        self.client.logout()
        AuditLog.objects.update(created_at=timezone.now() - timedelta(minutes=settings.LOGIN_LOCKOUT_MINUTES + 1))
        self.assertEqual(self.attempt('Togri-Parol-2026').status_code, 302)

    def test_success_resets_counter(self):
        for _ in range(settings.LOGIN_FAILURE_LIMIT - 1):
            self.attempt('xato')
        self.assertEqual(self.attempt('Togri-Parol-2026').status_code, 302)
        self.client.logout()
        self.attempt('xato')
        self.assertEqual(self.attempt('Togri-Parol-2026').status_code, 302)

    def test_forwarded_header_ignored_unless_proxy_trusted(self):
        request = RequestFactory().get('/', HTTP_X_FORWARDED_FOR='6.6.6.6, 1.2.3.4', REMOTE_ADDR='9.9.9.9')
        self.assertEqual(client_ip(request), '9.9.9.9')
        with override_settings(TRUST_PROXY=True):
            self.assertEqual(client_ip(request), '1.2.3.4')


class HeaderTests(TestCase):
    def test_csp_nonce_and_no_external_assets(self):
        response = self.client.get(reverse('login'))
        csp = response['Content-Security-Policy']
        nonce = csp.split("'nonce-")[1].split("'")[0]
        self.assertContains(response, f'nonce="{nonce}"')
        self.assertNotIn('unsafe-inline', csp.split('script-src')[1].split(';')[0])
        self.assertNotContains(response, 'https://')
        self.assertNotEqual(csp, self.client.get(reverse('login'))['Content-Security-Policy'])

    def test_patient_pages_are_not_cached(self):
        self.client.force_login(User.objects.create_user('doc', password='x'))
        self.assertIn('no-store', self.client.get(reverse('patient-list'))['Cache-Control'])

    def test_no_inline_handlers_in_templates(self):
        for path in (settings.BASE_DIR / 'templates').rglob('*.html'):
            with self.subTest(path=path.name):
                self.assertNotRegex(path.read_text(encoding='utf-8'), r'\son(click|change|submit|load)=')

    def test_healthz(self):
        self.assertEqual(self.client.get('/healthz/').json(), {'status': 'ok'})


class ProductionSettingsTests(SimpleTestCase):
    def run_check(self, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(('DJANGO_', 'DB_'))}
        return subprocess.run(
            [sys.executable, 'manage.py', 'check', '--deploy'], cwd=settings.BASE_DIR,
            env={**clean, 'DJANGO_DEBUG': '0', **env}, capture_output=True, text=True,
        )

    def test_refuses_to_start_without_secret_key(self):
        result = self.run_check(DJANGO_SECRET_KEY='')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('DJANGO_SECRET_KEY', result.stderr)

    def test_starts_with_secret_key(self):
        result = self.run_check(DJANGO_SECRET_KEY='x9' * 30 + 'abcdefg')
        self.assertEqual(result.returncode, 0, result.stderr)


class AuditTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('doc', password='x')
        self.client.force_login(self.user)
        self.result = make_result(make_test(make_patient()), '120', reference_range_max=Decimal('25'))

    def test_correction_keeps_old_value(self):
        response = self.client.post(reverse('neuroprotein-update', args=[self.result.pk]), {
            'protein_type': 'nse', 'value': '12', 'unit': 'ng/ml', 'reference_range_max': '25',
        })
        self.assertEqual(response.status_code, 302)
        self.result.refresh_from_db()
        self.assertFalse(self.result.is_abnormal)
        entry = AuditLog.objects.filter(action='update').first()
        self.assertEqual(entry.user, self.user)
        self.assertEqual(entry.changes['Qiymat'], ['120.000', '12'])
        self.assertEqual(entry.ip_address, '127.0.0.1')

    def test_unchanged_save_not_logged(self):
        before = AuditLog.objects.count()
        NeuroProteinResult.objects.get(pk=self.result.pk).save()
        self.assertEqual(AuditLog.objects.count(), before)

    def test_password_hash_never_logged(self):
        self.user.set_password('Boshqa-Parol-2026')
        self.user.save()
        entry = AuditLog.objects.filter(action='update').first()
        self.assertNotIn('pbkdf2', str(entry.changes))

    def test_admin_cannot_edit_log(self):
        self.client.force_login(User.objects.create_superuser('root', password='x'))
        AuditLog.objects.create(action='login')
        self.assertEqual(self.client.get(reverse('admin:core_auditlog_add')).status_code, 403)
        page = self.client.get(reverse('admin:core_auditlog_change', args=[AuditLog.objects.first().pk]))
        self.assertNotContains(page, 'name="_save"')

    def test_audit_page_filters(self):
        self.client.force_login(User.objects.create_user('boss', password='x', role='admin'))
        response = self.client.get(reverse('audit-log'), {'action': 'create', 'q': 'NSE'})
        self.assertEqual({e.action for e in response.context['entries']}, {'create'})


class IntegrityTests(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.create_user('doc', password='x'))
        self.patient = make_patient()

    def test_closed_session_rejects_new_records(self):
        session = MonitoringSession.objects.create(patient=self.patient)
        session.close()
        self.client.post(reverse('vital-signs-create', args=[session.pk]), VITALS)
        self.assertFalse(VitalSigns.objects.exists())

    def test_database_allows_single_active_session(self):
        MonitoringSession.objects.create(patient=self.patient)
        with self.assertRaises(IntegrityError), transaction.atomic():
            MonitoringSession.objects.create(patient=self.patient)

    def test_discharge_closes_monitoring(self):
        session = MonitoringSession.objects.create(patient=self.patient)
        form = self.client.get(reverse('patient-update', args=[self.patient.pk])).context['form']
        data = {name: form.initial.get(name) or '' for name in form.fields if name != 'is_active'}
        data['birth_date'] = timezone.localtime(self.patient.birth_date).strftime('%Y-%m-%dT%H:%M')
        data['discharge_date'] = timezone.localtime().strftime('%Y-%m-%dT%H:%M')
        response = self.client.post(reverse('patient-update', args=[self.patient.pk]), data)
        self.assertEqual(response.status_code, 302, getattr(response, 'context', None) and response.context['form'].errors)
        session.refresh_from_db()
        self.assertFalse(session.is_active)
        self.assertIsNotNone(session.end_date)

    def test_cannot_complete_without_result(self):
        test = make_test(self.patient)
        self.client.post(reverse('labtest-complete', args=[test.pk]))
        test.refresh_from_db()
        self.assertFalse(test.is_completed)

    def test_removing_reference_clears_abnormal_flag(self):
        result = make_result(make_test(self.patient), '50', reference_range_max=Decimal('25'))
        result.reference_range_max = None
        result.save()
        self.assertFalse(result.is_abnormal)

    def test_last_reference_is_offered_not_applied(self):
        test = make_test(self.patient)
        make_result(test, reference_range_max=Decimal('25'))
        response = self.client.get(reverse('neuroprotein-create', args=[test.pk]))
        self.assertEqual(response.context['last_references']['nse']['max'], Decimal('25'))
        self.assertIsNone(response.context['form']['reference_range_max'].value())
        self.assertEqual(response.context['form']['protein_type'].value(), 'nse')

    def test_full_name_search(self):
        response = self.client.get(reverse('patient-list'), {'q': 'Valiyev Ali'})
        self.assertEqual(list(response.context['patients']), [self.patient])

    def test_all_history_is_visible(self):
        for number in range(15):
            self.patient.medical_histories.create(description=f'yozuv-{number}.')
        page = self.client.get(reverse('patient-detail', args=[self.patient.pk]))
        self.assertContains(page, 'yozuv-0.')


class ReportTests(TestCase):
    def setUp(self):
        self.media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.media)
        override = override_settings(MEDIA_ROOT=self.media)
        override.enable()
        self.addCleanup(override.disable)
        self.client.force_login(User.objects.create_user('doc', password='x'))
        self.patient = make_patient(diagnosis='=HYPERLINK("http://evil")')
        make_result(make_test(self.patient))

    def create(self, **data):
        return self.client.post(reverse('report-create'), {'title': 'H', 'report_type': 'patient_summary', **data})

    def test_generate_and_download(self):
        self.assertEqual(self.create(patient=self.patient.pk).status_code, 302)
        report = Report.objects.get()
        response = self.client.get(report.file.url)
        book = load_workbook(BytesIO(response.getvalue()))
        self.assertEqual(book.sheetnames, ['Bemor', "Hayotiy ko'rsatkichlar", 'Neyro-oqsillar'])
        cells = [c for row in book['Bemor'].iter_rows() for c in row]
        evil = next(c for c in cells if 'HYPERLINK' in str(c.value))
        self.assertEqual(evil.data_type, 's')
        self.assertTrue(AuditLog.objects.filter(action='export').exists())

    def test_file_not_public(self):
        self.create(patient=self.patient.pk)
        url = Report.objects.get().file.url
        self.client.force_login(User.objects.create_user('nurse', password='x', role='nurse'))
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 302)

    def test_other_types_and_validation(self):
        for kind in ('neuroprotein_trend', 'statistical'):
            self.assertEqual(self.create(report_type=kind).status_code, 302)
        self.assertIn('patient', self.create().context['form'].errors)
        bad = self.create(report_type='statistical', date_from='2026-02-01', date_to='2026-01-01')
        self.assertIn('date_to', bad.context['form'].errors)

    def test_csv_formula_injection(self):
        self.assertEqual(csv_safe('=1+1'), "'=1+1")
        self.assertEqual(csv_safe(Decimal('-5')), Decimal('-5'))
        make_patient(medical_record_number='=cmd|calc')
        body = self.client.get(reverse('export-patients')).getvalue().decode()
        self.assertIn("'=cmd|calc", body)
        self.assertTrue(body.startswith('\ufeff'))


class CommandTests(TestCase):
    def test_collect_statistics_is_idempotent(self):
        make_patient()
        for _ in range(2):
            call_command('collect_statistics', stdout=StringIO())
        self.assertEqual(Statistics.objects.get().total_patients, 1)

    def test_seed_demo_only_in_debug(self):
        with override_settings(DEBUG=False), self.assertRaises(CommandError):
            call_command('seed_demo', stdout=StringIO())
        with override_settings(DEBUG=True):
            call_command('seed_demo', patients=6, stdout=StringIO())
        self.assertEqual(Patient.objects.count(), 6)


class QueryCountTests(TestCase):
    """Yozuvlar ko'paysa ham so'rovlar soni o'smasligi kerak (N+1 yo'q)."""

    def count(self, url):
        with CaptureQueriesContext(connection) as captured:
            self.assertEqual(self.client.get(url).status_code, 200)
        return len(captured)

    def test_constant_queries(self):
        self.client.force_login(User.objects.create_user('doc', password='x'))
        first = make_patient()
        make_result(make_test(first), '99', reference_range_max=Decimal('25'))
        MonitoringSession.objects.create(patient=first)
        urls = [reverse(n) for n in ('dashboard', 'patient-list', 'labtest-list', 'neuroprotein-list',
                                     'monitoring-session-list', 'analytics-dashboard')]
        urls.append(reverse('patient-detail', args=[first.pk]))
        self.client.get(urls[0])  # birinchi so'rov seans muddatini yangilaydi
        before = {url: self.count(url) for url in urls}
        for number in range(8):
            patient = make_patient(medical_record_number=f'Q{number}')
            MonitoringSession.objects.create(patient=patient)
            for owner in (patient, first):
                make_result(make_test(owner), '99', reference_range_max=Decimal('25'))
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.count(url), before[url])
