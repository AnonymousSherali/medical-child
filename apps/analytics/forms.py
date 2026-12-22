from django import forms

from .models import Report


class ReportForm(forms.ModelForm):
    class Meta:
        model = Report
        fields = ['title', 'report_type', 'patient', 'date_from', 'date_to', 'description']
        widgets = {
            'date_from': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'date_to': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'description': forms.Textarea(attrs={'rows': 3}),
        }
        help_texts = {
            'patient': "Bemor xulosasi uchun majburiy. Boshqa turlarda bo'sh qoldirsangiz, barcha bemorlar olinadi.",
            'date_from': "Bo'sh qoldirilsa — cheklovsiz.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # "Maxsus" hisobotga fayl admin panelda qo'lda biriktiriladi
        self.fields['report_type'].choices = [
            choice for choice in Report.REPORT_TYPE_CHOICES if choice[0] != 'custom'
        ]
        self.fields['patient'].queryset = self.fields['patient'].queryset.order_by('last_name', 'first_name')

    def clean(self):
        cleaned = super().clean()
        if cleaned.get('report_type') == 'patient_summary' and not cleaned.get('patient'):
            self.add_error('patient', 'Bemor xulosasi uchun bemorni tanlang')
        start, end = cleaned.get('date_from'), cleaned.get('date_to')
        if start and end and start > end:
            self.add_error('date_to', "Tugash sanasi boshlanish sanasidan oldin bo'lishi mumkin emas")
        return cleaned
