import secrets
import time
from contextvars import ContextVar

from django.conf import settings

_current_request = ContextVar('current_request', default=None)


def get_current_request():
    """Joriy so'rov (audit jurnali foydalanuvchi va IP'ni shu yerdan oladi)."""
    return _current_request.get()


def client_ip(request):
    """Mijoz IP manzili.

    X-Forwarded-For'ni mijozning o'zi soxtalashtira oladi, shuning uchun faqat
    ishonchli proksi yoqilganda va faqat proksi qo'shgan OXIRGI qiymat olinadi.
    """
    if request is None:
        return None
    if settings.TRUST_PROXY:
        forwarded = request.META.get('HTTP_X_FORWARDED_FOR', '')
        last = forwarded.split(',')[-1].strip()
        if last:
            return last
    return request.META.get('REMOTE_ADDR') or None


class CurrentRequestMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            # Faol foydalanuvchining seansi uzayadi, lekin yozuv ko'pi bilan 5 daqiqada bir marta
            now = int(time.time())
            if now - request.session.get('last_seen', 0) > 300:
                request.session['last_seen'] = now
        token = _current_request.set(request)
        try:
            return self.get_response(request)
        finally:
            _current_request.reset(token)


class SecurityHeadersMiddleware:
    """Content-Security-Policy va shaxsiy ma'lumotli sahifalarni keshlamaslik.

    Barcha skriptlar lokal; sahifa ichidagi <script> faqat shu so'rovning
    nonce'i bilan ishlaydi — kiritilgan (XSS) skript bajarilmaydi.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.csp_nonce = secrets.token_urlsafe(16)
        response = self.get_response(request)
        response.headers.setdefault('Content-Security-Policy', '; '.join([
            "default-src 'self'",
            f"script-src 'self' 'nonce-{request.csp_nonce}'",
            # Chart.js va progress chiziqlari inline style ishlatadi
            "style-src 'self' 'unsafe-inline'",
            "img-src 'self' data:",
            "object-src 'none'",
            "base-uri 'self'",
            "form-action 'self'",
            "frame-ancestors 'none'",
        ]))
        response.headers.setdefault('Permissions-Policy', 'camera=(), microphone=(), geolocation=()')
        user = getattr(request, 'user', None)
        if user is not None and user.is_authenticated:
            # Chiqishdan keyin "Orqaga" tugmasi bemor ma'lumotini ko'rsatmasligi uchun
            response.headers.setdefault('Cache-Control', 'private, no-store')
        return response
