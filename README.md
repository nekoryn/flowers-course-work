# Интернет-магазин цветов

Серверная часть REST API на Django и Django REST Framework с админкой, историей изменений и XLSX-выгрузками.

- **Вариант:** 05 — «Интернет-магазин цветов»
- **Реализованный объём:** пункты 1–17, заявляемая оценка **5**
- **База данных:** PostgreSQL
- **Пользовательский интерфейс:** API DRF (включая HTML-интерфейс DRF), форма входа DRF и Django Admin

## 1. Технологии

- Python 3.13.9;
- Django 5.2.20;
- Django REST Framework 3.16.1;
- django-filter 25.2;
- django-simple-history 3.13.0;
- django-import-export 4.4.8;
- openpyxl 3.1.5;
- psycopg 3.3.10;
- pylint 3.3.9 и pylint-django 2.8.0;
- PostgreSQL 17 в Docker (в Docker-сценариях).

Все основные зависимости и диапазоны их версий указаны в `requirements.txt`.

## 2. Устройство проекта

В дереве приведены все файлы, которые отслеживаются Git:

```text
.
├── .dockerignore                  # Исключения из контекста Docker-сборки
├── .env.example                   # Пример переменных окружения без секретов
├── .gitignore                     # Файлы, которые Git не отслеживает
├── .pylintrc                      # Настройки Pylint и pylint-django
├── Dockerfile                     # Сборка Python-образа веб-приложения
├── docker-compose.yml             # Сервисы web и PostgreSQL, порты и volume
├── manage.py                      # Запуск команд Django
├── README.md                      # Установка, запуск и повторение проверок
├── REPORT.md                      # Отчёт по пунктам 1–17
├── requirements.txt               # Python-зависимости проекта
├── config/                        # Проект Django
│   ├── __init__.py                # Пакет Python
│   ├── asgi.py                    # ASGI-точка входа
│   ├── settings.py                # Настройки Django, DRF и БД
│   ├── urls.py                    # /admin/, /api-auth/ и /api/
│   └── wsgi.py                    # WSGI-точка входа
├── exports/                       # Готовые файлы для двух сценариев выгрузки
│   ├── active_prices.xlsx         # Прайс неархивных букетов
│   └── seasonal_prices.xlsx       # Прайс сезонных неархивных букетов
└── flowers/                       # Приложение магазина цветов
    ├── __init__.py                # Пакет Python
    ├── admin.py                   # Админка, inline, история и XLSX
    ├── apps.py                    # FlowersConfig
    ├── filters.py                 # BouquetFilter — пять фильтров каталога
    ├── models.py                  # Occasion, Bouquet и Order
    ├── queries.py                 # Два сложных Q-запроса для пункта 11
    ├── serializers.py             # JSON и три бизнес-правила заказа
    ├── tests.py                   # 25 теста API, админки, экспорта и правил
    ├── urls.py                    # DefaultRouter для API
    ├── views.py                   # ViewSet и дополнительные @action
    ├── fixtures/
    │   └── demo.json              # 2 пользователя, 3 повода и 12 букетов
    └── migrations/
        ├── __init__.py            # Пакет миграций
        ├── 0001_initial.py        # Создание Occasion, Bouquet и Order
        ├── 0002_alter_bouquet_options_alter_order_options.py # Сортировка
        └── 0003_historicalbouquet.py # Таблица истории букетов
```

Локальные `.env`, `.venv/`, `.git/`, `__pycache__/` и `.DS_Store` в Git не входят. Все основные маршруты строятся по схеме:

```text
URL → DefaultRouter → ViewSet → permissions/фильтры → Serializer → ORM → PostgreSQL
```

Роли:

- **Гость** читает и фильтрует каталог букетов, личные заказы и админка ему закрыты.
- **Покупатель** после входа создаёт заказы и видит/удаляет только свои записи.
- **Администратор/сотрудник со staff-правами** работает в `/admin/`.

## 3. Локальный запуск Python с PostgreSQL в Docker

Нужны Python 3.13, виртуальное окружение и запущенный Docker. Ниже используется чистая база, если контейнер запускается впервые.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

