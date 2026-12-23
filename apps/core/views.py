from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import connection
from django.db.models import Q
from django.http import JsonResponse
from django.views.generic import ListView, TemplateView

from .models import AuditLog
from .permissions import VIEW_AUDIT, CapabilityRequiredMixin


class HelpView(LoginRequiredMixin, TemplateView):
    """Foydalanuvchi qo'llanmasi va tibbiy atamalar lug'ati."""

    template_name = 'core/help.html'


class AuditLogView(CapabilityRequiredMixin, ListView):
    """Audit jurnali — faqat o'qish uchun."""

    capability = VIEW_AUDIT
    template_name = 'core/audit_log.html'
    context_object_name = 'entries'
    paginate_by = 50

    def get_queryset(self):
        queryset = AuditLog.objects.all()
        query = self.request.GET.get('q', '').strip()
        if query:
            queryset = queryset.filter(Q(username__icontains=query) | Q(object_repr__icontains=query))
        action = self.request.GET.get('action', '')
        if action:
            queryset = queryset.filter(action=action)
        return queryset

    def get_context_data(self, **kwargs):
        return super().get_context_data(
            actions=AuditLog.ACTION_CHOICES,
            selected_action=self.request.GET.get('action', ''),
            query=self.request.GET.get('q', ''),
            **kwargs,
        )


def healthz(request):
    """Monitoring/load balancer uchun: server va baza ishlayaptimi."""
    with connection.cursor() as cursor:
        cursor.execute('SELECT 1')
    return JsonResponse({'status': 'ok'})
