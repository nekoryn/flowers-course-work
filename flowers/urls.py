"""Маршруты REST API приложения flowers."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import BouquetViewSet, OrderViewSet

router = DefaultRouter()
router.register("bouquets", BouquetViewSet, basename="bouquet")
router.register("orders", OrderViewSet, basename="order")

urlpatterns = [
    path("", include(router.urls)),
]