test -f .env || cp .env.example .env
docker compose up -d --wait db

python manage.py migrate
python manage.py loaddata demo
python manage.py createsuperuser
python manage.py runserver
```

По умолчанию локальный Python подключается к базе по `localhost:5432`, поэтому в `.env` для этого сценария должны быть значения:

```text
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_PUBLISH_PORT=5432
```

Если порт `5432` на компьютере занят, поменяйте **обе** переменные `POSTGRES_PORT` и `POSTGRES_PUBLISH_PORT` на другой порт, например `55432`. Внутри Docker-сети `web` всегда обращается к `db` по порту `5432`, поэтому смена внешнего порта не ломает полный Docker-запуск.

Адреса после запуска:

- каталог API: <http://127.0.0.1:8000/api/bouquets/>;
- вход в сессию DRF: <http://127.0.0.1:8000/api-auth/login/>;
- админка: <http://127.0.0.1:8000/admin/>.

Пользователи из фикстуры:

| Пользователь | Пароль | Роль |
|---|---|---|
| `anna` | `password123` | Обычный покупатель, без доступа в админку |
| `boris` | `password123` | Обычный покупатель, без доступа в админку |

Суперпользователь создаётся отдельной командой `createsuperuser`. Поскольку сессия одна на домен, для одновременного показа админки и гостя удобно использовать отдельное окно в режиме инкогнито.

## 4. Полный запуск в Docker

```bash
test -f .env || cp .env.example .env
docker compose up --build -d

docker compose exec web python manage.py migrate
docker compose exec web python manage.py loaddata demo
docker compose exec web python manage.py createsuperuser
```

По умолчанию приложение будет на <http://127.0.0.1:8000/api/bouquets/>.

Проверки внутри контейнера:

```bash
docker compose exec web python manage.py test
docker compose exec web python -m pylint config flowers --rcfile=.pylintrc
```

Остановка контейнеров и удаление временной базы Docker-volume:

```bash
docker compose down
docker compose down -v
```

Если внешний порт `8000` занят, задайте в `.env` только `APP_PUBLISH_PORT=18000` и открывайте приложение на соответствующем порту. Внутри сети контейнер по-прежнему слушает `8000`.

## 5. Основные адреса и сценарии API

### 5.1. Публичный каталог

```http
GET /api/bouquets/ HTTP/1.1
```

```http
GET /api/bouquets/1/ HTTP/1.1
```

```http
GET /api/bouquets/999/ HTTP/1.1
```

```http
GET /api/bouquets/?page=2 HTTP/1.1
```

```http
GET /api/bouquets/seasonal/ HTTP/1.1
```

- список и существующая карточка без входа возвращают `200`;
- неизвестный `id` возвращает `404`;
- гостю доступен только `GET` (изменяющие методы каталога возвращают `405`);
- используется `PageNumberPagination` с размером страницы 10; `count` показывает общее число найденных записей, а `results` — текущую страницу. В `Meta.ordering` моделей задан стабильный порядок: у `Bouquet` — `["name", "id"]`, у `Order` — `["delivery_date", "id"]`, поэтому одинаковые названия не ломают страницы, а у каждого объекта свой `id`.

### 5.2. Пять фильтров FilterSet

Параметры обрабатываются `DjangoFilterBackend` через класс `BouquetFilter` (`django_filters.FilterSet`) в `flowers/filters.py`.

```http
GET /api/bouquets/?occasion=1 HTTP/1.1
```

```http
GET /api/bouquets/?price_max=3000 HTTP/1.1
```

```http
GET /api/bouquets/?min_stems=7 HTTP/1.1
```

```http
GET /api/bouquets/?seasonal=true HTTP/1.1
```

```http
GET /api/bouquets/?archived=false HTTP/1.1
```

```http
GET /api/bouquets/?seasonal=true&archived=false HTTP/1.1
```

```http
GET /api/bouquets/?price_max=100 HTTP/1.1
```

> **О каких данных речь:** все точные числа ниже и в отчёте — для **чистой фикстуры `demo.json`** в пустой базе. Если вы вручную добавили букеты в постоянную Docker-базу, живой `count` может быть больше — это ожидаемо. Изолированные автотесты используют `demo.json` в отдельной `test_flowers` и поэтому дают одинаковые числа независимо от вашей базы.

На чистой фикстуре ожидаются значения `count`: **5, 7, 10, 6, 11, 6, 0** соответственно. При `archived=false` на первой странице 10 объектов, а одиннадцатый находится на `?archived=false&page=2`. При отсутствии совпадений возвращаются `200`, `count=0` и `results=[]`.

Поиск:

```http
GET /api/bouquets/?search=роз HTTP/1.1
```

Поиск работает через DRF `SearchFilter` с `search_fields = ["name"]`. На демоданных находится 5 букетов, в названиях которых есть фрагмент «роз».

### 5.3. Дополнительные GET-фильтры пункта 17

```http
GET /api/bouquets/occasion/3/ HTTP/1.1
```

```http
GET /api/bouquets/price-lte/?price_max=3000 HTTP/1.1
```

- `/occasion/3/` фильтрует по именованному параметру пути `occasion_id`: на фикстуре 4 букета;
- `/price-lte/?price_max=3000` явно читает `request.query_params["price_max"]`: на фикстуре 7 букетов. Без параметра или при нечисловом значении возвращает `400` с ошибкой `price_max`.

### 5.4. Вход, личные заказы и удаление

1. Откройте `http://127.0.0.1:8000/api-auth/login/` и войдите как `anna`.
2. Отправьте запрос через HTML-форму DRF или API-клиент:

