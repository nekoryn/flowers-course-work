"""Тесты API, админки, истории и выгрузки курсового проекта."""

from datetime import date, timedelta
from decimal import Decimal
from io import BytesIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.utils import timezone
from openpyxl import load_workbook
from rest_framework.test import APIClient, APITestCase

from .models import Bouquet, Occasion, Order
from .queries import (
    large_or_expensive_nonseasonal_for_occasion,
    seasonal_or_cheap_for_occasion,
)


class OrderApiTests(APITestCase):
    """Проверяет права доступа и правило минимальной даты доставки."""

    @classmethod
    def setUpTestData(cls):
        """Проверяет сценарий теста."""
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
        """Проверяет сценарий теста."""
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
        """Доставка на сегодня возвращает 400, а прежний заказ не меняется."""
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

    def test_user_can_delete_only_own_order(self):
        """Свой заказ удаляется с 204, чужой остаётся в базе."""
        anna_order = Order.objects.create(
            bouquet=self.bouquet,
            owner=self.anna,
            delivery_date=date(2031, 1, 1),
        )
        boris_order = Order.objects.create(
            bouquet=self.bouquet,
            owner=self.boris,
            delivery_date=date(2031, 1, 1),
        )
        self.client.force_authenticate(user=self.anna)

        foreign_delete = self.client.delete(f"/api/orders/{boris_order.pk}/")
        own_delete = self.client.delete(f"/api/orders/{anna_order.pk}/")

        self.assertEqual(foreign_delete.status_code, 404)
        self.assertEqual(own_delete.status_code, 204)
        self.assertEqual(Order.objects.count(), 1)
        self.assertTrue(Order.objects.filter(pk=boris_order.pk).exists())


class PublicCatalogTests(APITestCase):
    """Проверяет публичность чтения каталога и недоступность его изменения."""

    fixtures = ["demo.json"]

    def test_guest_reads_catalog_but_cannot_change_it(self):
        """Проверяет чтение каталога гостем и запрет изменений."""
        client = APIClient()

        self.assertEqual(client.get("/api/bouquets/").status_code, 200)
        self.assertEqual(client.get("/api/bouquets/1/").status_code, 200)
        self.assertEqual(client.get("/api/bouquets/999/").status_code, 404)
        self.assertEqual(client.post("/api/bouquets/", {}).status_code, 405)
        self.assertEqual(client.get("/api/orders/").status_code, 403)
        self.assertEqual(
            client.post(
                "/api/orders/",
                {"bouquet": 1, "delivery_date": "2031-01-01"},
                format="json",
            ).status_code,
            403,
        )
        self.assertEqual(Order.objects.count(), 0)


class CatalogFeaturesTests(APITestCase):
    """Проверяет пагинацию, пять фильтров, поиск и действие seasonal."""

    fixtures = ["demo.json"]

    def setUp(self):
        """Проверяет сценарий теста."""
        self.client = APIClient()

    def test_pagination_is_stable_and_ids_are_unique(self):
        """Проверяет страницы, уникальность id и сортировку."""
        first = self.client.get("/api/bouquets/").data
        second = self.client.get("/api/bouquets/?page=2").data

        self.assertEqual((first["count"], len(first["results"])), (12, 10))
        self.assertEqual(len(second["results"]), 2)
        items = first["results"] + second["results"]
        self.assertEqual(len({item["id"] for item in items}), 12)
        duplicate_name_ids = {
            item["id"]
            for item in items
            if item["name"] == "Весенние розы"
        }
        self.assertEqual(duplicate_name_ids, {2, 8})
        pairs = [(item["name"], item["id"]) for item in items]
        self.assertEqual(pairs, sorted(pairs))

    def test_five_filters_combination_and_empty_result(self):
        """Проверяет пять фильтров, комбинацию и пустой ответ."""
        expected_counts = {
            "occasion=1": 5,
            "price_max=3000": 7,
            "min_stems=7": 10,
            "seasonal=true": 6,
            "archived=false": 11,
            "seasonal=true&archived=false": 6,
        }

        for query, expected_count in expected_counts.items():
            with self.subTest(query=query):
                response = self.client.get(f"/api/bouquets/?{query}")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.data["count"], expected_count)
                self.assertEqual(
                    len(response.data["results"]),
                    min(expected_count, 10),
                )

        second_page = self.client.get(
            "/api/bouquets/?archived=false&page=2"
        ).data
        self.assertEqual(len(second_page["results"]), 1)

        empty = self.client.get("/api/bouquets/?price_max=100")
        self.assertEqual(empty.status_code, 200)
        self.assertEqual(empty.data["count"], 0)
        self.assertEqual(empty.data["results"], [])

    def test_search_and_seasonal_action(self):
        """Проверяет поиск по названию и действие seasonal."""
        search = self.client.get("/api/bouquets/?search=роз")
        self.assertEqual(search.status_code, 200)
        self.assertEqual(search.data["count"], 5)
        self.assertTrue(
            all(
                "роз" in item["name"].lower()
                for item in search.data["results"]
            )
        )

        seasonal = self.client.get("/api/bouquets/seasonal/")
        self.assertEqual(seasonal.status_code, 200)
        self.assertEqual(seasonal.data["count"], 6)
        self.assertTrue(
            all(
                item["seasonal"] and not item["archived"]
                for item in seasonal.data["results"]
            )
        )


