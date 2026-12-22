"""
URL configuration for NeuroMonitor project.
"""
from django.contrib import admin
from django.urls import path, include

from apps.analytics.views import ProtectedMediaView
from apps.core.views import AuditLogView, HelpView, healthz

urlpatterns = [
    path('admin/', admin.site.urls),
    path('yordam/', HelpView.as_view(), name='help'),
    path('audit/', AuditLogView.as_view(), name='audit-log'),
    path('media/<path:path>', ProtectedMediaView.as_view(), name='protected-media'),
    path('healthz/', healthz, name='healthz'),
    path('', include('apps.patients.urls')),
    path('monitoring/', include('apps.monitoring.urls')),
    path('laboratory/', include('apps.laboratory.urls')),
    path('analytics/', include('apps.analytics.urls')),
    path('accounts/', include('apps.users.urls')),
]

# Admin site customization
admin.site.site_header = "NeuroMonitor Admin"
admin.site.site_title = "NeuroMonitor"
admin.site.index_title = "Tizim boshqaruvi"
