from datetime import date
from unittest.mock import patch

from django.contrib.auth import get_user_model
from rest_framework.test import APIClient, APITestCase

from .models import Bouquet, Occasion, Order


class OrderApiTests(APITestCase):
    """Проверяет права доступа и правило минимальной даты доставки."""

    @classmethod
    def setUpTestData(cls):
        cls.occasion = Occasion.objects.create(name="День рождения")
        cls.bouquet = Bouquet.objects.create(
            name="Розовое утро",
            occasion=cls.occasion,
            price="2500.00",
            stems=9,
            seasonal=True,
        )

        user_model = get_user_model()
        cls.anna = user_model.objects.create_user(
            username="anna",
            password="password123",
        )
        cls.boris = user_model.objects.create_user(
            username="boris",
            password="password123",
        )

    def setUp(self):
        self.client = APIClient()

    def test_valid_order_is_created_with_correct_owner(self):
        """Доставка на завтра после Нового года должна сохраниться."""
        self.client.force_authenticate(user=self.anna)

        with patch(
            "flowers.serializers.timezone.localdate",
            return_value=date(2030, 12, 31),
        ):
            response = self.client.post(
                "/api/orders/",
                {
                    "bouquet": self.bouquet.pk,
                    "delivery_date": "2031-01-01",
                },
                format="json",
            )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(Order.objects.count(), 1)

        order = Order.objects.get()
        self.assertEqual(order.owner, self.anna)
        self.assertEqual(order.bouquet, self.bouquet)
        self.assertEqual(order.delivery_date, date(2031, 1, 1))

    def test_same_day_delivery_is_rejected_and_database_is_unchanged(self):
        """Заказ на сегодня возвращает 400, а прежний заказ не меняется."""
        self.client.force_authenticate(user=self.anna)

        with patch(
            "flowers.serializers.timezone.localdate",
            return_value=date(2030, 12, 31),
        ):
            valid_response = self.client.post(
                "/api/orders/",
                {
                    "bouquet": self.bouquet.pk,
                    "delivery_date": "2031-01-01",
                },
                format="json",
            )
            invalid_response = self.client.post(
                "/api/orders/",
                {
                    "bouquet": self.bouquet.pk,
                    "delivery_date": "2030-12-31",
                },
                format="json",
            )

        self.assertEqual(valid_response.status_code, 201)
        self.assertEqual(invalid_response.status_code, 400)
        self.assertIn("delivery_date", invalid_response.data)
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(
            Order.objects.get().delivery_date,
            date(2031, 1, 1),
        )

    def test_anonymous_order_is_forbidden(self):
        """Гость не может создать личный заказ."""
        response = self.client.post(
            "/api/orders/",
            {
                "bouquet": self.bouquet.pk,
                "delivery_date": "2031-01-01",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(Order.objects.count(), 0)

    def test_user_sees_only_own_orders(self):
        """В личном списке остаются только заказы вошедшего пользователя."""
        anna_order = Order.objects.create(
            bouquet=self.bouquet,
            owner=self.anna,
            delivery_date=date(2030, 12, 31),
        )
        Order.objects.create(
            bouquet=self.bouquet,
            owner=self.boris,
            delivery_date=date(2030, 12, 31),
        )
        self.client.force_authenticate(user=self.anna)

        response = self.client.get("/api/orders/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["results"]), 1)
        self.assertEqual(response.data["results"][0]["id"], anna_order.pk)
        self.assertEqual(Order.objects.count(), 2)