```http
POST /api/orders/ HTTP/1.1
Content-Type: application/json

{
  "bouquet": 1,
  "delivery_date": "ДАТА_ЗАВТРА_ГГГГ-ММ-ДД"
}
```

Ответ: `201 Created`, поле `owner` равно id Анны. Заказ на сегодня возвращает `400` с ошибкой `delivery_date`. `GET /api/orders/` возвращает только свои записи.

Чтобы проверить `DELETE`, нужен HTTP-клиент, поддерживающий метод DELETE (или `fetch` в консоли браузера с `X-CSRFToken`):

```http
DELETE /api/orders/{id_своего_заказа}/ HTTP/1.1
```

Удаление своего заказа возвращает `204`, повторное удаление или чужой заказ — `404`. Вставка этого адреса просто в адресную строку браузера отправляет `GET`, а не `DELETE`.

Без входа `GET` и `POST` на `/api/orders/` возвращают `403`.

### 5.5. Два дополнительных `@action` на заказы и каталог

Коллекционное действие без входа (`@action(methods=["get"], detail=False)`):

```http
GET /api/bouquets/seasonal/ HTTP/1.1
```

Возвращает 6 сезонных букетов вне архива.

Действие создания заказа над конкретным букетом (`@action(methods=["get", "post"], detail=True, url_path="create-orders", permission_classes=[IsAuthenticated])`):

```http
POST /api/bouquets/1/create-orders/ HTTP/1.1
Content-Type: application/json

{
  "delivery_date": "ДАТА_ЗАВТРА_ГГГГ-ММ-ДД"
}
```

Букет берётся из адреса, владелец — из `request.user`. В браузере под вошедшим пользователем адрес `http://127.0.0.1:8000/api/bouquets/1/create-orders/` можно открыть напрямую: GET показывает HTML-форму только с полем `delivery_date` (уже заполнена завтрашней датой), а отправка формы выполняет POST. Поля названия букета, цены и стеблей в этой форме не требуются. `ReadOnlyModelViewSet` ограничивает только стандартный CRUD каталога, поэтому явно добавленный `@action` POST на дополнительном адресе не конфликтует с публичным только-чтением `GET /api/bouquets/`. Валидация через `OrderSerializer` общая с `POST /api/orders/`: без входа `403`, при нарушении любого правила — `400` без записи в БД.


### 5.6. Четыре способа фильтрации записей (пункт 17)

Все четыре требуемых способа реализованы и проверены тестами `FilteringMethodsTests`:

| Способ | Механизм в коде | Адрес для проверки | Результат на фикстуре |
|---|---|---|---|
| Именованный аргумент пути | `occasion_id` в regex `url_path` метода `by_occasion()` | `GET /api/bouquets/occasion/3/` | 4 букета повода 3 |
| `DjangoFilterBackend` + `FilterSet` | `BouquetFilter` и `filterset_class` | `GET /api/bouquets/?occasion=1` | 5 букетов повода 1 |
| Параметр `request.query_params` | `price_lte()` читает `request.query_params.get("price_max")` | `GET /api/bouquets/price-lte/?price_max=3000` | 7 букетов не дороже 3000 |
| Отбор по `request.user` | `OrderViewSet.get_queryset()` с `owner=self.request.user` | `GET /api/orders/` под вошедшим пользователем | Только заказы этого пользователя |

## 6. Три бизнес-правила заказа

Правила находятся в `OrderSerializer` (`validate_delivery_date()` и `validate_bouquet()`) и действуют на оба способа создания заказа (`POST /api/orders/` и POST-действие):

| № | Правило | Допустимый пример | Запрещённый пример и ответ |
|---|---|---|---|
| 1 | Доставка не раньше завтра по часовому поясу `TIME_ZONE` | Завтра или позже — `201` | Сегодня или раньше — `400`, ошибка `delivery_date` |
| 2 | Цена выбранного букета положительна | Букет с ценой больше `0` — `201` | Цена `0` или отрицательная — `400`, ошибка `bouquet` |
| 3 | Архивный букет нельзя заказать | Букет с `archived=false` — `201` | Букет с `archived=true` — `400`, ошибка `bouquet` |

При ошибках число заказов и ранее сохранённые записи не меняются.

## 7. Два сложных Q-запроса

Функции в `flowers/queries.py` строят условия объектами `django.db.models.Q`: `Q(...)` комбинируются операторами `&` (И), `|` (ИЛИ) и `~` (НЕ):

- `seasonal_or_cheap_for_occasion(occasion_id)` — **(сезонные ИЛИ недорогие до 2000) И выбранный повод И НЕ архивные**;
- `large_or_expensive_nonseasonal_for_occasion(occasion_id)` — **(большие от 11 стеблей ИЛИ дорогие от 4000) И выбранный повод И НЕ сезонные**.

Проверить на базе можно в `python manage.py shell`:

```python
from flowers.queries import (
    seasonal_or_cheap_for_occasion,
    large_or_expensive_nonseasonal_for_occasion,
)
list(seasonal_or_cheap_for_occasion(1).values_list("id", "name", "price"))
list(large_or_expensive_nonseasonal_for_occasion(3).values_list("id", "name", "stems", "price"))
```

На чистой фикстуре первый запрос включает id `{1, 6, 9, 12}` и исключает букет `id=5`. Тесты `QQueriesTests` дополнительно создают архивный дешёвый букет и отдельные «большой недорогой» / «маленький дорогой» / «сезонный большой» объекты, поэтому проверяют попадание в каждую ветку `|`, исключение по `~` и невыполнение условий.

## 8. Автоматические тесты

Локально:

```bash
python manage.py test
```

В Docker:

```bash
docker compose exec web python manage.py test
```

Ожидаемый результат на текущем наборе:

```text
Ran 25 tests
OK
```

Проверить отдельные группы новых пунктов можно точечно (локально — как показано, в Docker добавить префикс `docker compose exec -T` перед `web` и команду):

```bash
python manage.py test flowers.tests.QQueriesTests
python manage.py test flowers.tests.ThreeBusinessRulesTests
python manage.py test flowers.tests.AdditionalActionsTests
python manage.py test flowers.tests.FilteringMethodsTests
python manage.py test flowers.tests.AdminConfigurationTests.test_xlsx_two_work_scenarios
```

Для проверки работающего в Docker сервера форма команды такая:

```bash
docker compose exec -T web python manage.py test flowers.tests.AdditionalActionsTests
```

Тесты используют отдельную тестовую БД и проверяют:

