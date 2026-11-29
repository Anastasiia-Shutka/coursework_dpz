# FleetPilot — система управління автопарком

Курсова робота з дисципліни «Документування програмного забезпечення та шаблони проектування», **Проєкт 7**.

Веб-застосунок для обліку, контролю й оптимізації роботи автопарку підприємства: реєстр автомобілів і водіїв,
облік поїздок, планування ТО, облік витрат, автоматичні сповіщення, аналітичні звіти, адмін-панель.

## Технології

| Шар | Технології |
|---|---|
| Бекенд | Python 3.11+, FastAPI (REST API, OpenAPI/Swagger), SQLAlchemy 2.0 ORM, Pydantic v2 |
| БД | SQLite (файл `fleet.db`, створюється автоматично); інша СУБД — через `FLEET_DB_URL` |
| Фронтенд | SPA на чистому JavaScript (ES-модулі), Tailwind CSS (CDN), Chart.js 4 |
| Тести | pytest + FastAPI TestClient |

## Запуск

```bash
cd fleet
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python run.py
```

* Клієнтська частина: <http://127.0.0.1:8000>
* Адмін-панель: <http://127.0.0.1:8000/admin> (пароль за замовчуванням **`admin`**)
* Документація REST API (Swagger): <http://127.0.0.1:8000/docs>

Під час першого запуску БД заповнюється демо-даними (12 авто, 9 водіїв, ~6 місяців поїздок, витрат і ТО).
Перестворити дані: `python -m app.seed --reset`. Тести: `python -m pytest -q`.

> Інтерфейс підвантажує Tailwind, Chart.js і шрифт Inter з CDN, тому для коректного вигляду потрібен інтернет.

Змінні середовища: `FLEET_DB_URL`, `FLEET_ADMIN_PASSWORD`, `FLEET_SECRET_KEY`, `FLEET_SEED` (`0` — без демо-даних), `PORT`.

## Функціональність

| Вимога методички | Де реалізовано |
|---|---|
| Реєстрація автомобілів (марка, рік, VIN, технічний стан) | «Автомобілі», «Адмін-панель → Автомобілі»; валідація VIN (17 символів, без I/O/Q), унікальність VIN і номера |
| Облік використання транспорту (дата виїзду, водій, маршрут) | «Поїздки»: оформлення виїзду → старт → повернення з пробігом (та заправкою); контроль перетинів у часі, чинності посвідчення та медогляду |
| Планування ТО | «Технічне обслуговування»: план → виконання → завершення; прогноз ТО за пробігом |
| Облік витрат на паливо, ремонт, страхування | «Витрати»: категорії з власними полями (літри × ціна, номер полісу та термін дії) |
| База водіїв (ліцензія, стаж, медогляди) | «Водії» + картка водія зі статистикою поїздок |
| Сповіщення про ТО, страховку, техогляд | «Сповіщення» + дзвіночок у шапці; перераховуються автоматично після кожної зміни |
| Звіти | «Звіти»: завантаженість авто, витрати на утримання, аналітика використання; довільний період; експорт CSV/JSON |
| Адмін-панель | Вхід за паролем; CRUD усіх сутностей; налаштування (інтервали ТО, пороги сповіщень, ціна пального, назва компанії) |

## Архітектура

Шарова (Clean Architecture): залежності спрямовані всередину, доменна логіка не залежить від HTTP.

```
fleet/
├── app/
│   ├── core/          # інфраструктура: конфіг, БД, шина подій, помилки, безпека
│   ├── domain/        # сутності (ORM-моделі) та перелічувані типи
│   ├── repositories.py# патерн Repository — доступ до даних
│   ├── schemas.py     # DTO (Pydantic) для REST
│   ├── services/      # бізнес-логіка (use cases) + GoF-патерни
│   ├── api/           # REST-контролери (FastAPI routers) та DI-залежності
│   ├── main.py        # Composition Root: збирання застосунку
│   └── seed.py        # демо-дані
├── static/            # SPA: index.html, app.css, js/{core,charts,entities,pages,admin,main}.js
└── tests/
```

