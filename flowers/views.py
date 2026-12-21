from rest_framework import mixins, viewsets
from rest_framework.permissions import AllowAny, IsAuthenticated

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
