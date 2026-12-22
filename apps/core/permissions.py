"""Rollar va ruxsatlar — yagona manba.

Barcha xodimlar ma'lumotni KO'RA oladi; quyidagi amallar esa rolga bog'liq.
Bo'lim tartibi boshqacha bo'lsa, faqat ROLE_CAPABILITIES'ni o'zgartirish kifoya.
"""
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied

MANAGE_PATIENTS = 'manage_patients'      # bemor qo'shish/tahrirlash/chiqarish
WRITE_HISTORY = 'write_history'          # tibbiy tarixga yozuv
MANAGE_MONITORING = 'manage_monitoring'  # sessiya va hayotiy ko'rsatkichlar
ASSESS_NEURO = 'assess_neuro'            # nevrologik baholash
ORDER_TESTS = 'order_tests'              # tahlil buyurtmasi
ENTER_RESULTS = 'enter_results'          # laboratoriya natijalari
EXPORT_DATA = 'export_data'              # eksport va hisobotlar
VIEW_AUDIT = 'view_audit'                # audit jurnali

ALL_CAPABILITIES = frozenset({
    MANAGE_PATIENTS, WRITE_HISTORY, MANAGE_MONITORING, ASSESS_NEURO,
    ORDER_TESTS, ENTER_RESULTS, EXPORT_DATA, VIEW_AUDIT,
})

ROLE_CAPABILITIES = {
    'doctor': ALL_CAPABILITIES - {VIEW_AUDIT},
    'nurse': frozenset({WRITE_HISTORY, MANAGE_MONITORING}),
    'lab_tech': frozenset({ENTER_RESULTS}),
    'admin': ALL_CAPABILITIES,
}


def capabilities_for(user):
    if not getattr(user, 'is_authenticated', False):
        return frozenset()
    if user.is_superuser:
        return ALL_CAPABILITIES
    return ROLE_CAPABILITIES.get(user.role, frozenset())


class CapabilityRequiredMixin(LoginRequiredMixin):
    """View'ga `capability` bering: kirmagan -> login, ruxsatsiz -> 403."""

    capability = None

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and self.capability not in capabilities_for(request.user):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)