**REST API**: ресурси `/api/vehicles`, `/api/drivers`, `/api/trips`, `/api/maintenance`, `/api/expenses`,
`/api/notifications`, `/api/reports`, `/api/settings`, `/api/dashboard`. Методи GET/POST/PUT/PATCH/DELETE, коди
201/204/401/404/409/422; переходи станів — підресурси-дії (`POST /api/trips/{id}/start`, `/complete`, `/cancel`).
Права: диспетчер (без входу) — перегляд, поїздки, ТО, витрати; адміністратор — реєстрація авто/водіїв, редагування,
видалення, налаштування.

## GoF-патерни

| Патерн | Файл | Призначення |
|---|---|---|
| **Singleton** | `app/core/singleton.py` (`SingletonMeta`), застосовано в `AppConfig`, `Database`, `EventBus` | Один екземпляр конфігурації, пулу підключень до БД і шини подій |
| **Observer** | `app/core/events.py` (`EventBus`, `EventObserver`), `app/services/observers.py` | Сервіси публікують події (`trip.completed`, `maintenance.completed`, `expense.created`…), спостерігачі незалежно: змінюють статус авто, оновлюють пробіг і дані останнього ТО, створюють витрату за ТО, продовжують страховку за полісом, перераховують сповіщення |
| **Strategy** | `app/services/notifications.py` (`NotificationRule` + 6 правил, контекст `NotificationEngine`); `app/services/reports.py` (`ReportExporter`: CSV/JSON) | Взаємозамінні правила перевірки (ТО за пробігом/часом, заплановане ТО, страховка, техогляд, посвідчення, медогляд) і формати експорту |
| **Factory Method** | `app/services/expenses.py` (`ExpenseCreator` → `FuelExpenseCreator`, `InsuranceExpenseCreator`, …; реєстр `ExpenseFactory`) | Створення витрати з правилами конкретної категорії (паливо рахує суму з літрів × ціни, страхування вимагає поліс) |
| **Template Method** | `app/services/reports.py` (`BaseReport.generate()`), `app/services/base.py` (`CrudService.create/update/delete`) | Незмінний алгоритм побудови звіту (валідація → збір → метрики → графіки → таблиця) і CRUD-операції з перевизначуваними кроками |
| **Builder** | `app/services/reports.py` (`ReportBuilder`) | Покрокове збирання результату звіту (період, метрики, графіки, таблиця) у fluent-стилі |
| **State** | `app/services/trips.py` (`PlannedState`, `InProgressState`, `CompletedState`, `CancelledState`) | Життєвий цикл поїздки: кожен стан визначає дозволені переходи |
| **Facade** | `app/services/dashboard.py` (`DashboardFacade`) | Один виклик `overview()` збирає дані з усіх підсистем для головної сторінки |

Також: **Repository** (`app/repositories.py`), **Dependency Injection** (`app/api/deps.py`), **DTO** (`app/schemas.py`).

### Як патерни працюють разом (приклад — завершення ТО)
`MaintenanceService.complete()` → `EventBus` (Singleton) публікує `maintenance.completed` → спостерігачі:
`VehicleStatusObserver` повертає авто в статус «Вільний», `ServiceRecordObserver` записує пробіг/дату ТО,
`MaintenanceExpenseObserver` через `ExpenseFactory` (Factory Method) створює витрату, яка публікує `expense.created`,
а `NotificationRefreshObserver` запускає `NotificationEngine` (Strategy) — сповіщення «Потрібне ТО» зникає.

### SOLID
* **SRP** — сервіс = один use case; кожен спостерігач має одну відповідальність.
* **OCP** — нове правило сповіщень, категорія витрат, звіт чи формат експорту додається новим класом і реєстрацією.
* **LSP** — усі `NotificationRule`, `ExpenseCreator`, `BaseReport`, `TripState` взаємозамінні через базовий тип.
* **ISP** — вузькі інтерфейси (`EventObserver.handle`, `ReportExporter.export`).
* **DIP** — контролери отримують сервіси через DI, сервіси працюють з абстракціями репозиторіїв і шини подій.