- четыре обязательных сценария пунктов 1–2 и пагинацию;
- фильтры, поиск, оба `@action` и права;
- три бизнес-правила на парах «валидный — ошибочный» запросов;
- оба `Q`-запроса на подходящих и неподходящих данных;
- обычный, отфильтрованный, пустой и два рабочих XLSX-экспорта;
- четыре способа фильтрации из пункта 17;
- пять настроек админки и историю.

## 9. Линтер

Установка зависимостей выполняется из `requirements.txt`. Точная команда проверки собственного кода:

```bash
python -m pylint config flowers --rcfile=.pylintrc
```

Или в контейнере:

```bash
docker compose exec web python -m pylint config flowers --rcfile=.pylintrc
```

Проверяются Python-файлы в `config` и `flowers`, включая `tests.py`, `queries.py`, модели, сериализаторы, ViewSet и админку. Исключается только автогенерированная папка `migrations` (настройка `ignore` в `.pylintrc`).

Ожидаемая оценка: **10.00/10** (требуется не меньше 9/10).

В `.pylintrc` подключены `pylint_django` и `config.settings`, установлен `max-line-length=100`. Не отключены категории `warning`, `convention` или `refactor`. Отключены только два точечных архитектурных правила: `too-many-ancestors` (ViewSet и Admin по своей природе наследуют классы DRF, import-export и simple-history) и `too-few-public-methods` (внутренние `Meta` являются декларативными настройками). В коде нет `# pylint: disable=...`.

## 10. Админка, история и XLSX

Все действия в `/admin/` выполняются под суперпользователем, а не под `anna`.

### 10.1. Пять сценариев админки

Главная админки:

```text
http://127.0.0.1:8000/admin/
```

Таблица букетов:

```text
http://127.0.0.1:8000/admin/flowers/bouquet/
```

Карточка букета `id=1`:

```text
http://127.0.0.1:8000/admin/flowers/bouquet/1/change/
```

1. **Главные поля и число заказов:** `list_display` и `order_count()` с `@admin.display` на странице таблицы.
2. **Поиск по букету или поводу:** `search_fields = ["name", "occasion__name"]` — запрос «роз» или «свадьба» в поиске админки.
3. **Фильтры справа:** `list_filter = ["occasion", "seasonal", "archived"]`.
4. **Группы полей карточки:** `fieldsets` с группами «Основные сведения» и «Характеристики».
5. **Заказы внутри букета:** `OrderInline` (`TabularInline`) на странице карточки. Если заказов пока нет, таблица пуста — можно добавить запись кнопкой в inline.

### 10.2. История цены

1. Откройте <http://127.0.0.1:8000/admin/flowers/bouquet/add/> и создайте букет с ценой `2500`.
2. В карточке измените цену на `2700` и сохраните.
3. Нажмите «История» справа вверху.

История подключена через `HistoricalRecords()` в `models.py` и `SimpleHistoryAdmin` в наследовании `BouquetAdmin`; версии хранятся в `HistoricalBouquet`. Прямой шаблон адреса истории: `http://127.0.0.1:8000/admin/flowers/bouquet/{id}/history/`. Будут две версии с ценами `2700` и `2500`.

`loaddata` сохраняет записи в режиме `raw` и не создаёт начальный исторический снимок. Если проверяете уже загруженный фикстурный букет, измените его цену два раза — тогда будут сравниваемые записи истории. На объекте, созданном через админку, одной дополнительной смены цены достаточно.

### 10.3. XLSX и два рабочих сценария

Полная выгрузка пункта 8 (все 12 букетов фикстуры):

```text
http://127.0.0.1:8000/admin/flowers/bouquet/export/
```

В файле колонки `id`, `occasion`, `price`, повод выводится названием, цена — с двумя знаками. За это отвечают три метода:

- `BouquetAdmin.get_export_queryset()` — получает выборку с поиском и фильтрами админки, добавляет `select_related("occasion")` и сортирует по `id`;
- `BouquetResource.dehydrate_occasion()` — записывает название повода вместо числового внешнего ключа;
- `BouquetResource.dehydrate_price()` — форматирует цену с двумя знаками после точки.

Два рабочих сценария пункта 14 используют обычные фильтры админки:

