"""Конфигурация приложения flowers."""

from django.apps import AppConfig


class FlowersConfig(AppConfig):
    """Название и стандартный тип первичного ключа приложения."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "flowers"
    verbose_name = "Интернет-магазин цветов"
