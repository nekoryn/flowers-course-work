# Интернет-магазин цветов

Серверная часть REST API на Django и Django REST Framework.

- **Вариант:** 05 — «Интернет-магазин цветов»
- **Подготовленная оценка:** 3
- **База данных:** PostgreSQL
- **Фронтенд:** не требуется; для работы используются API DRF, форма входа DRF и Django Admin

## 1. Технологии

На момент подготовки проекта использовались:

- Python 3.13.9;
- Django 5.2.20;
- Django REST Framework 3.16.1;
- django-filter 25.2;
- django-simple-history 3.13.0;
- django-import-export 4.4.8;
- openpyxl 3.1.5;
- psycopg 3.3.10;
- PostgreSQL 17 в Docker.

Основные зависимости перечислены в `requirements.txt`.

## 2. Устройство проекта

```text
config/
├── settings.py       # Настройки Django, DRF и PostgreSQL
└── urls.py           # Адреса /admin/, /api/ и формы входа DRF

flowers/
├── models.py         # Occasion, Bouquet, Order и история букетов
├── serializers.py    # JSON-представления и проверка даты доставки
├── views.py          # ViewSet каталога, заказов и действие seasonal
├── filters.py        # Пять фильтров букетов
├── admin.py          # Админка, история и XLSX-экспорт
├── tests.py          # Четыре обязательных API-теста
└── fixtures/
    └── demo.json     # Пользователи, поводы и 12 букетов
```

Путь обработки API-запроса:

```text
URL → DefaultRouter → ViewSet → Serializer → Model → PostgreSQL
```

Роли:

- **Гость** читает каталог букетов.
- **Покупатель** после входа создаёт заказы и работает только со своими записями.
- **Администратор** управляет данными через `/admin/`.

## 3. Локальный запуск с PostgreSQL в Docker

Требуется запущенный Docker.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
docker compose up -d db

python manage.py migrate
python manage.py loaddata demo
python manage.py createsuperuser
python manage.py runserver
```

В файле `.env` для локального запуска остаётся:

```text
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
```

Демонстрационные пользователи из фикстуры:

| Пользователь | Пароль | Роль |
|---|---|---|
| `anna` | `password123` | Обычный покупатель |
| `boris` | `password123` | Обычный покупатель |

Администратора создаёт отдельная команда `createsuperuser`.

Адреса после запуска:

- каталог: <http://127.0.0.1:8000/api/bouquets/>
- форма входа DRF: <http://127.0.0.1:8000/api-auth/login/>
- админка: <http://127.0.0.1:8000/admin/>

## 4. Полный запуск в Docker

```bash
docker compose up --build -d

docker compose exec web python manage.py migrate
docker compose exec web python manage.py loaddata demo
docker compose exec web python manage.py createsuperuser
```

Открыть: <http://127.0.0.1:8000/api/bouquets/>

Запустить тесты:

```bash
docker compose exec web python manage.py test
```

Остановить окружение:

```bash
docker compose down
```

Если нужно удалить и данные PostgreSQL:

```bash
docker compose down -v
```

Внутри Docker-сети веб-приложение подключается к базе по адресу `db` — это значение переопределяется в `docker-compose.yml`.

## 5. Основные запросы

### 5.1. Гость читает каталог

```http
GET /api/bouquets/
GET /api/bouquets/1/
GET /api/bouquets/999/
```

Ожидаемый результат:

- первые два адреса возвращают `200`;
- неизвестный id возвращает `404`;
- изменяющие HTTP-методы недоступны для гостя.

Каталог разбивается по 10 объектов. В демонстрационной базе 12 букетов, поэтому на первой странице 10 объектов, на второй — 2.

### 5.2. Пять фильтров

```http
GET /api/bouquets/?occasion=1
GET /api/bouquets/?price_max=3000
GET /api/bouquets/?min_stems=7
GET /api/bouquets/?seasonal=true
GET /api/bouquets/?archived=false
```

На демонстрационных данных ожидаются следующие размеры `results`:

| Запрос | Подходящих букетов |
|---|---:|
| `occasion=1` | 5 |
| `price_max=3000` | 7 |
| `min_stems=7` | 10 |
| `seasonal=true` | 6 |
| `archived=false` | 11 |

Комбинация:

```http
GET /api/bouquets/?seasonal=true&archived=false
```

Ожидается 6 сезонных букетов вне архива.

Запрос без совпадений:

```http
GET /api/bouquets/?price_max=100
```

Ожидается `200`, пустой `results`, количество записей в базе не меняется.

### 5.3. Поиск по части названия

```http
GET /api/bouquets/?search=роз
```

Ожидается 5 букетов с фрагментом «роз» в названии.

### 5.4. Действие `@action`

```http
GET /api/bouquets/seasonal/
```

Возвращает сезонные букеты, у которых `archived=false`. На демонстрационных данных их 6.

### 5.5. Успешное создание заказа

Войдите как `anna` или `boris` через `/api-auth/login/`, затем отправьте:

```http
POST /api/orders/
Content-Type: application/json

