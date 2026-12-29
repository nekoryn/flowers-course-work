"""Модели каталога букетов и личных заказов."""

from django.conf import settings
from django.db import models
from simple_history.models import HistoricalRecords


class Occasion(models.Model):
    """Повод, для которого подбирается букет."""

    name = models.CharField("Название", max_length=100)

    class Meta:
        verbose_name = "Повод"
        verbose_name_plural = "Поводы"

    def __str__(self):
        return self.name


class Bouquet(models.Model):
    """Букет, доступный в каталоге магазина."""

    name = models.CharField("Название", max_length=150)
    occasion = models.ForeignKey(
        Occasion,
        on_delete=models.PROTECT,
        related_name="bouquets",
        verbose_name="Повод",
    )
    price = models.DecimalField("Цена", max_digits=10, decimal_places=2)
    stems = models.PositiveIntegerField("Количество стеблей")
    seasonal = models.BooleanField("Сезонный", default=False)
    archived = models.BooleanField("В архиве", default=False)
    history = HistoricalRecords()

    class Meta:
        ordering = ["name", "id"]
        verbose_name = "Букет"
        verbose_name_plural = "Букеты"

    def __str__(self):
        return self.name


class Order(models.Model):
    """Личный заказ пользователя."""

    bouquet = models.ForeignKey(
        Bouquet,
        on_delete=models.PROTECT,
        related_name="orders",
        verbose_name="Букет",
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="flower_orders",
        verbose_name="Покупатель",
    )
    delivery_date = models.DateField("Дата доставки")

    class Meta:
        ordering = ["delivery_date", "id"]
        verbose_name = "Заказ"
        verbose_name_plural = "Заказы"

    def __str__(self):
        return f"Заказ «{self.bouquet}» для {self.owner}"
