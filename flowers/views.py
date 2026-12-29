"""ViewSet каталога букетов и личных заказов."""

from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from .filters import BouquetFilter
from .models import Bouquet, Order
from .serializers import BouquetSerializer, OrderSerializer


class BouquetViewSet(viewsets.ReadOnlyModelViewSet):
    """Публичное чтение каталога букетов."""

    queryset = Bouquet.objects.all()
    serializer_class = BouquetSerializer
    permission_classes = [AllowAny]
    filterset_class = BouquetFilter
    search_fields = ["name"]

    @action(methods=["get"], detail=False)
    def seasonal(self, request):
        """Возвращает сезонные букеты, которые ещё доступны в каталоге."""
        bouquets = self.get_queryset().filter(seasonal=True, archived=False)
        page = self.paginate_queryset(bouquets)

        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(bouquets, many=True)
        return Response(serializer.data)

    @action(
        methods=["post"],
        detail=True,
        url_path="create-orders",
        permission_classes=[IsAuthenticated],
    )
    def create_orders(self, request, pk=None):
        """Создаёт заказ текущего пользователя на букет из адреса."""
        del pk
        bouquet = self.get_object()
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
