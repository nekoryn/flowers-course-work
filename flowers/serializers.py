from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers

from .models import Bouquet, Order


class BouquetSerializer(serializers.ModelSerializer):
    """Преобразует букеты в JSON для публичного каталога."""

    class Meta:
        model = Bouquet
        fields = [
            "id",
            "name",
            "occasion",
            "price",
            "stems",
            "seasonal",
            "archived",
        ]


class OrderSerializer(serializers.ModelSerializer):
    """Преобразует заказы и проверяет введённые данные."""

    owner = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = Order
        fields = ["id", "bouquet", "owner", "delivery_date"]

    def validate_delivery_date(self, value):
        earliest_date = timezone.localdate() + timedelta(days=1)
        if value < earliest_date:
            raise serializers.ValidationError(
                "Доставка возможна начиная с завтрашнего дня."
            )
        return value