class AdminConfigurationTests(APITestCase):
    """Проверяет рабочие сценарии админки, историю и XLSX-выгрузку."""

    fixtures = ["demo.json"]

    def setUp(self):
        """Проверяет сценарий теста."""
        get_user_model().objects.create_superuser(
            username="admin",
            password="admin-password",
        )
        self.client = APIClient()
        self.assertTrue(
            self.client.login(username="admin", password="admin-password")
        )

    def test_five_admin_settings_and_history(self):
        """Проверяет пять настроек админки и историю цены."""
        changelist = self.client.get("/admin/flowers/bouquet/")
        self.assertEqual(changelist.status_code, 200)
        self.assertContains(changelist, "Количество заказов")

        search = self.client.get("/admin/flowers/bouquet/?q=роз")
        self.assertEqual(search.status_code, 200)
        self.assertEqual(search.context["cl"].result_count, 5)

        filtered = self.client.get(
            "/admin/flowers/bouquet/?occasion__id__exact=1"
        )
        self.assertEqual(filtered.status_code, 200)
        self.assertEqual(filtered.context["cl"].result_count, 5)

        bouquet = Bouquet.objects.create(
            name="Проверка истории",
            occasion_id=1,
            price="2600.00",
            stems=7,
        )
        bouquet.price = "2800.00"
        bouquet.save()

        detail = self.client.get(
            f"/admin/flowers/bouquet/{bouquet.pk}/change/"
        )
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, "Основные сведения")
        self.assertContains(detail, "Характеристики")
        self.assertEqual(len(detail.context["inline_admin_formsets"]), 1)

        self.assertEqual(bouquet.history.count(), 2)
        self.assertEqual(
            [record.price for record in bouquet.history.all()],
            [Decimal("2800.00"), Decimal("2600.00")],
        )
        history_page = self.client.get(
            f"/admin/flowers/bouquet/{bouquet.pk}/history/"
        )
        self.assertEqual(history_page.status_code, 200)

    def test_xlsx_export_filtered_and_empty(self):
        """Проверяет обычный, отфильтрованный и пустой XLSX."""
        cases = [
            ("/admin/flowers/bouquet/export/", 12),
            ("/admin/flowers/bouquet/export/?occasion__id__exact=1", 5),
            ("/admin/flowers/bouquet/export/?occasion__id__exact=9999", 0),
        ]

        for url, expected_rows in cases:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertIn(
                    ".xlsx",
                    response.headers.get("Content-Disposition", ""),
                )
                workbook = load_workbook(
                    BytesIO(response.content),
                    read_only=True,
                )
                rows = list(workbook.active.iter_rows(values_only=True))
                self.assertEqual(rows[0], ("id", "occasion", "price"))
                self.assertEqual(len(rows) - 1, expected_rows)
                self.assertEqual(
                    [row[0] for row in rows[1:]],
                    sorted(row[0] for row in rows[1:]),
                )
                for row in rows[1:]:
                    self.assertTrue(row[1])
                    self.assertEqual(len(str(row[2]).rsplit(".", maxsplit=1)[-1]), 2)

    def test_xlsx_two_work_scenarios(self):
        """Проверяет состав и формат двух рабочих выгрузок."""
        cases = [
            (
                "active_prices",
                {"archived": False},
                "/admin/flowers/bouquet/export/?archived__exact=0",
            ),
            (
                "seasonal_prices",
                {"seasonal": True, "archived": False},
                (
                    "/admin/flowers/bouquet/export/"
                    "?seasonal__exact=1&archived__exact=0"
                ),
            ),
        ]

        for scenario_name, filters, url in cases:
            with self.subTest(scenario=scenario_name):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                workbook = load_workbook(
                    BytesIO(response.content), read_only=True
                )
                rows = list(workbook.active.iter_rows(values_only=True))
                expected_ids = list(
                    Bouquet.objects.filter(**filters)
                    .order_by("id")
                    .values_list("id", flat=True)
                )
                self.assertEqual(rows[0], ("id", "occasion", "price"))
                self.assertEqual(
                    [row[0] for row in rows[1:]], expected_ids
                )
                occasion_names = set(
                    Occasion.objects.values_list("name", flat=True)
                )
                for row in rows[1:]:
                    self.assertIn(row[1], occasion_names)
                    self.assertIsInstance(row[2], str)
                    self.assertEqual(len(row[2].split(".")[-1]), 2)


