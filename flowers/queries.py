"""Показательные ORM-запросы для сложных условий из пункта 11."""

from django.db.models import Q

from .models import Bouquet


def seasonal_or_cheap_for_occasion(occasion_id, max_price=2000):
    """Сезонные ИЛИ недорогие букеты выбранного повода, НО НЕ архивные."""
    condition = (
        (Q(seasonal=True) | Q(price__lte=max_price))
        & Q(occasion_id=occasion_id)
        & ~Q(archived=True)
    )
    return Bouquet.objects.filter(condition).order_by("name", "id")


def large_or_expensive_nonseasonal_for_occasion(
    occasion_id, min_stems=11, min_price=4000
):
    """Большие ИЛИ дорогие букеты выбранного повода, НО НЕ сезонные."""
    condition = (
        (Q(stems__gte=min_stems) | Q(price__gte=min_price))
        & Q(occasion_id=occasion_id)
        & ~Q(seasonal=True)
    )
    return Bouquet.objects.filter(condition).order_by("name", "id")
