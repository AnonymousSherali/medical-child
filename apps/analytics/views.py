from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.files.base import ContentFile
from django.db.models import Avg, Count, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, DetailView, ListView, TemplateView

from apps.core import audit
from apps.core.permissions import EXPORT_DATA, CapabilityRequiredMixin
from apps.laboratory.models import LabTest, NeuroProteinResult
from apps.monitoring.models import MonitoringSession
from apps.patients.models import Patient

from .exports import PATIENT_HEADER, RESULT_HEADER, build_report, csv_response, patient_row, result_row
from .forms import ReportForm
from .models import Report, Statistics


class AnalyticsDashboardView(LoginRequiredMixin, TemplateView):
    """Analitika dashboard — umumiy ko'rsatkichlar va taqsimotlar."""

    template_name = 'analytics/dashboard.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        context.update(Patient.objects.aggregate(
            total_patients=Count('id'),
            active_patients=Count('id', filter=Q(is_active=True)),
            preterm_patients=Count('id', filter=Q(gestational_age__lt=37)),
            avg_gestational_age=Avg('gestational_age'),
            avg_birth_weight=Avg('birth_weight'),
        ))
        context.update(LabTest.objects.aggregate(
            total_tests=Count('id'), completed_tests=Count('id', filter=Q(is_completed=True)),
        ))
        context['pending_tests'] = context['total_tests'] - context['completed_tests']

        results = NeuroProteinResult.objects.order_by()
        # Oqsil turi bo'yicha taqsimot
        protein_labels = dict(NeuroProteinResult.PROTEIN_TYPE_CHOICES)
        # Bitta GROUP BY so'rovi (avval har bir tur uchun 2 ta qo'shimcha so'rov bajarilardi)
        rows = (
            results.values('protein_type')
            .annotate(
                total=Count('id'),
                abnormal=Count('id', filter=Q(is_abnormal=True)),
                average=Avg('value'),
            )
            .order_by('protein_type')
        )
        protein_stats = [
            {
                'label': protein_labels.get(row['protein_type'], row['protein_type']),
                'total': row['total'],
                'abnormal': row['abnormal'],
                'normal': row['total'] - row['abnormal'],
                'average': row['average'],
            }
            for row in rows
        ]
        context['protein_stats'] = protein_stats
        context['total_results'] = sum(s['total'] for s in protein_stats)
        context['abnormal_results'] = sum(s['abnormal'] for s in protein_stats)
        context['protein_chart'] = {
            'labels': [s['label'] for s in protein_stats],
            'normal': [s['normal'] for s in protein_stats],
            'abnormal': [s['abnormal'] for s in protein_stats],
        }
        context['test_status_chart'] = {
            'labels': ['Tugallangan', 'Jarayonda'],
            'values': [context['completed_tests'], context['pending_tests']],
        }

        context.update(MonitoringSession.objects.aggregate(
            total_sessions=Count('id'), active_sessions=Count('id', filter=Q(is_active=True)),
        ))

        context['recent_reports'] = Report.objects.select_related('patient', 'created_by')[:5]
        context['recent_tests'] = LabTest.objects.select_related('patient')[:5]
        return context


class ReportListView(LoginRequiredMixin, ListView):
    """Hisobotlar ro'yxati"""

    model = Report
    template_name = 'analytics/report_list.html'
    context_object_name = 'reports'
    paginate_by = 20

    def get_queryset(self):
        return Report.objects.select_related('patient', 'created_by')


class ReportDetailView(LoginRequiredMixin, DetailView):
    """Hisobot tafsilotlari"""

    model = Report
    template_name = 'analytics/report_detail.html'
    context_object_name = 'report'

    def get_queryset(self):
        return Report.objects.select_related('patient', 'created_by')


class StatisticsView(LoginRequiredMixin, ListView):
    """Kunlik statistika yozuvlari"""

    model = Statistics
    template_name = 'analytics/statistics.html'
    context_object_name = 'statistics'
    paginate_by = 30

    def get_context_data(self, **kwargs):
        now = Statistics.current()
        return super().get_context_data(current_cards=[
            ('Jami bemorlar', now.total_patients, 'fa-baby'),
            ('Faol bemorlar', now.active_patients, 'fa-bed-pulse'),
            ('Jami tahlillar', now.total_tests, 'fa-flask-vial'),
            ('Chetlashgan natijalar', now.abnormal_results, 'fa-triangle-exclamation'),
        ], **kwargs)


class ReportCreateView(CapabilityRequiredMixin, CreateView):
    """Hisobot yaratish: Excel fayl darhol tayyorlanadi."""

    capability = EXPORT_DATA
    model = Report
    form_class = ReportForm
    template_name = 'analytics/report_form.html'

    def form_valid(self, form):
        report = form.save(commit=False)
        report.created_by = self.request.user
        report.file_type = 'xlsx'
        report.is_generated = True
        report.file.save('hisobot.xlsx', ContentFile(build_report(report)), save=False)
        report.save()
        messages.success(self.request, 'Hisobot tayyor — faylni yuklab olishingiz mumkin')
        return redirect('report-detail', pk=report.pk)


class ProtectedMediaView(CapabilityRequiredMixin, View):
    """Hisobot fayli faqat ruxsati bor xodimga beriladi va yuklab olish qayd qilinadi."""

    capability = EXPORT_DATA

    def get(self, request, path):
        report = get_object_or_404(Report, file=path)
        try:
            handle = report.file.open('rb')
        except FileNotFoundError as error:
            raise Http404 from error
        audit.log('export', report, label=f'Hisobot fayli: {report.title}')
        extension = path.rsplit('.', 1)[-1]
        return FileResponse(handle, as_attachment=True, filename=f'hisobot-{report.pk}.{extension}')


class PatientExportView(CapabilityRequiredMixin, View):
    """Bemorlar ro'yxatini CSV formatda yuklab olish (Excel'da ochiladi)."""

    capability = EXPORT_DATA

    def get(self, request):
        audit.log('export', label="Bemorlar ro'yxati (CSV)")
        rows = (patient_row(p) for p in Patient.objects.iterator())
        return csv_response(f'bemorlar-{timezone.localdate():%Y-%m-%d}.csv', PATIENT_HEADER, rows)


class NeuroProteinExportView(CapabilityRequiredMixin, View):
    """Neyro-oqsil natijalarini CSV formatda yuklab olish."""

    capability = EXPORT_DATA

    def get(self, request):
        audit.log('export', label='Neyro-oqsil natijalari (CSV)')
        results = NeuroProteinResult.objects.select_related('lab_test__patient').iterator()
        return csv_response(
            f'neyro-oqsillar-{timezone.localdate():%Y-%m-%d}.csv', RESULT_HEADER,
            (result_row(r) for r in results),
        )