class QQueriesTests(APITestCase):
    """Проверяет два условия из варианта с операторами И, ИЛИ и НЕ."""

    fixtures = ["demo.json"]

    def test_seasonal_or_cheap_for_occasion_excludes_archived(self):
        """Сезонные или недорогие для повода 1, но не архивные."""
        occasion = Occasion.objects.get(pk=1)
        archived_cheap = Bouquet.objects.create(
            name="Архивный дешёвый букет",
            occasion=occasion,
            price="1000.00",
            stems=5,
            seasonal=False,
            archived=True,
        )

        result_ids = set(
            seasonal_or_cheap_for_occasion(occasion.pk).values_list(
                "id", flat=True
            )
        )

        self.assertEqual(result_ids, {1, 6, 9, 12})
        self.assertIn(1, result_ids)
        self.assertIn(9, result_ids)
        self.assertNotIn(5, result_ids)
        self.assertNotIn(archived_cheap.pk, result_ids)
        self.assertTrue(
            all(
                not item.archived and item.occasion_id == occasion.pk
                for item in Bouquet.objects.filter(pk__in=result_ids)
            )
        )

    def test_large_or_expensive_nonseasonal_for_occasion(self):
        """Большие или дорогие для повода 3, но не сезонные."""
        occasion = Occasion.objects.get(pk=3)
        large_cheap = Bouquet.objects.create(
            name="Большой недорогой",
            occasion=occasion,
            price="2000.00",
            stems=14,
            seasonal=False,
            archived=False,
        )
        expensive_small = Bouquet.objects.create(
            name="Маленький дорогой",
            occasion=occasion,
            price="5000.00",
            stems=4,
            seasonal=False,
            archived=False,
        )
        seasonal_large = Bouquet.objects.create(
            name="Сезонный большой дорогой",
            occasion=occasion,
            price="5000.00",
            stems=15,
            seasonal=True,
            archived=False,
        )

        result_ids = set(
            large_or_expensive_nonseasonal_for_occasion(
                occasion.pk
            ).values_list("id", flat=True)
        )

        self.assertEqual(result_ids, {10, large_cheap.pk, expensive_small.pk})
        self.assertIn(10, result_ids)
        self.assertNotIn(4, result_ids)
        self.assertNotIn(seasonal_large.pk, result_ids)


