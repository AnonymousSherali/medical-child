from datetime import datetime, time, timedelta

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from apps.core.permissions import MANAGE_PATIENTS, WRITE_HISTORY, CapabilityRequiredMixin
from apps.core.search import search_filter
from apps.laboratory.models import LabTest, NeuroProteinResult

from .forms import MedicalHistoryForm, PatientForm, PatientUpdateForm
from .models import MedicalHistory, Patient


class DashboardView(LoginRequiredMixin, ListView):
    """Asosiy dashboard — faol bemorlar va kunlik statistika."""

    model = Patient
    template_name = 'patients/dashboard.html'
    context_object_name = 'patients'
    paginate_by = 20

    def get_queryset(self):
        return Patient.objects.filter(is_active=True)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Bitta so'rov (avval 5 ta alohida COUNT edi). Guruhlar — JSST tasnifi.
        age = Patient.objects.filter(is_active=True).aggregate(
            total=Count('id'),
            extreme=Count('id', filter=Q(gestational_age__lt=28)),
            very=Count('id', filter=Q(gestational_age__gte=28, gestational_age__lt=32)),
            late=Count('id', filter=Q(gestational_age__gte=32, gestational_age__lt=37)),
            term=Count('id', filter=Q(gestational_age__gte=37)),
        )
        context['active_patient_count'] = age['total']
        context['gestation_chart'] = {
            'labels': ['< 28 hafta', '28–31 hafta', '32–36 hafta', '≥ 37 hafta'],
            'values': [age['extreme'], age['very'], age['late'], age['term']],
        }

        # `test_date__date=` indeksdan foydalana olmaydi, oraliq esa oladi
        start = timezone.make_aware(datetime.combine(timezone.localdate(), time.min))
        context['tests_today'] = LabTest.objects.filter(
            test_date__gte=start, test_date__lt=start + timedelta(days=1)
        ).count()
        context['abnormal_count'] = NeuroProteinResult.objects.filter(is_abnormal=True).count()

        # Shifokor e'tibori kerak bo'lgan so'nggi chetlashgan natijalar
        context['recent_alerts'] = (
            NeuroProteinResult.objects.filter(is_abnormal=True)
            .select_related('lab_test__patient')[:5]
        )
        return context


class PatientListView(LoginRequiredMixin, ListView):
    """Bemorlar ro'yxati — qidiruv va status filtri bilan."""

    model = Patient
    template_name = 'patients/patient_list.html'
    context_object_name = 'patients'
    paginate_by = 20

    def get_queryset(self):
        queryset = Patient.objects.all()
        query = self.request.GET.get('q', '').strip()
        if query:
            queryset = queryset.filter(search_filter(query, [
                'first_name', 'last_name', 'medical_record_number', 'mother_name',
            ]))
        status = self.request.GET.get('status')
        if status == 'active':
            queryset = queryset.filter(is_active=True)
        elif status == 'discharged':
            queryset = queryset.filter(is_active=False)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['query'] = self.request.GET.get('q', '')
        context['status'] = self.request.GET.get('status', '')
        return context


class PatientDetailView(LoginRequiredMixin, DetailView):
    """Bemor tafsilotlari — tarix, tahlillar va monitoring bilan."""

    model = Patient
    template_name = 'patients/patient_detail.html'
    context_object_name = 'patient'
    queryset = Patient.objects.select_related('created_by')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        patient = self.object

        # Bu bo'limlar sahifada umuman ko'rsatilmasdi
        context['histories'] = patient.medical_histories.select_related('doctor')
        context['lab_tests'] = patient.lab_tests.prefetch_related(
            'neuro_protein_results', 'blood_test_results'
        )[:10]
        context['lab_test_count'] = patient.lab_tests.count()
        context['sessions'] = patient.monitoring_sessions.all()
        context['active_session'] = patient.monitoring_sessions.filter(is_active=True).first()

        # Grafik: har bir neyro-oqsil turi bo'yicha vaqt davomida o'zgarish
        results = (
            NeuroProteinResult.objects.filter(lab_test__patient=patient)
            .select_related('lab_test')
            .order_by('lab_test__test_date', 'created_at')
        )
        # Har bir oqsil alohida grafikda: birliklari va qiymat diapazonlari keskin farq
        # qiladi (NSE ~10–30 ng/ml, S100B ~1 µg/L), bitta o'qda kichiklari ko'rinmay qoladi.
        series = {}
        for result in results:
            label = result.get_protein_type_display()
            entry = series.setdefault(label, {
                'label': label, 'unit': result.unit, 'points': [],
                'ref_min': None, 'ref_max': None,
            })
            entry['points'].append({
                't': result.lab_test.test_date.isoformat(),
                'x': timezone.localtime(result.lab_test.test_date).strftime('%d.%m %H:%M'),
                'y': float(result.value),
                'abnormal': result.is_abnormal,
            })
            # Grafikdagi me'yor chizig'i uchun eng so'nggi kiritilgan me'yor olinadi
            if result.reference_range_min is not None:
                entry['ref_min'] = float(result.reference_range_min)
            if result.reference_range_max is not None:
                entry['ref_max'] = float(result.reference_range_max)
        for entry in series.values():
            latest = entry['points'][-1]
            entry['latest'] = latest['y']
            entry['latest_abnormal'] = latest['abnormal']
        context['protein_chart'] = list(series.values())
        return context


class PatientCreateView(CapabilityRequiredMixin, SuccessMessageMixin, CreateView):
    """Yangi bemor qo'shish"""

    capability = MANAGE_PATIENTS
    model = Patient
    form_class = PatientForm
    template_name = 'patients/patient_form.html'
    success_message = "Bemor muvaffaqiyatli qo'shildi"

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        return super().form_valid(form)

    def get_success_url(self):
        return reverse('patient-detail', kwargs={'pk': self.object.pk})


class PatientUpdateView(CapabilityRequiredMixin, SuccessMessageMixin, UpdateView):
    """Bemor ma'lumotlarini yangilash"""

    capability = MANAGE_PATIENTS
    model = Patient
    form_class = PatientUpdateForm
    template_name = 'patients/patient_form.html'
    success_message = "Bemor ma'lumotlari yangilandi"

    @transaction.atomic
    def form_valid(self, form):
        response = super().form_valid(form)
        if not self.object.is_active:
            # Chiqarilgan bemorning monitoringi ochiq qolib ketmasin
            for session in self.object.monitoring_sessions.filter(is_active=True):
                session.close()
                messages.info(self.request, 'Faol monitoring sessiyasi ham yakunlandi')
        return response

    def get_success_url(self):
        return reverse('patient-detail', kwargs={'pk': self.object.pk})


class MedicalHistoryCreateView(CapabilityRequiredMixin, SuccessMessageMixin, CreateView):
    """Bemor tibbiy tarixiga yozuv qo'shish"""

    capability = WRITE_HISTORY
    model = MedicalHistory
    form_class = MedicalHistoryForm
    template_name = 'patients/history_form.html'
    success_message = "Tibbiy tarixga yozuv qo'shildi"

    def dispatch(self, request, *args, **kwargs):
        # .get() 500 qaytarardi, endi 404
        self.patient = get_object_or_404(Patient, pk=kwargs['patient_pk'])
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['patient'] = self.patient
        return context

    def form_valid(self, form):
        form.instance.patient = self.patient
        form.instance.doctor = self.request.user
        return super().form_valid(form)

    def get_success_url(self):
        return reverse('patient-detail', kwargs={'pk': self.patient.pk})
