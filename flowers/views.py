"""ViewSet каталога букетов и личных заказов."""

from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.utils import timezone

from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from .filters import BouquetFilter
from .models import Bouquet, Order
from .serializers import (
    BouquetSerializer,
    CreateOrderFromBouquetSerializer,
    OrderSerializer,
)


class BouquetViewSet(viewsets.ReadOnlyModelViewSet):
    """Публичное чтение каталога букетов."""

    queryset = Bouquet.objects.all()
    serializer_class = BouquetSerializer
    permission_classes = [AllowAny]
    filterset_class = BouquetFilter
    search_fields = ["name"]

    def get_serializer_class(self):
        """Для HTML-формы create_orders оставляет только дату доставки."""
        if self.action == "create_orders":
            return CreateOrderFromBouquetSerializer
        return super().get_serializer_class()

    @action(methods=["get"], detail=False)
    def seasonal(self, request):
        """Возвращает сезонные букеты, которые ещё доступны в каталоге."""
        bouquets = self.get_queryset().filter(seasonal=True, archived=False)
        return self._paginated_serializer_response(bouquets)

    @action(
        methods=["get"],
        detail=False,
        url_path=r"occasion/(?P<occasion_id>\d+)",
    )
    def by_occasion(self, request, occasion_id=None):
        """Фильтрует каталог по именованному параметру пути occasion_id."""
        del request
        bouquets = self.get_queryset().filter(occasion_id=occasion_id)
        return self._paginated_serializer_response(bouquets)

    @action(methods=["get"], detail=False, url_path="price-lte")
    def price_lte(self, request):
        """Фильтрует каталог по price_max, прочитанному из query_params."""
        raw_price = request.query_params.get("price_max")
        if raw_price is None:
            return Response(
                {"price_max": ["Обязательный параметр не передан."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            max_price = Decimal(raw_price)
        except InvalidOperation:
            return Response(
                {"price_max": ["Значение должно быть числом."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not max_price.is_finite():
            return Response(
                {"price_max": ["Значение должно быть конечным числом."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        bouquets = self.get_queryset().filter(price__lte=max_price)
        return self._paginated_serializer_response(bouquets)

    def _paginated_serializer_response(self, queryset):
        """Сериализует список с учётом общей пагинации."""
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    @action(
        methods=["get", "post"],
        detail=True,
        url_path="create-orders",
        permission_classes=[IsAuthenticated],
    )
    def create_orders(self, request, pk=None):
        """Показывает форму или создаёт заказ на букет из адреса."""
        del pk
        bouquet = self.get_object()
        if request.method == "GET":
            tomorrow = timezone.localdate() + timedelta(days=1)
            return Response({"delivery_date": tomorrow.isoformat()})
        data = request.data.copy()
        data["bouquet"] = bouquet.pk
        serializer = OrderSerializer(
            data=data,
            context=self.get_serializer_context(),
        )
        serializer.is_valid(raise_exception=True)
        serializer.save(owner=request.user)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class OrderViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """Создание, просмотр и удаление только собственных заказов."""

    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Order.objects.filter(owner=self.request.user)

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)
