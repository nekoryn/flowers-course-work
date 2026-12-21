from django.contrib import admin
from import_export import resources
from import_export.admin import ImportExportModelAdmin
from import_export.formats import base_formats
from simple_history.admin import SimpleHistoryAdmin

from .models import Bouquet, Occasion, Order


class BouquetResource(resources.ModelResource):
    """Настраивает состав и представление колонок XLSX-файла."""

    class Meta:
        model = Bouquet
        fields = ("id", "occasion", "price")
        export_order = ("id", "occasion", "price")

    def get_export_queryset(self, request):
        return (
            super()
            .get_export_queryset(request)
            .select_related("occasion")
            .order_by("id")
        )

    def dehydrate_occasion(self, bouquet):
        return bouquet.occasion.name

    def dehydrate_price(self, bouquet):
        return f"{bouquet.price:.2f}"


@admin.register(Occasion)
class OccasionAdmin(admin.ModelAdmin):
    pass


@admin.register(Bouquet)
class BouquetAdmin(ImportExportModelAdmin, SimpleHistoryAdmin):
    resource_classes = [BouquetResource]
    export_formats = [base_formats.XLSX]
    skip_export_form = True


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    pass
