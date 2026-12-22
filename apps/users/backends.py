from datetime import timedelta

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.utils import timezone

from apps.core.middleware import client_ip


def is_locked(username, ip):
    """Oxirgi muvaffaqiyatli kirishdan keyingi xatolar soni limitdan oshganmi.

    Baza (audit jurnali) orqali sanaladi — bir nechta gunicorn worker bo'lsa ham
    hisob umumiy. IP bilan birga: begona odam shifokorni uzoqdan bloklay olmaydi.
    """
    from apps.core.models import AuditLog

    since = timezone.now() - timedelta(minutes=settings.LOGIN_LOCKOUT_MINUTES)
    attempts = AuditLog.objects.filter(username=username[:150], ip_address=ip, created_at__gte=since)
    last_login = attempts.filter(action='login').values_list('created_at', flat=True).first()
    failures = attempts.filter(action='login_failed')
    if last_login:
        failures = failures.filter(created_at__gt=last_login)
    return failures.count() >= settings.LOGIN_FAILURE_LIMIT


class LockoutBackend:
    """Parolni terib topishdan himoya — sayt va admin panel logini uchun bir xil.

    BaseBackend'dan meros olinmaydi: u get_user() -> None beradi va force_login
    seansni shu backend'ga bog'lab, foydalanuvchini tanimay qo'yadi.
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        if request is None or not username:
            return None
        if is_locked(username, client_ip(request)):
            request.login_locked = True
            raise PermissionDenied
        return None
