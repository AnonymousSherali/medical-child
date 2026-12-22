from django.db.models import Q


def search_filter(query, fields):
    """Har bir so'z maydonlarning birortasida uchrashi kerak: "Ali Valiyev" ham topiladi."""
    condition = Q()
    for word in query.split()[:6]:
        condition &= Q(*[(f'{field}__icontains', word) for field in fields], _connector=Q.OR)
    return condition
