from django.urls import path

from . import views

urlpatterns = [
    path('', views.AnalyticsDashboardView.as_view(), name='analytics-dashboard'),
    path('reports/', views.ReportListView.as_view(), name='report-list'),
    path('reports/create/', views.ReportCreateView.as_view(), name='report-create'),
    path('reports/<int:pk>/', views.ReportDetailView.as_view(), name='report-detail'),
    path('statistics/', views.StatisticsView.as_view(), name='statistics'),
    path('export/patients/', views.PatientExportView.as_view(), name='export-patients'),
    path('export/neuroprotein/', views.NeuroProteinExportView.as_view(), name='export-neuroprotein'),
]
