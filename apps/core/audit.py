"""Tibbiy modellar o'zgarishini avtomatik qayd qilish (sayt va admin panel uchun bir xil)."""
import ipaddress

from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.db.models.signals import post_delete, post_save, pre_save

from .middleware import client_ip, get_current_request

AUDITED_MODELS = [
    'patients.Patient', 'patients.MedicalHistory',
    'monitoring.MonitoringSession', 'monitoring.VitalSigns', 'monitoring.NeurologicalAssessment',
    'laboratory.LabTest', 'laboratory.NeuroProteinResult', 'laboratory.BloodTestResult',
    'analytics.Report', 'users.CustomUser',
]
IGNORED_FIELDS = {'updated_at', 'last_login', 'created_at'}
SECRET_FIELDS = {'password'}


def _valid_ip(value):
    try:
        return str(ipaddress.ip_address(value))
    except ValueError:
        return None


def log(action, obj=None, *, user=None, username='', changes=None, request=None, label=''):
    from .models import AuditLog

    request = request or get_current_request()
    if user is None and request is not None:
        candidate = getattr(request, 'user', None)
        if candidate is not None and candidate.is_authenticated:
            user = candidate
    return AuditLog.objects.create(
        action=action,
        user=user if user is not None and user.pk else None,
        username=(username or (user.get_username() if user else ''))[:150],
        object_type=str(obj._meta.verbose_name)[:100] if obj is not None else '',
        object_id=str(obj.pk) if obj is not None else '',
        object_repr=(label or (str(obj) if obj is not None else ''))[:255],
        changes=changes or {},
        ip_address=_valid_ip(client_ip(request)),
    )


def _snapshot(instance):
    return {f.attname: f.value_from_object(instance) for f in instance._meta.concrete_fields}


def _before_save(sender, instance, raw=False, **kwargs):
    if raw or not instance.pk:
        return
    old = sender._base_manager.filter(pk=instance.pk).first()
    instance._audit_before = _snapshot(old) if old else None


def _after_save(sender, instance, created, raw=False, update_fields=None, **kwargs):
    if raw:
        return
    if created:
        log('create', instance)
        return
    before = instance.__dict__.pop('_audit_before', None)
    if before is None:
        return
    changes = {}
    for field in sender._meta.concrete_fields:
        name = field.attname
        if name in IGNORED_FIELDS or (update_fields is not None and field.name not in update_fields):
            continue
        # to_python: formadan kelgan '1.5' va bazadagi Decimal('1.50') teng hisoblanadi
        old, new = before[name], field.value_from_object(instance)
        if new is not None and not field.is_relation:
            new = field.to_python(new)
        if old == new:
            continue
        label = str(field.verbose_name)
        changes[label] = ['•••', '•••'] if name in SECRET_FIELDS else [
            '' if v is None else str(v) for v in (old, new)
        ]
    if changes:
        log('update', instance, changes=changes)


def _after_delete(sender, instance, **kwargs):
    log('delete', instance)


def _logged_in(sender, request, user, **kwargs):
    log('login', user=user, request=request)


def _logged_out(sender, request, user, **kwargs):
    if user is not None:
        log('logout', user=user, request=request)


def _login_failed(sender, credentials, request=None, **kwargs):
    blocked = getattr(request, 'login_locked', False)
    log('login_blocked' if blocked else 'login_failed',
        username=str(credentials.get('username') or ''), request=request)


def connect():
    for label in AUDITED_MODELS:
        pre_save.connect(_before_save, sender=label, dispatch_uid=f'audit-pre-{label}')
        post_save.connect(_after_save, sender=label, dispatch_uid=f'audit-post-{label}')
        post_delete.connect(_after_delete, sender=label, dispatch_uid=f'audit-del-{label}')
    user_logged_in.connect(_logged_in, dispatch_uid='audit-login')
    user_logged_out.connect(_logged_out, dispatch_uid='audit-logout')
    user_login_failed.connect(_login_failed, dispatch_uid='audit-login-failed')