{
  "bouquet": 1,
  "delivery_date": "ЗАВТРАШНЯЯ_ДАТА_В_ФОРМАТЕ_ГГГГ-ММ-ДД"
}
```

Например, если сегодня `2026-12-21`, используйте `2026-12-22`.

Ожидается `201 Created`. Пример ответа:

```json
{
  "id": 1,
  "bouquet": 1,
  "owner": 1,
  "delivery_date": "2026-12-22"
}
```

Владелец берётся из `request.user`, а не из тела запроса.

### 5.6. Ошибка бизнес-правила

```http
POST /api/orders/
Content-Type: application/json

{
  "bouquet": 1,
  "delivery_date": "СЕГОДНЯШНЯЯ_ДАТА_В_ФОРМАТЕ_ГГГГ-ММ-ДД"
}
```

Ожидается `400 Bad Request`:

```json
{
  "delivery_date": [
    "Доставка возможна начиная с завтрашнего дня."
  ]
}
```

Лишний заказ в базе не появляется.

### 5.7. Личные записи

```http
GET /api/orders/
```

После входа возвращаются только заказы текущего пользователя.

Если после создания заказа сервер вернул `"id": 1`, его можно удалить:

```http
DELETE /api/orders/1/
```

Ожидается `204 No Content`. Повторное удаление вернёт `404`. Другой пользователь не увидит и не сможет удалить чужой заказ, потому что `OrderViewSet.get_queryset()` заранее оставляет только `owner=request.user`.

Гость получает `403` для списка и создания заказов.

## 6. Проверка автоматических тестов

Локально:

```bash
python manage.py test
```

В Docker:

```bash
docker compose exec web python manage.py test
```

Ожидается:

```text
Ran 4 tests
OK
```

Тесты проверяют:

1. Допустимую дату доставки после смены года — `201`, правильный владелец.
2. Доставку на сегодня — `400`, база не меняется.
3. Создание заказа без входа — `403`, база не меняется.
4. Личный список — только свои записи, чужие при этом остаются в базе.

## 7. Админка и демонстрационные сценарии

Войдите в `/admin/` под суперпользователем.

### Сценарий 1: видеть главные поля в списке

Откройте «Букеты». В таблице уже видны название, повод, цена, количество стеблей, сезонность, архив и вычисляемая колонка «Количество заказов».

Настройка: `BouquetAdmin.list_display` в `flowers/admin.py`.

### Сценарий 2: быстро найти объект

В поиске введите «роз» или «свадьба». Поиск настроен по названию букета и названию повода.

Настройка: `BouquetAdmin.search_fields`.

### Сценарий 3: отфильтровать записи

Справа используйте фильтры по поводу, сезонности и архивности.

Настройка: `BouquetAdmin.list_filter`.

### Сценарий 4: удобно заполнять карточку

Откройте любой букет. Поля сгруппированы на «Основные сведения» и «Характеристики».

Настройка: `BouquetAdmin.fieldsets`.

### Сценарий 5: видеть связанные заказы

На странице букета внизу показываются его заказы без перехода на отдельную страницу.

Настройка: `OrderInline` в `flowers/admin.py`.

## 8. История изменений

1. В админке откройте любой букет.
2. Запомните текущую цену.
3. Измените цену и сохраните объект.
4. Нажмите кнопку истории в правом верхнем углу карточки.

В истории будут старая и новая версии цены. История хранится в `HistoricalBouquet`, а поле `history = HistoricalRecords()` находится в модели `Bouquet`.

## 9. Выгрузка XLSX

После входа в админку откройте:

```text
/admin/flowers/bouquet/export/
```

Браузер скачает XLSX-файл. В выгрузке есть:

- `id` букета;
- название повода;
- цена в формате с двумя знаками после запятой.

Работают три метода настройки:

- `BouquetResource.get_export_queryset()` — выбирает записи и порядок;
- `BouquetResource.dehydrate_occasion()` — выводит название повода;
- `BouquetResource.dehydrate_price()` — задаёт формат цены.

Если предварительно применить в админке фильтр, в файл попадёт только выбранная выборка. При пустой выборке файл открывается и содержит заголовки.

## 10. Кратко для защиты

- `Occasion → Bouquet → Order` — цепочка связей «один ко многим».
- `ReadOnlyModelViewSet` даёт гостю только `GET` списка и карточки.
- `OrderViewSet` получает только миксины создания, списка и удаления — обновления заказов нет.
- `get_queryset()` ограничивает заказы текущим `request.user`.
- `perform_create()` записывает владельца на сервере.
- `validate_delivery_date()` реализует бизнес-правило магазина.
- `BouquetFilter` преобразует пять GET-параметров в условия ORM.
- `SearchFilter` ищет фрагмент по полю `name`.
- `PageNumberPagination` возвращает по 10 объектов, а `ordering = ["name", "id"]` делает порядок стабильным.
- `@action(methods=["get"], detail=False)` создаёт адрес `/api/bouquets/seasonal/` для всей коллекции.
- `HistoricalRecords` ведёт версии модели `Bouquet`.
- `django-import-export` формирует XLSX через ресурс `BouquetResource`.
- Сессионная авторизация хранит пользователя в сессии; DRF помещает его в `request.user`.

Контрольный ORM-запрос «Букеты до 3 000 ₽ вне архива»:

```python
Bouquet.objects.filter(
    price__lte=3000,
    archived=False,
).order_by("name", "id")
```

Здесь используется `price__lte`, потому что букет стоимостью ровно 3 000 ₽ должен попасть в подборку.
