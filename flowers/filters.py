"""Фильтры каталога букетов для параметров запроса."""

import django_filters

from .models import Bouquet


class BouquetFilter(django_filters.FilterSet):
    """Преобразует параметры адреса в условия выборки букетов."""

    occasion = django_filters.NumberFilter(field_name="occasion_id")
    price_max = django_filters.NumberFilter(field_name="price", lookup_expr="lte")
    min_stems = django_filters.NumberFilter(field_name="stems", lookup_expr="gte")
    seasonal = django_filters.BooleanFilter(field_name="seasonal")
    archived = django_filters.BooleanFilter(field_name="archived")

    class Meta:
        model = Bouquet
        fields = [
            "occasion",
            "price_max",
            "min_stems",
            "seasonal",
            "archived",
        ]