class ThreeBusinessRulesTests(APITestCase):
    """Проверяет три правила на валидной и ошибочной паре запросов."""

    @classmethod
    def setUpTestData(cls):
        """Проверяет сценарий теста."""
        cls.occasion = Occasion.objects.create(name="Проверка правил")
        cls.bouquet = Bouquet.objects.create(
            name="Обычный букет",
            occasion=cls.occasion,
            price="2500.00",
            stems=9,
            archived=False,
        )
        cls.owner = get_user_model().objects.create_user(
            username="buyer",
            password="password123",
        )

    def setUp(self):
        """Проверяет сценарий теста."""
        self.client = APIClient()
        self.client.force_authenticate(user=self.owner)
        self.baseline = Order.objects.create(
            bouquet=self.bouquet,
            owner=self.owner,
            delivery_date=date(2035, 5, 20),
        )

    def assert_rule_pair(self, valid_payload, invalid_payload, error_key):
        """Проверяет сценарий теста."""
        self.assertEqual(Order.objects.count(), 1)

        valid = self.client.post("/api/orders/", valid_payload, format="json")
        self.assertEqual(valid.status_code, 201)
        self.assertEqual(Order.objects.count(), 2)

        invalid = self.client.post(
            "/api/orders/", invalid_payload, format="json"
        )
        self.assertEqual(invalid.status_code, 400)
        self.assertIn(error_key, invalid.data)
        self.assertTrue(invalid.data[error_key])

        self.assertEqual(Order.objects.count(), 2)
        self.baseline.refresh_from_db()
        self.assertEqual(self.baseline.delivery_date, date(2035, 5, 20))
        created = Order.objects.get(pk=valid.data["id"])
        self.assertEqual(created.owner, self.owner)

    def test_rule_one_delivery_not_earlier_than_tomorrow(self):
        """Проверяет границу доставки завтра/сегодня."""
        tomorrow = timezone.localdate() + timedelta(days=1)
        today = timezone.localdate()

        self.assert_rule_pair(
            {
                "bouquet": self.bouquet.pk,
                "delivery_date": tomorrow.isoformat(),
            },
            {
                "bouquet": self.bouquet.pk,
                "delivery_date": today.isoformat(),
            },
            "delivery_date",
        )

    def test_rule_two_bouquet_price_is_positive(self):
        """Проверяет правило положительной цены букета."""
        tomorrow = timezone.localdate() + timedelta(days=1)
        zero_price_bouquet = Bouquet.objects.create(
            name="Букет с нулевой ценой",
            occasion=self.occasion,
            price="0.00",
            stems=7,
            archived=False,
        )

        self.assert_rule_pair(
            {
                "bouquet": self.bouquet.pk,
                "delivery_date": tomorrow.isoformat(),
            },
            {
                "bouquet": zero_price_bouquet.pk,
                "delivery_date": tomorrow.isoformat(),
            },
            "bouquet",
        )

    def test_rule_three_archived_bouquet_cannot_be_ordered(self):
        """Проверяет запрет заказа архивного букета."""
        tomorrow = timezone.localdate() + timedelta(days=1)
        archived_bouquet = Bouquet.objects.create(
            name="Архивный букет",
            occasion=self.occasion,
            price="2700.00",
            stems=7,
            archived=True,
        )

        self.assert_rule_pair(
            {
                "bouquet": self.bouquet.pk,
                "delivery_date": tomorrow.isoformat(),
            },
            {
                "bouquet": archived_bouquet.pk,
                "delivery_date": tomorrow.isoformat(),
            },
            "bouquet",
        )