1. **Актуальный прайс неархивных букетов** — только `archived=false` (11 строк на фикстуре):

   ```text
   http://127.0.0.1:8000/admin/flowers/bouquet/export/?archived__exact=0
   ```

2. **Прайс сезонной неархивной коллекции** — `seasonal=true` и `archived=false` (6 строк):

   ```text
   http://127.0.0.1:8000/admin/flowers/bouquet/export/?seasonal__exact=1&archived__exact=0
   ```

Готовые файлы, сформированные этими адресами на чистой фикстуре, приложены в репозитории:

- `exports/active_prices.xlsx` — 11 строк данных;
- `exports/seasonal_prices.xlsx` — 6 строк данных.


Четыре элемента каждого сценария (полные таблицы и примеры строк — в пункте 14 `REPORT.md`):

| Сценарий | Зачем нужна выгрузка и состав строк | Какие поля нужны | Кастомизация данных |
|---|---|---|---|
| Актуальный прайс (`active_prices.xlsx`) | Покупателю/продавцу для выбора доступных позиций; только неархивные | `id`, название `occasion`, `price` | Фильтр `archived=false`, повод текстом вместо FK, цена с двумя знаками, порядок по `id` |
| Сезонный прайс (`seasonal_prices.xlsx`) | Выбор сезонных композиций; только `seasonal=true` и неархивные | Те же три понятные колонки без технических полей | Одновременный фильтр двух признаков, повод названием и цена с двумя знаками |


Для пустой выборки, например фильтра «Сезонный = Да» + «В архиве = Да» в списке админки, скачивается XLSX с заголовками и без строк данных.


## 11. Карта выполнения пунктов 1–17

Эта таблица связывает каждый пункт PDF с местом в README, где его можно повторить, и разделом `REPORT.md` с полным описанием и результатами.

| Пункт | Содержание | Где проверить в README | Описание и результаты |
|---:|---|---|---|
| 1 | Модели, сериализаторы, публичный каталог, личные заказы | Разделы 2–5: миграции, модели, `/api/bouquets/` и `/api/orders/` | `REPORT.md` — Пункт 1 |
| 2 | Базовое правило и API-тесты | Разделы 6, 8: дата и `python manage.py test` | Пункт 2 |
| 3 | Пагинация и стабильная сортировка | Раздел 5.1: `PageNumberPagination`, `Meta.ordering` | Пункт 3 |
| 4 | Пять фильтров каталога | Раздел 5.2: пять адресов, комбинация, пустой ответ | Пункт 4 |
| 5 | Поиск по части названия | Раздел 5.2: `search=роз`, `SearchFilter` | Пункт 5 |
| 6 | Действие `@action` | Раздел 5.5: `GET /api/bouquets/seasonal/` | Пункт 6 |
| 7 | История изменений | Раздел 10.2: `HistoricalRecords`, `SimpleHistoryAdmin` | Пункт 7 |
| 8 | XLSX и три метода | Раздел 10.3: URL и три метода настройки | Пункт 8 |
| 9 | Пять настроек админки | Раздел 10.1: адреса и пять сценариев | Пункт 9 |
| 10 | Подготовка к вопросам защиты | Механизмы, описанные в разделах 5–11 | Пункт 10 и вопросы защиты PDF |
| 11 | Два запроса с `Q` | Раздел 7: `&`, оператор ИЛИ, `~`, файлы `queries.py` | Пункт 11 |
| 12 | Три бизнес-правила | Раздел 6: таблица правил и пар ответов | Пункт 12 |
| 13 | Два `@action` | Раздел 5.5: `detail=False` и `detail=True` с `permission_classes` | Пункт 13 |
| 14 | Два сценария XLSX | Раздел 10.3: URL, цели/строки/поля/кастомизация, `exports/` | Пункт 14 |
| 15 | Линтер | Раздел 9: команда `pylint`, `pylint-django`, `10.00/10` | Пункт 15 |
| 16 | Запуск локально и в Docker | Разделы 3–4: команды на чистой БД | Пункт 16 |
| 17 | Четыре способа фильтрации | Раздел 5.6: путь, `DjangoFilterBackend`, `request.query_params`, `request.user` | Пункт 17 |
