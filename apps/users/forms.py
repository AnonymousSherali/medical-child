from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import CustomUser


LABELS = {
    'username': 'Foydalanuvchi nomi (login)', 'first_name': 'Ism', 'last_name': 'Familiya',
    'email': 'Elektron pochta',
}
PASSWORD_HELP = (
    "Kamida 10 belgi. Ismingizga o'xshash, ko'p ishlatiladigan yoki faqat raqamlardan iborat parol qabul qilinmaydi."
)


class CustomUserCreationForm(UserCreationForm):
    """Administrator yangi xodim hisobini yaratadigan forma."""

    class Meta:
        model = CustomUser
        fields = ('username', 'first_name', 'last_name', 'email', 'role', 'phone', 'department')
        labels = LABELS
        help_texts = {'username': 'Lotin harflari, raqamlar va @ . + - _ belgilari.'}
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control', 'autocomplete': 'off'}),
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'role': forms.Select(attrs={'class': 'form-select'}),
            'phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+998 90 123 45 67'}),
            'department': forms.TextInput(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['password1'].widget.attrs['class'] = 'form-control'
        self.fields['password2'].widget.attrs['class'] = 'form-control'
        self.fields['password1'].help_text = PASSWORD_HELP


class ProfileForm(forms.ModelForm):
    """Foydalanuvchi o'z ma'lumotlarini tahrirlaydi (rol va login o'zgarmaydi)."""

    class Meta:
        model = CustomUser
        fields = ('first_name', 'last_name', 'email', 'phone', 'department')
        labels = LABELS
        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+998 90 123 45 67'}),
            'department': forms.TextInput(attrs={'class': 'form-control'}),
        }