class AdditionalActionsTests(APITestCase):
    """Проверяет два @action и общую валидацию двух способов заказа."""

    @classmethod
    def setUpTestData(cls):
        """Проверяет сценарий теста."""
        cls.occasion = Occasion.objects.create(name="Действия API")
        cls.bouquet = Bouquet.objects.create(
            name="Букет из URL",
            occasion=cls.occasion,
            price="2500.00",
            stems=9,
            seasonal=True,
            archived=False,
        )
        cls.other_bouquet = Bouquet.objects.create(
            name="Другой букет",
            occasion=cls.occasion,
            price="2700.00",
            stems=7,
            archived=False,
        )
        cls.user = get_user_model().objects.create_user(
            username="action_user",
            password="password123",
        )
        cls.other_user = get_user_model().objects.create_user(
            username="other_action_user",
            password="password123",
        )

    def routes(self):
        """Проверяет сценарий теста."""
        return [
            (
                "/api/orders/",
                {"bouquet": self.bouquet.pk},
            ),
            (
                f"/api/bouquets/{self.bouquet.pk}/create-orders/",
                {},
            ),
        ]

    def test_both_creation_routes_require_auth_and_share_date_rule(self):
        """Проверяет вход и общее правило даты на двух путях."""
        tomorrow = (timezone.localdate() + timedelta(days=1)).isoformat()
        today = timezone.localdate().isoformat()

        for url, base_payload in self.routes():
            with self.subTest(url=url):
                initial_count = Order.objects.count()
                anonymous = APIClient()
                rejected = anonymous.post(
                    url,
                    {**base_payload, "delivery_date": tomorrow},
                    format="json",
                )
                self.assertEqual(rejected.status_code, 403)
                anonymous_form = anonymous.get(url)
                self.assertEqual(anonymous_form.status_code, 403)
                self.assertEqual(Order.objects.count(), initial_count)

                self.client.force_authenticate(user=self.user)
                invalid = self.client.post(
                    url,
                    {**base_payload, "delivery_date": today},
                    format="json",
                )
                self.assertEqual(invalid.status_code, 400)
                self.assertIn("delivery_date", invalid.data)
                self.assertEqual(Order.objects.count(), initial_count)

                valid = self.client.post(
                    url,
                    {**base_payload, "delivery_date": tomorrow},
                    format="json",
                )
                self.assertEqual(valid.status_code, 201)
                self.assertEqual(Order.objects.count(), initial_count + 1)
                self.assertEqual(valid.data["owner"], self.user.pk)
                self.assertEqual(valid.data["bouquet"], self.bouquet.pk)

    def test_both_creation_routes_share_price_and_archive_rules(self):
        """Проверяет общие правила цены и архива на двух путях."""
        tomorrow = (timezone.localdate() + timedelta(days=1)).isoformat()
        zero_price = Bouquet.objects.create(
            name="Нулевая цена в действии",
            occasion=self.occasion,
            price="0.00",
            stems=5,
            archived=False,
        )
        archived = Bouquet.objects.create(
            name="Архив в действии",
            occasion=self.occasion,
            price="2500.00",
            stems=5,
            archived=True,
        )
        self.client.force_authenticate(user=self.user)

        for invalid_bouquet in (zero_price, archived):
            cases = [
                (
                    "/api/orders/",
                    {"bouquet": invalid_bouquet.pk},
                ),
                (
                    f"/api/bouquets/{invalid_bouquet.pk}/create-orders/",
                    {},
                ),
            ]
            for url, payload in cases:
                with self.subTest(
                    url=url, invalid_bouquet=invalid_bouquet.pk
                ):
                    response = self.client.post(
                        url,
                        {**payload, "delivery_date": tomorrow},
                        format="json",
                    )
                    self.assertEqual(response.status_code, 400)
                    self.assertIn("bouquet", response.data)
                    self.assertEqual(Order.objects.count(), 0)

    def test_create_orders_uses_bouquet_from_url_and_ignores_owner(self):
        """Проверяет букет из URL и игнор чужого owner."""
        self.client.force_authenticate(user=self.user)
        tomorrow = (timezone.localdate() + timedelta(days=1)).isoformat()
        url = f"/api/bouquets/{self.bouquet.pk}/create-orders/"

        response = self.client.post(
            url,
            {
                "bouquet": self.other_bouquet.pk,
                "owner": self.other_user.pk,
                "delivery_date": tomorrow,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["bouquet"], self.bouquet.pk)
        self.assertEqual(response.data["owner"], self.user.pk)
        order = Order.objects.get()
        self.assertEqual(order.bouquet, self.bouquet)
        self.assertEqual(order.owner, self.user)

    def test_create_orders_html_form_requires_only_delivery_date(self):
        """HTML-форма действия не требует полей букета."""
        self.client.force_authenticate(user=self.user)

        response = self.client.get(
            f"/api/bouquets/{self.bouquet.pk}/create-orders/",
            HTTP_ACCEPT="text/html",
        )
        content = response.content.decode()

        self.assertEqual(response.status_code, 200)
        self.assertIn("create-orders", content)
        self.assertIn('name="delivery_date"', content)
        self.assertNotIn('name="name"', content)
        self.assertNotIn('name="occasion"', content)
        self.assertNotIn('name="price"', content)
        self.assertNotIn('name="stems"', content)


class FilteringMethodsTests(APITestCase):
    """Проверяет четыре способа фильтрации из пункта 17."""

    fixtures = ["demo.json"]

    def test_named_path_argument_filters_bouquets(self):
        """Именованный аргумент пути occasion_id отбирает букеты повода."""
        response = self.client.get("/api/bouquets/occasion/3/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 4)
        self.assertEqual(
            {item["id"] for item in response.data["results"]},
            {2, 4, 8, 10},
        )
        self.assertTrue(
            all(item["occasion"] == 3 for item in response.data["results"])
        )

    def test_django_filter_backend_filterset(self):
        """DjangoFilterBackend применяет параметр occasion FilterSet."""
        response = self.client.get("/api/bouquets/?occasion=1")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 5)
        self.assertTrue(
            all(item["occasion"] == 1 for item in response.data["results"])
        )

    def test_request_query_params_filters_prices(self):
        """Действие читает price_max через request.query_params."""
        response = self.client.get(
            "/api/bouquets/price-lte/?price_max=3000"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 7)
        self.assertTrue(
            all(
                Decimal(item["price"]) <= Decimal("3000")
                for item in response.data["results"]
            )
        )
        self.assertEqual(
            self.client.get("/api/bouquets/price-lte/").status_code, 400
        )
        self.assertEqual(
            self.client.get(
                "/api/bouquets/price-lte/?price_max=wrong"
            ).status_code,
            400,
        )

    def test_request_user_filters_orders(self):
        """QuerySet заказов фильтруется по текущему request.user."""
        users = get_user_model()
        anna = users.objects.get(username="anna")
        boris = users.objects.get(username="boris")
        own = Order.objects.create(
            bouquet_id=1,
            owner=anna,
            delivery_date=date(2031, 1, 1),
        )
        Order.objects.create(
            bouquet_id=2,
            owner=boris,
            delivery_date=date(2031, 1, 1),
        )
        self.client.force_authenticate(user=anna)

        response = self.client.get("/api/orders/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["id"], own.pk)
        self.assertEqual(Order.objects.count(), 2)
