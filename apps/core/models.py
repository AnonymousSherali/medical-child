from django.conf import settings
from django.db import models


class AuditLog(models.Model):
    """Kim, qachon, nimani o'zgartirgani. Yozuvlar tahrirlanmaydi."""

    ACTION_CHOICES = [
        ('create', 'Yaratildi'),
        ('update', "O'zgartirildi"),
        ('delete', "O'chirildi"),
        ('export', 'Eksport'),
        ('login', 'Kirish'),
        ('login_failed', 'Muvaffaqiyatsiz kirish'),
        ('login_blocked', 'Kirish bloklandi'),
        ('logout', 'Chiqish'),
    ]

    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Vaqt')
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='+', verbose_name='Foydalanuvchi',
    )
    username = models.CharField(max_length=150, blank=True, verbose_name='Login')
    action = models.CharField(max_length=20, choices=ACTION_CHOICES, verbose_name='Amal')
    object_type = models.CharField(max_length=100, blank=True, verbose_name='Obyekt turi')
    object_id = models.CharField(max_length=64, blank=True, verbose_name='Obyekt ID')
    object_repr = models.CharField(max_length=255, blank=True, verbose_name='Obyekt')
    changes = models.JSONField(default=dict, blank=True, verbose_name="O'zgarishlar")
    ip_address = models.GenericIPAddressField(null=True, blank=True, verbose_name='IP')

    class Meta:
        verbose_name = 'Audit yozuvi'
        verbose_name_plural = 'Audit jurnali'
        ordering = ['-created_at', '-id']
        indexes = [
            models.Index(fields=['-created_at']),
            models.Index(fields=['username', 'action', 'created_at']),
        ]

    def __str__(self):
        return f'{self.created_at:%Y-%m-%d %H:%M} {self.username} {self.get_action_display()}'
