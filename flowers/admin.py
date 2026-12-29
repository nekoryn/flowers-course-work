"""Настройка админки, истории и выгрузки букетов в XLSX."""

from django.contrib import admin
from import_export import resources
from import_export.admin import ImportExportModelAdmin
from import_export.formats import base_formats
from simple_history.admin import SimpleHistoryAdmin

from .models import Bouquet, Occasion, Order


class OrderInline(admin.TabularInline):
    """Показывает заказы букета на той же странице."""

    model = Order
    extra = 0
    fields = ["owner", "delivery_date"]
    autocomplete_fields = ["owner"]


class BouquetResource(resources.ModelResource):
    """Настраивает состав и представление колонок XLSX-файла."""

    class Meta:
        """Состав и порядок колонок ресурса букета."""

        model = Bouquet
        fields = ("id", "occasion", "price")
        export_order = ("id", "occasion", "price")

    def dehydrate_occasion(self, bouquet):
        """Записывает в колонку повода его название, а не внешний ключ."""
        return bouquet.occasion.name

    def dehydrate_price(self, bouquet):
        """Форматирует цену с двумя знаками после десятичной точки."""
        return f"{bouquet.price:.2f}"


@admin.register(Occasion)
class OccasionAdmin(admin.ModelAdmin):
    """Список поводов с поиском по названию."""

    list_display = ["name"]
    search_fields = ["name"]


@admin.register(Bouquet)
class BouquetAdmin(ImportExportModelAdmin, SimpleHistoryAdmin):
    """Карточка букета с поиском, фильтрами, заказами, историей и XLSX."""

    resource_classes = [BouquetResource]
    export_formats = [base_formats.XLSX]
    skip_export_form = True
    inlines = [OrderInline]
    list_display = [
        "name",
        "occasion",
        "price",
        "stems",
        "seasonal",
        "archived",
        "order_count",
    ]
    search_fields = ["name", "occasion__name"]
    list_filter = ["occasion", "seasonal", "archived"]
    fieldsets = [
        ("Основные сведения", {"fields": ["name", "occasion", "price"]}),
        ("Характеристики", {"fields": ["stems", "seasonal", "archived"]}),
    ]

    def get_export_queryset(self, request):
        """Оставляет поиск и фильтры админки, добавляя связанные поводы и порядок."""
        return (
            super()
            .get_export_queryset(request)
            .select_related("occasion")
            .order_by("id")
        )

    @admin.display(description="Количество заказов")
    def order_count(self, bouquet):
        """Возвращает число заказов, в которых есть этот букет."""
        return bouquet.orders.count()


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    """Список заказов с поиском по букету и покупателю."""

    list_display = ["bouquet", "owner", "delivery_date"]
    search_fields = ["bouquet__name", "owner__username"]
    list_filter = ["delivery_date"]
