# StudyPlanner Microservices

## 1. Опис проєкту

StudyPlanner — вебсистема планування навчання та навчальних сесій із можливістю ділитися успіхами з батьками, колегами та друзями.

Проєкт розробляється в межах дисципліни «Мікросервісна архітектура та розподілені системи».

Архітектура системи базується на мікросервісному підході з урахуванням таких принципів проєктування:

- High Coherence — висока внутрішня зв'язність компонентів сервісу;
- Low Coupling — низька взаємна залежність мікросервісів;
- Secure-by-Design — врахування вимог безпеки на етапі проєктування.

Інфраструктура системи розгортається за допомогою Docker Compose (ПЗ №1–4) або Kubernetes (ПЗ №5).

## 2. Основні компоненти системи

| Компонент | Призначення |
|---|---|
| Auth Service | Автентифікація, профілі, ролі, управління ACL |
| Study Plan Service | Управління планами, сесіями, заняттями, подіями та тривалістю активності |
| Progress Service | Відстеження навчального прогресу, виконаних завдань та їхніх статусів |
| Frontend | Єдиний користувацький вебінтерфейс |
| PostgreSQL | Зберігання даних мікросервісів |
| RabbitMQ | Асинхронний обмін повідомленнями |
| Prometheus | Збирання та зберігання метрик |
| Grafana | Візуалізація метрик та моніторинг |
| Docker Compose | Локальне розгортання інфраструктури |
| Kubernetes | Оркестрація контейнерів у ПЗ №5 |

Документація охоплює ПЗ №1–5: предметні REST API, вебінтерфейс, спільний доступ ACL, асинхронний обмін подіями та персональні налаштування тривалості занять і розгортання в Kubernetes. Результати попередніх перевірок наведено окремо від фінальної перевірки поточної конфігурації.

## 3. Технологічний стек

### Серверна частина

- Python 3.12;
- FastAPI;
- Uvicorn;
- SQLAlchemy;
- драйвери PostgreSQL (зокрема psycopg2-binary для Auth Service);
- pika;
- prometheus-fastapi-instrumentator;
- REST API;
- JSON.

### Клієнтська частина

- React, React Router, Vite;
- Playwright — автоматизоване тестування;
- Oxlint — статичний аналіз клієнтського коду.

### Інфраструктура

| Технологія | Перевірена версія |
|---|---|
| PostgreSQL | 17.11 |
| RabbitMQ | 4.4.0 |
| Erlang | 29.1.2 |
| Prometheus | 3.16.0 |
| Grafana | 13.3.1 |
| Docker Engine | 29.9.3 |
| Docker Compose | 5.7.0 |
| Git | 2.54.0 |

Наведені версії зафіксовано під час тестування інфраструктури 24.11.2026. Фактичні версії можуть відрізнятися під час наступних розгортань, оскільки частина Docker-образів використовує плаваючі теги.
## 4. Структура проєкту

```text
StudyPlanner-Microservices/
├── auth-service/
│   ├── routers/
│   ├── database.py
│   ├── dependencies.py
│   ├── main.py
│   ├── models.py
│   ├── rabbitmq.py
│   ├── schemas.py
│   ├── security.py
│   ├── test_rabbitmq.py
│   ├── requirements.txt
│   ├── .dockerignore
│   └── Dockerfile
│
├── study-plan-service/
│   ├── docs/
│   │   └── authentication-contract.md
│   ├── migrations/
│   │   ├── 001_initial_schema.sql
│   │   ├── 002_duration_settings.sql
│   │   ├── 003_rabbitmq_events.sql
│   │   └── 004_initial_task_sync.sql
│   ├── repositories/
│   ├── routers/
│   ├── schemas/
│   ├── services/
│   ├── tests/
│   │   └── integration/
│   ├── acl_client.py
│   ├── consumer.py
│   ├── event_handlers.py
│   ├── integration_events.py
│   ├── outbox_worker.py
│   ├── publisher.py
│   ├── auth_client.py
│   ├── config.py
│   ├── database.py
│   ├── dependencies.py
│   ├── dictionaries.py
│   ├── exceptions.py
│   ├── init_db.py
│   ├── logging_config.py
│   ├── main.py
│   ├── rabbitmq.py
│   ├── security.py
│   ├── test_rabbitmq.py
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   ├── .dockerignore
│   └── Dockerfile
│
├── progress-service/
│   ├── consumer.py
│   ├── test_events_consumer.py
│   ├── auth_client.py
│   ├── database.py
│   ├── db_init.py
│   ├── events.py
│   ├── main.py
│   ├── progress_api.py
│   ├── progress_calc.py
│   ├── rabbitmq.py
│   ├── schemas.py
│   ├── security.py
│   ├── test_progress_api.py
│   ├── test_rabbitmq.py
│   ├── test_tokens.py
│   ├── requirements.txt
│   ├── .dockerignore
│   └── Dockerfile
│
├── frontend/
│   ├── src/
│   ├── tests/
│   ├── .env.example
│   ├── package.json
│   ├── package-lock.json
│   ├── playwright.config.js
│   ├── vite.config.js
│   ├── Dockerfile
│   ├── .dockerignore
│   └── nginx.conf
│
├── k8s/
│   ├── infrastructure/
│   ├── auth-service/
│   ├── study-plan-service/
│   ├── progress-service/
│   └── frontend/
│
├── infrastructure/
│   ├── postgres/
│   │   └── init/
│   │       ├── 01-create-schemas.sql
│   │       └── 02-create-users.sh
│   ├── prometheus/
│   │   └── prometheus.yml
│   └── grafana/
│       ├── dashboards/
│       │   ├── auth-service-dashboard.json
│       │   ├── study-plan-service-dashboard.json
│       │   └── progress-service-dashboard.json
│       └── provisioning/
│           ├── dashboards/
│           │   └── dashboards.yml
│           └── datasources/
│               └── datasources.yml
│
├── studyplanner_integration.py
├── compose.yaml
├── .env.example
├── .gitignore
├── .gitattributes
└── README.md
```

### Призначення основних директорій і файлів

| Компонент | Призначення |
|---|---|
| auth-service/ | Автентифікація та управління користувачами |
| study-plan-service/ | Управління навчальними планами та ресурсами |
| progress-service/ | Відстеження навчального прогресу |
| frontend/ | Клієнтський застосунок React та його тести |
| infrastructure/ | Конфігурація PostgreSQL, Prometheus та Grafana для Compose |
| k8s/ | Маніфести Kubernetes |
| routers/ | Обробка HTTP-запитів REST API |
| schemas/ | Моделі та валідація даних |
| services/ | Реалізація бізнес-логіки |
| repositories/ | Виконання операцій із базою даних |
| migrations/ | Створення та оновлення структури бази даних |
| tests/ | Автоматизоване тестування |
| docs/ | Технічна документація мікросервісу |
| auth_client.py | Міжсервісна перевірка актуальності JWT |
| security.py | Механізми безпеки та перевірки JWT |
| studyplanner_integration.py | Комплексне міжсервісне тестування |
| compose.yaml | Конфігурація розгортання системи Docker Compose |
| .env.example | Шаблон змінних середовища |

Наведено скорочену структуру інтегрованого проєкту. Вкладені предметні модулі, окремі тестові файли та службові файли відображено узагальнено.

Конфіденційні файли, локальні резервні копії та службові директорії Git у структурі не наведено.

## 5. Підготовка середовища розробки

Для запуску проєкту необхідно встановити:

- Git;
- Docker Desktop із підтримкою Docker Compose;
- Visual Studio Code або інший редактор програмного коду;
- Node.js і npm (версія Node.js, сумісна з Vite 8: 20.19+ або 22.12+);
- Python для локальних тестових сценаріїв.

Для Windows рекомендовано використовувати Docker Desktop із WSL 2.

Перевірка встановлених інструментів:

```cmd
git --version
docker --version
docker compose version
```

## 6. Завантаження проєкту

Клонувати репозиторій:

```cmd
git clone https://github.com/daria-hlyha/StudyPlanner-Microservices.git
```

Перейти до директорії проєкту:

```cmd
cd StudyPlanner-Microservices
```

Для версії ПЗ №5 (після публікації спільної гілки):

```cmd
git fetch origin
git switch integration/pz5
```

Для відтворення окремої версії ПЗ №4 використовуйте `git switch integration/pz4`. Розділи 7–17 описують запуск через Docker Compose; інструкція Kubernetes наведена в розділі 22.

Відкрити проєкт у Visual Studio Code:

```cmd
code .
```

## 7. Налаштування змінних середовища

Створити файл `.env` на основі `.env.example`, якщо файл `.env` ще не існує:

```cmd
if not exist .env copy .env.example .env
```

Відкрити файл:

```cmd
code .env
```

У файлі необхідно встановити власні значення паролів та облікових даних.

| Змінна | Призначення |
|---|---|
| POSTGRES_DB | Назва бази даних |
| POSTGRES_USER | Адміністративний користувач PostgreSQL |
| POSTGRES_PASSWORD | Пароль адміністративного користувача |
| AUTH_DB_PASSWORD | Пароль користувача Auth Service |
| STUDY_PLAN_DB_PASSWORD | Пароль користувача Study Plan Service |
| PROGRESS_DB_PASSWORD | Пароль користувача Progress Service |
| RABBITMQ_USER | Користувач RabbitMQ |
| RABBITMQ_PASSWORD | Пароль RabbitMQ |
| STUDY_PLAN_RABBITMQ_WORKERS_ENABLED | Запуск Consumer та Outbox Worker Study Plan Service (true за замовчуванням у Compose) |
| GRAFANA_ADMIN_USER | Адміністратор Grafana |
| GRAFANA_ADMIN_PASSWORD | Пароль адміністратора Grafana |
| JWT_SECRET_KEY | Спільний секретний ключ для підпису та перевірки JWT |
| JWT_ALGORITHM | Алгоритм підпису JWT (HS256) |
| JWT_ISSUER | Ідентифікатор видавця токена (studyplanner-auth) |
| JWT_AUDIENCE | Цільова аудиторія токена (studyplanner-api) |
| JWT_ACCESS_TOKEN_EXPIRE_MINUTES | Термін дії токена доступу (60 хвилин) |
| AUTH_SERVICE_URL | Внутрішня адреса Auth Service (http://auth-service:8000) |
| AUTH_SERVICE_TIMEOUT | Час очікування відповіді Auth Service (5 секунд) |

Файл `.env` містить конфіденційні налаштування та не повинен завантажуватися до GitHub.

Файл `.env.example` є шаблоном і не містить фактичних паролів.

Зміна паролів у `.env` після першої ініціалізації постійних сховищ не змінює автоматично вже створені облікові записи.

### Налаштування JWT та міжсервісної автентифікації

Перед запуском системи необхідно встановити криптографічно стійке значення JWT_SECRET_KEY у локальному файлі `.env` (щонайменше 32 байти).

Auth Service, Study Plan Service та Progress Service повинні використовувати узгоджені параметри перевірки JWT.

Auth Service відповідає за видачу та відкликання токенів. Study Plan Service і Progress Service здійснюють локальну криптографічну перевірку JWT та перевірку його актуальності через Auth Service.

У разі недоступності Auth Service захищені запити до предметних мікросервісів відхиляються з HTTP 503 Service Unavailable.

Фактичне значення JWT_SECRET_KEY, паролі та інші конфіденційні параметри не повинні зберігатися в Git-репозиторії.

Детальні правила визначено в [контракті автентифікації v1.3](study-plan-service/docs/authentication-contract.md).

### Налаштування Frontend

У корені проєкту створити локальний файл налаштувань Frontend:

```cmd
if not exist frontend\.env copy frontend\.env.example frontend\.env
```

Для ПЗ №4 значення `VITE_RABBITMQ_SYNC_ENABLED=true` активує асинхронну синхронізацію. Vite читає `frontend/.env` під час запуску або збирання, а не `.env.example`. Після зміни параметра перезапустити Vite або повторно зібрати застосунок. Не записувати секрети у змінні `VITE_*`: вони доступні клієнтському коду.

Обидва параметри синхронізації мають бути узгоджені. Для демонстрації ПЗ №4 встановити обидва в `true`. Режим `false` у Frontend зберігає попередню REST-синхронізацію; не слід поєднувати його з активним Outbox для штатної демонстрації.

## 8. Запуск проєкту

Запустити Docker Desktop.

Перевірити конфігурацію Docker Compose:

```cmd
docker compose config --quiet
```

Переглянути перелік компонентів:

```cmd
docker compose config --services
```

Створити Docker-образи та запустити інфраструктуру:

```cmd
docker compose up -d --build
```

Перевірити стан контейнерів:

```cmd
docker compose ps
```

До складу інфраструктури входять сім контейнерів:

- auth-service;
- study-plan-service;
- progress-service;
- postgres;
- rabbitmq;
- prometheus;
- grafana.

Після успішного запуску п'ять контейнерів із налаштованим Healthcheck повинні отримати статус `healthy`, а Prometheus і Grafana — статус `Up`.

### 8.1. Запуск клієнтського застосунку

Після готовності мікросервісів відкрити окремий CMD у корені проєкту:

```cmd
cd frontend
npm ci
npm run dev
```

Відкрити http://localhost:5173. Vite перенаправляє `/api/auth`, `/api/study-plan`, `/api/progress` на локальні порти 8000, 8001, 8002 відповідно. Frontend у ПЗ №4 запускається окремо від семи контейнерів Compose.

Перед створенням або зміною даних перевірити готовність споживачів RabbitMQ та Outbox (розділ 12). У разі зайнятих портів використати ізольоване тестове середовище з узгодженими портами та проксі, не зупиняючи чужі проєкти.

## 9. Доступ до компонентів системи

| Компонент | Адреса |
|---|---|
| Frontend | http://localhost:5173 |
| Auth Service | http://127.0.0.1:8000 |
| Study Plan Service | http://127.0.0.1:8001 |
| Progress Service | http://127.0.0.1:8002 |
| Auth Service — Swagger UI | http://127.0.0.1:8000/docs |
| Study Plan Service — Swagger UI | http://127.0.0.1:8001/docs |
| Progress Service — Swagger UI | http://127.0.0.1:8002/docs |
| RabbitMQ Management | http://127.0.0.1:15672 |
| Prometheus | http://127.0.0.1:9090 |
| Grafana | http://127.0.0.1:3000 |

### Внутрішні мережеві адреси

| Компонент | Адреса всередині Docker |
|---|---|
| Auth Service | auth-service:8000 |
| Study Plan Service | study-plan-service:8000 |
| Progress Service | progress-service:8000 |
| PostgreSQL | postgres:5432 |
| RabbitMQ | rabbitmq:5672 |
| RabbitMQ Management | rabbitmq:15672 |
| Prometheus | prometheus:9090 |
| Grafana | grafana:3000 |

Усі контейнери взаємодіють через внутрішню мережу Docker Compose.

PostgreSQL та AMQP-порт RabbitMQ не публікуються на комп'ютері користувача.

## 10. REST API мікросервісів

Реалізовано діагностичні та предметні маршрути для перевірки працездатності й використання системи.

| Метод | Маршрут | Auth | Study Plan | Progress |
|---|---|---|---|---|
| GET | / | Так | Так | Так |
| GET | /db-check | Так | Так | Так |
| GET | /rabbitmq-check | Так | Так | Так |
| GET | /metrics | Так | Так | Так |
| GET | /consumer-check | — | Так | Так |
| GET | /outbox-check | — | Так | — |
| GET | /docs | Так | Так | Так |
| GET | /redoc | Так | Так | Так |
| GET | /openapi.json | Так | Так | Так |

Призначення маршрутів:

- `/` — перевірка доступності мікросервісу;
- `/db-check` — перевірка підключення до PostgreSQL;
- `/rabbitmq-check` — перевірка підключення до RabbitMQ;
- `/metrics` — надання метрик для Prometheus;
- `/docs` — інтерактивна документація Swagger UI;
- `/redoc` — альтернативна документація API;
- `/openapi.json` — специфікація OpenAPI.

Успішна діагностична перевірка повертає HTTP 200 OK. Оброблені помилки підключення до компонентів інфраструктури повертають HTTP 503 Service Unavailable.

### 10.1. Предметні REST API

У межах ПЗ №3 реалізовано предметні маршрути трьох мікросервісів:

- Auth Service — реєстрація, вхід, вихід, перевірка JWT та отримання профілю користувача.
- Study Plan Service — управління навчальними планами, дисциплінами, модулями, завданнями та іншими навчальними ресурсами.
- Progress Service — управління статусами завдань, історією виконання, навчальними цілями та розрахунок прогресу.

Актуальний перелік маршрутів, параметрів і моделей даних доступний у Swagger UI кожного мікросервісу.

Захищені маршрути використовують JWT Bearer Authentication.

### 10.2. Основні нові та змінені маршрути ПЗ №4

| Сервіс | Метод і маршрут | Призначення |
|---|---|---|
| Auth | GET `/api/v1/roles` | Список ролей |
| Auth | POST `/api/v1/roles/access` | Надання спільного доступу |
| Auth | GET `/api/v1/roles/access/resource/{resource_id}` | Список ACL-записів ресурсу |
| Auth | GET `/api/v1/roles/access/my` | Отримані дозволи |
| Auth | PATCH `/api/v1/roles/access/{access_id}` | Зміна ролі |
| Auth | DELETE `/api/v1/roles/access/{access_id}` | Відкликання дозволу |
| Auth | GET `/api/v1/roles/access/check` | Міжсервісна перевірка прав |
| Study Plan | GET `/plans/shared` | Спільні плани |
| Study Plan | GET, PUT, DELETE `/duration-settings` | Перегляд, зміна, скидання тривалості |
| Progress | GET `/progress/plans/{plan_id}` | Прогрес доступного плану |
| Progress | GET `/progress/plans/{plan_id}/modules` | Прогрес модулів |
| Progress | GET `/tasks?plan_id=...` | Завдання доступного плану |

Маршрут `/api/v1/roles/access/check` приймає обов'язкові UUID `resource_id`, `user_id`, `owner_id`. Повертає `has_access`, `role`, `can_view`, `can_comment`, `can_edit` та ідентифікатори. Фактичний власник визначається предметним сервісом; обмеження поточної реалізації наведено в розділі 16.

## 11. PostgreSQL

Система використовує один сервер PostgreSQL із базою даних `studyplanner`.

Для забезпечення ізоляції даних кожен мікросервіс використовує окрему схему та окрему роль PostgreSQL.

| Мікросервіс | Схема | Користувач PostgreSQL |
|---|---|---|
| Auth Service | auth | auth_user |
| Study Plan Service | study_plan | study_plan_user |
| Progress Service | progress | progress_user |

### 11.1. Ініціалізація бази даних

Під час першого запуску з порожнім Docker-томом PostgreSQL автоматично виконує скрипти з директорії:

```text
infrastructure/postgres/init/
```

Призначення скриптів:

- `01-create-schemas.sql` — створення окремих схем;
- `02-create-users.sh` — створення ролей, налаштування прав доступу та схем за замовчуванням.

### 11.2. Розмежування прав доступу

Кожному користувачу надаються права `USAGE` та `CREATE` для власної схеми.

| Користувач | auth | study_plan | progress |
|---|---|---|---|
| auth_user | Дозволено | Заборонено | Заборонено |
| study_plan_user | Заборонено | Дозволено | Заборонено |
| progress_user | Заборонено | Заборонено | Дозволено |

Матриця відображає права USAGE та CREATE для трьох предметних схем.

Користувачі мікросервісів не мають прав суперкористувача, створення баз даних або створення інших ролей.

Параметр `search_path` забезпечує вибір відповідної схеми за замовчуванням.

### 11.3. Перевірка підключення

```cmd
curl http://localhost:8000/db-check
curl http://localhost:8001/db-check
curl http://localhost:8002/db-check
```

Приклад відповіді Study Plan Service:

```json
{
  "status": "connected",
  "user": "study_plan_user",
  "database": "studyplanner",
  "current_schema": "study_plan"
}
```

### 11.4. Оновлення наявної бази даних

Скрипти ініціалізації PostgreSQL виконуються лише під час першого створення бази даних у порожньому сховищі.

Для застосування оновленого search_path до вже створеної бази даних необхідно відкрити консоль PostgreSQL:

```cmd
docker compose exec postgres sh -c "psql -U $POSTGRES_USER -d $POSTGRES_DB -v ON_ERROR_STOP=1"
```

Виконати:

```sql
ALTER ROLE auth_user SET search_path TO auth;
ALTER ROLE study_plan_user SET search_path TO study_plan;
ALTER ROLE progress_user SET search_path TO progress;
```

Вийти з консолі:

```text
\q
```

Перезапустити мікросервіси:

```cmd
docker compose restart auth-service study-plan-service progress-service
```

### 11.5. Зміни структури БД у ПЗ №4

| Схема | Зміни |
|---|---|
| auth | `resource_access`: UUID запису, ресурсу, власника, отримувача, ролі, тип ресурсу, дата надання; унікальна пара `(resource_id, user_id)` |
| study_plan | Таблиця персональної тривалості, `event_outbox`, `processed_events` |
| progress | `processed_events` — журнал оброблених подій |

Auth Service створює нову таблицю через SQLAlchemy `Base.metadata.create_all` при старті та ініціалізує базові ролі. Progress Service оновлює схему через `db_init.py` (версія 3). Study Plan Service застосовує послідовні міграції:

- `001_initial_schema.sql` — початкова структура;
- `002_duration_settings.sql` — персональні налаштування;
- `003_rabbitmq_events.sql` — Outbox і журнал подій;
- `004_initial_task_sync.sql` — події для наявних завдань.

Міграції розраховані на збереження наявних даних; перед оновленням робочої БД необхідно створити резервну копію. Не видаляти Docker-томи для застосування міграцій. Історичну кількість таблиць ПЗ №3 наведено в розділі 20; фактичну кількість після фінального запуску ПЗ №4 слід перевірити окремо.

## 12. RabbitMQ

У ПЗ №4 усі три мікросервіси використовують спільний обмінник `studyplanner.events` (topic, durable). Routing key відповідає назві події. Споживачі працюють у фонових потоках.

| Черга | Споживач |
|---|---|
| `auth_service.events` | Auth Service |
| `study-plan-service.events` | Study Plan Service |
| `progress-service.events` | Progress Service |

| Подія | Відправник | Отримувач | Призначення |
|---|---|---|---|
| `auth.user.registered` | Auth | Study Plan | Реєстрація користувача |
| `study_plan.task.created` | Study Plan | Progress | Створення запису завдання |
| `study_plan.task.updated` | Study Plan | Progress | Оновлення метаданих із збереженням статусу |
| `study_plan.task.deleted` | Study Plan | Progress | Видалення завдання |
| `study_plan.module.deleted` | Study Plan | Progress | Видалення завдань і цілей модуля |
| `study_plan.plan.deleted` | Study Plan | Auth, Progress | Очищення ACL та пов'язаних даних прогресу |
| `progress.task.status_changed` | Progress | Study Plan | Реєстрація події зміни статусу |

### Формат повідомлень

JSON-конверт містить `event_id` (UUID), `event_type`, `event_version`, `occurred_at` (UTC), `source`, `data`. Auth використовує версію `"1.0"`, Study Plan та Progress — число `1`. Consumer Study Plan підтримує обидва погоджені формати відповідно до джерела.

Події створення й оновлення завдань містять `task_id`, `user_id`, `plan_id`, `module_id`, `subject_id`, `task_type`, `task_number`, `title`. Події видалення містять ідентифікатор відповідного ресурсу та `user_id`. Для видалення плану також передаються `resource_id`, `resource_type`; перед цією подією формуються події видалення його модулів, включно з порожніми. Подія реєстрації містить `user_id`, `username`, `email`, `roles`. Подія зміни статусу містить ідентифікатори завдання, користувача, плану, модуля, старий і новий статус, дату завершення та показники прогресу.

### Transactional Outbox та ідемпотентність

Study Plan Service записує подію в `study_plan.event_outbox` у тій самій транзакції, що й зміна предметних даних. Worker публікує її з підтвердженням брокера, після успіху позначає опублікованою, а після помилки повторює спробу. Можлива повторна доставка; Study Plan та Progress реєструють `event_id` у власних таблицях `processed_events`. Auth очищає ACL-записи під час видалення плану. Publisher Auth і Progress не використовують Transactional Outbox; гарантії доставки цих сервісів не є тотожними гарантіям Study Plan.

Міграція `004_initial_task_sync.sql` забезпечує початкову публікацію наявних завдань. Повторне отримання метаданих завдання Progress Service не повинно скидати статус або історію. Статуси залишаються відповідальністю Progress Service; Study Plan лише реєструє вхідні події.

У режимі RabbitMQ Frontend надсилає CRUD-запити завдань до Study Plan Service, очікує актуальних даних Progress Service та не дублює CRUD через REST API Progress. Зміна статусу виконується через Progress Service.

### 12.1. Перевірка доступності RabbitMQ

```cmd
docker compose exec rabbitmq rabbitmq-diagnostics -q ping
```

Перевірка підключення мікросервісів:

```cmd
curl http://localhost:8000/rabbitmq-check
curl http://localhost:8001/rabbitmq-check
curl http://localhost:8002/rabbitmq-check
```

Очікувана відповідь:

```json
{"status":"connected"}
```

Додаткові перевірки споживачів і Outbox:

```cmd
curl http://localhost:8001/consumer-check
curl http://localhost:8001/outbox-check
curl http://localhost:8002/consumer-check
```

Перевірити підключення Consumer, стан Worker, відсутність неопублікованих подій після завершення синхронізації та лічильники помилок. HTTP 200 сам по собі не підтверджує готовність цих фонових процесів. Для Auth перевірити журнали та наявність споживача черги через RabbitMQ Management.

### 12.2. Тестування повідомлень

Тестування Auth Service:

```cmd
docker compose exec auth-service python test_rabbitmq.py
```

Очікуваний результат:

```text
Sent: Auth Service test message
Received: Auth Service test message
RabbitMQ test: PASSED
```

Тестування Study Plan Service:

```cmd
docker compose exec study-plan-service python test_rabbitmq.py
```

Очікуваний результат:

```text
Sent: Study Plan Service test message
Received: Study Plan Service test message
RabbitMQ test: PASSED
```

Тестування Progress Service:

```cmd
docker compose exec progress-service python test_rabbitmq.py
```

Очікуваний результат:

```text
Sent: Progress Service test message
Received: Progress Service test message
RabbitMQ test: PASSED
```

### 12.3. Тестові черги

| Черга | Мікросервіс | Тип |
|---|---|---|
| auth_test | Auth Service | Durable |
| study_plan_test | Study Plan Service | Durable |
| progress_test | Progress Service | Durable |

Перевірка стану черг:

```cmd
docker compose exec rabbitmq rabbitmqctl list_queues name durable messages messages_ready messages_unacknowledged consumers
```

Тестові скрипти перевіряють публікацію з підтвердженням брокера, отримання, відповідність повідомлень та підтвердження отримання через власні тестові черги. У разі помилки скрипт завершується з ненульовим кодом. Перед послідовним запуском тестів перевірте, що тестові черги порожні та не мають інших споживачів. Виконуйте команди запуску окремо.

Ці діагностичні скрипти використовують окремі тестові черги; вони не замінюють перевірку предметних подій.


### 12.4. Збереження даних RabbitMQ

Для контейнера RabbitMQ у файлі `compose.yaml` встановлено постійне ім'я хоста:

```yaml
hostname: rabbitmq
```

Це забезпечує стабільне ім'я вузла RabbitMQ та використання відповідної директорії даних у постійному сховищі `rabbitmq_data` після перестворення контейнера.

Для перевірки збереження тестових черг використовується команда:

```cmd
docker compose up -d --force-recreate rabbitmq
```

Ця команда перестворює контейнер брокера та тимчасово перериває підключення. Для звичайної перевірки запускати її не потрібно. Після завершення запуску брокера виконується перевірка:

```cmd
docker compose exec rabbitmq rabbitmqctl list_queues name durable messages messages_ready messages_unacknowledged consumers
```

Під час тестування підтверджено збереження черг `study_plan_test` та `progress_test` після перестворення контейнера RabbitMQ.


## 13. Моніторинг системи

Для моніторингу мікросервісів використовуються Prometheus та Grafana.

### 13.1. Prometheus

Prometheus збирає метрики через маршрут `/metrics`.

Конфігурація зберігається у файлі:

```text
infrastructure/prometheus/prometheus.yml
```

Налаштовано чотири джерела метрик:

| Джерело | Адреса |
|---|---|
| Auth Service | auth-service:8000 |
| Study Plan Service | study-plan-service:8000 |
| Progress Service | progress-service:8000 |
| Prometheus | localhost:9090 |

Інтервал збирання метрик становить 15 секунд.

Перевірка готовності Prometheus:

```cmd
curl http://localhost:9090/-/healthy
curl http://localhost:9090/-/ready
```

Перевірка джерел метрик:

http://localhost:9090/targets

Для перевірки доступності джерел використовується запит PromQL:

```promql
up
```

Значення `1` означає успішне отримання метрик, а `0` — невдалу спробу їх отримання.

Для перегляду кількості HTTP-запитів використовується метрика:

```promql
http_requests_total
```

### 13.2. Grafana

Grafana використовується для графічного відображення метрик, отриманих із Prometheus.

Адреса джерела даних у внутрішній мережі Docker:

```text
http://prometheus:9090
```

Для кожного мікросервісу створено окрему інформаційну панель:

- StudyPlanner — Auth Service;
- StudyPlanner — Study Plan Service;
- StudyPlanner — Progress Service.

Кожна панель містить три показники:

| Показник | Призначення |
|---|---|
| Availability | Доступність джерела метрик |
| HTTP Requests | Середня інтенсивність HTTP-запитів за секунду |
| Request Duration | Середня тривалість обробки HTTP-запитів |

Для розрахунку інтенсивності та середньої тривалості запитів використовується п'ятихвилинне вікно.

Поточні показники включають автоматичні діагностичні запити та запити збирання метрик.

### 13.3. Автоматичне налаштування Grafana

У проєкті передбачено механізм provisioning для автоматичного налаштування джерела даних та завантаження інформаційних панелей.

Конфігураційні файли:

```text
infrastructure/grafana/provisioning/datasources/datasources.yml
infrastructure/grafana/provisioning/dashboards/dashboards.yml
```

JSON-файли інформаційних панелей:

```text
infrastructure/grafana/dashboards/auth-service-dashboard.json
infrastructure/grafana/dashboards/study-plan-service-dashboard.json
infrastructure/grafana/dashboards/progress-service-dashboard.json
```

Перевірка працездатності Grafana:

```cmd
curl http://localhost:3000/api/health
```

Працездатність трьох інформаційних панелей та їх підключення до Prometheus підтверджено в розгорнутій інфраструктурі.

## 14. Автоматична перевірка працездатності

Для п'яти компонентів інфраструктури налаштовано Healthcheck.

| Компонент | Перевірка | Інтервал |
|---|---|---|
| PostgreSQL | pg_isready | 10 секунд |
| RabbitMQ | rabbitmq-diagnostics check_port_connectivity | 10 секунд |
| Auth Service | /db-check, /rabbitmq-check | 30 секунд |
| Study Plan Service | /db-check, /rabbitmq-check | 30 секунд |
| Progress Service | /db-check, /rabbitmq-check | 30 секунд |

Для запуску мікросервісів використовується параметр `depends_on` з умовою `service_healthy`.

Усі три мікросервіси очікують готовності PostgreSQL і RabbitMQ. HTTP-запити Healthcheck мають власні таймаути; повторні спроби з’єднання з RabbitMQ можуть тривати довше за таймаут HTTP-запиту.

Перевірка стану контейнерів:

```cmd
docker compose ps
```

Можливі стани:

- `starting` — виконується початкова перевірка;
- `healthy` — автоматична перевірка успішна;
- `unhealthy` — автоматична перевірка не пройдена;
- `Up` — контейнер запущено.

Статус healthy підтверджує успішність налаштованих перевірок, але не гарантує відсутності всіх можливих помилок.

## 15. Постійне зберігання даних

Для збереження даних використовуються Docker Volume.

| Docker Volume | Призначення |
|---|---|
| postgres_data | Дані PostgreSQL |
| rabbitmq_data | Дані RabbitMQ |
| prometheus_data | Зібрані метрики Prometheus |
| grafana_data | Внутрішні дані та налаштування Grafana |

Docker Volume забезпечують збереження даних під час звичайної зупинки, повторного запуску та перестворення контейнерів.

## 16. Безпека інфраструктури

На поточному етапі передбачено такі механізми безпеки:

- використання окремих користувачів PostgreSQL;
- розмежування прав доступу до схем;
- обмеження адміністративних привілеїв;
- зберігання паролів у змінних середовища;
- виключення файлу `.env` із Git;
- використання `.dockerignore` у кожному мікросервісі для виключення локальних конфіденційних файлів, кешу та віртуальних середовищ із контексту складання;
- використання внутрішньої мережі Docker;
- відсутність публікації портів PostgreSQL та AMQP;
- прив'язка опублікованих портів до локальної адреси 127.0.0.1;
- повернення узагальнених повідомлень про оброблені помилки підключення.

У межах ПЗ №3 додатково реалізовано:

- автентифікацію користувачів на основі JWT;
- локальну криптографічну перевірку JWT;
- міжсервісну перевірку актуальності JWT через Auth Service;
- відкликання токенів після виходу із системи;
- розмежування доступу до навчальних ресурсів;
- принцип fail-closed при недоступності Auth Service.

Єдині правила автентифікації визначено в [контракті автентифікації v1.3](study-plan-service/docs/authentication-contract.md).

### 16.1. Механізм ACL

Auth Service зберігає дозволи для конкретного навчального плану. Власник керує спільним доступом через панель профілю `SharedAccessPanel.jsx`. Study Plan Service перевіряє фактичного власника, надані дозволи та роль; Progress Service використовує міжсервісну перевірку прав для доступу до прогресу. Спільний Frontend показує плани та прогрес у режимі перегляду.

| Роль | Перегляд | Дозвіл на коментування | Редагування |
|---|---|---|---|
| owner | Так | Так | Так |
| viewer | Так | Ні | Ні |
| commenter | Так | Так | Ні |
| Без доступу | Ні | Ні | Ні |

Окремого механізму створення коментарів не реалізовано. Відкликання дозволу обмежує подальший доступ; видалення плану ініціює очищення ACL через RabbitMQ.

### 16.2. Відомі обмеження

- Міжсервісний `/api/v1/roles/access/check` довіряє переданому `owner_id` і не має власної перевірки автентифікації. Запит ACL-запису фільтрується за ресурсом та отримувачем, а не за фактичним власником. Необхідне додаткове захищення міжсервісного API.
- Перевірки фактичного власника під час надання дозволу та доступу до списку ACL-записів у Auth Service потребують посилення. Це обмеження залишається актуальним; функціональні негативні сценарії не замінюють повного аудиту авторизації.
- У `ProfilePage.jsx` залишено застарілий ключ відображення `observer` замість `viewer` (логіка дозволів від цього не залежить).
- Надійність доставки подій Auth і Progress обмежена відсутністю Outbox. Повний аудит безпеки та навантажувальне тестування не проводилися.
- Початкова синхронізація не є загальним механізмом видалення всіх історичних осиротілих записів прогресу.

## 17. Управління інфраструктурою

### Перегляд стану контейнерів

```cmd
docker compose ps
```

### Перегляд журналів роботи

```cmd
docker compose logs --tail=50
```

### Перегляд журналів окремого сервісу

```cmd
docker compose logs --tail=50 study-plan-service
```

### Перезапуск окремого сервісу

```cmd
docker compose restart study-plan-service
```

### Оновлення сервісу після зміни програмного коду

```cmd
docker compose build study-plan-service
docker compose up -d --no-deps study-plan-service
```

### Зупинка інфраструктури

```cmd
docker compose down
```

### Повторний запуск

```cmd
docker compose up -d
```

Не використовуйте `docker compose down -v` без необхідності, оскільки параметр `-v` видаляє постійні Docker-томи зі збереженими даними.

## 18. Git-гілки та командна робота

| Гілка | Призначення |
|---|---|
| `main` | Основна гілка |
| `integration/pz3` | Інтегрована ПЗ №3 |
| `feature/pz4-auth-service` | Auth Service, Вікторія Громова |
| `feature/pz4-study-plan-service` | Study Plan Service, Дар'я Глига |
| `feature/pz4-progress-service` | Progress Service, Наталія |
| `integration/pz4` | Завершена спільна версія ПЗ №4 |
| `feature/kubernetes/study_plan_service` | Спільна інфраструктура, Study Plan та Frontend у Kubernetes |
| `feature/pz5-auth-service` | Kubernetes Auth Service |
| `feature/pz5-progress-service` | Kubernetes Progress Service |
| `integration/pz5` | Спільна версія ПЗ №5 |

Вихідні версії для інтеграції: Auth `5208d38`, Study Plan `ad886c4`, Progress `1207bab`. Попередня локальна протестована інтеграція — `d065773`. Фінальну ПЗ №4 об’єднано через Pull Request #13 (`aaa4cf0`). ПЗ №5 базується на цій версії; Kubernetes-конфігурації інтегровано окремо в `integration/pz5`.

## 19. Реалізована функціональність і внесок команди

### Auth Service — Вікторія Громова

Рольова модель, таблиця ACL, маршрути керування доступом і міжсервісна перевірка прав, пошук користувачів та панель спільного доступу в профілі, публікація реєстрації користувача й очищення ACL після видалення плану. Окреме необов'язкове завдання не виконувалося.

### Study Plan Service — Дар'я Глига

Publisher, Consumer, Transactional Outbox, валідація та ідемпотентність подій, початкова синхронізація, каскадне видалення, перевірка ACL для навчальних ресурсів, спільні плани у Frontend і асинхронна синхронізація завдань. Додаткове завдання b.iii — персональні налаштування тривалості 8 типів занять та 11 типів сесій, включно з читанням, автоматичний розрахунок завершення, ручне редагування й перенесення, відновлення стандартних значень, інтеграція з календарем. Допустима тривалість — від 1 до 1440 хвилин. Зміна налаштувань не змінює вже створені заняття.

### Progress Service — Наталія

Споживання подій Study Plan, створення, оновлення та видалення записів прогресу, ідемпотентність, доступ до прогресу спільних планів, публікація зміни статусу. Функція d.iii (статуси завдань, історія, дата завершення) реалізована ще в ПЗ №3 та збережена в ПЗ №4.

### Спільна інтеграція

Три сервіси використовують PostgreSQL, RabbitMQ, JWT, REST API та спільний React Frontend. Моніторинг здійснюється через Prometheus і Grafana. У ПЗ №5 ці компоненти розгорнуто в Kubernetes: Дар’я підготувала спільну інфраструктуру, Study Plan та Frontend; Наталія — маніфести Auth і Progress. Результати спільної інтеграції наведено в розділі 22.

## 20. Результати перевірки основи для ПЗ № 3

Дата тестування: 26.11.2026.

| Перевірка | Фактичний результат |
|---|---|
| Складання Docker-образів | 3 із 3 успішно |
| Запуск контейнерів | 7 із 7 запущено |
| Healthcheck | 5 із 5 healthy |
| PostgreSQL | 3 із 3 підключення з відповідними ролями та схемами |
| RabbitMQ — підключення | 3 із 3 connected |
| RabbitMQ — тестування повідомлень | 3 із 3 PASSED |
| Маршрути /metrics | HTTP 200 для всіх трьох мікросервісів |
| Prometheus | 4 із 4 джерел UP, up = 1 |
| Grafana | 3 інформаційні панелі, 9 показаних панелей із даними |

Перевірки підтверджують працездатність базової інфраструктури. Вони не є навантажувальними тестами, аудитом усіх прав доступу чи перевіркою повної предметної функціональності. Перевірка збереження нової черги `auth_test` після перестворення брокера окремо не виконувалася.

### 20.1. Результати комплексного тестування ПЗ №3

Дата тестування: 30.11.2026.

| Перевірка | Фактичний результат |
|---|---|
| Складання Docker-образів | 3 із 3 успішно |
| Запуск контейнерів | 7 із 7 |
| Healthcheck | 5 із 5 healthy |
| PostgreSQL | 3 схеми, 19 таблиць |
| Розмежування прав доступу до таблиць | 9 із 9 комбінацій відповідають очікуванням |
| Діагностичні HTTP-запити | 9 із 9 успішно |
| Ізольовані тести Study Plan Service | 1485 passed |
| Інтеграційні тести Study Plan Service із PostgreSQL | 245 passed |
| Загальна кількість тестів Study Plan Service | 1730 passed |
| Комплексні міжсервісні перевірки | 54 із 54 успішно |
| Недоступність та відновлення Auth Service | 11 із 11 успішно |
| Відкликання JWT | HTTP 401 |
| Недоступність Auth Service | HTTP 503 |
| Відновлення Auth Service | HTTP 200 |
| RabbitMQ | Обмінник progress_events створено |
| Prometheus | Усі три мікросервіси UP |
| Grafana | Наявні три інформаційні панелі |

### 20.2. Запуск інтеграційного тестування

Перед запуском необхідно розгорнути систему через Docker Compose.

Комплексне міжсервісне тестування:

    python studyplanner_integration.py

Перевірка недоступності та відновлення Auth Service:

    python studyplanner_integration.py --auth-unavailable

Для виконання сценаріїв необхідний Python. Додаткові бібліотеки Python не потрібні.

Другий сценарій тимчасово зупиняє Auth Service та відновлює його після перевірки. Його необхідно виконувати лише в локальному тестовому середовищі.

Тестові сценарії створюють окремі тестові облікові записи.

Отримані результати підтверджують працездатність системи в межах перевірених сценаріїв. Вони не є підтвердженням повного покриття програмного коду, повним аудитом безпеки або навантажувальним тестуванням.

## 21. Результати тестування ПЗ №4

Попереднє інтеграційне середовище (11–12.12.2026, локальна версія `d065773`):

| Перевірка Study Plan та відповідного Frontend | Результат |
|---|---:|
| Модульні тести Backend (без окремого test_database.py та integration) | 2001 passed |
| Інтеграційні тести PostgreSQL | 264 passed, 3 skipped |
| Playwright | 109 passed |
| Загалом успішних у цих запусках | 2374 |
| Окремі тести доставки RabbitMQ, попередній запуск | 3 passed |

Перевірено реєстрацію, створення завдань через RabbitMQ, зміну статусів, оновлення метаданих зі збереженням історії, надання й відкликання спільного доступу, заборону редагування для viewer/commenter, видалення завдання, модуля та плану з очищенням пов'язаних записів і ACL. Виправлено каскадне видалення цілей модулів; після виправлення виконано регресійні та наскрізні перевірки. Окремо перевірено повторну доставку події для наявного виконаного завдання без втрати історії.

За повідомленням Вікторії, виконано ручні та інтеграційні перевірки Auth Service через Swagger UI, Frontend та RabbitMQ. За повідомленням Наталії, у ПЗ №4 пройдено 58/58 тестів API та 13/13 тестів Consumer; пізніше в Kubernetes повідомлено про 58 і 17 успішних перевірок, включно зі спільним доступом. Це окремі запуски, їх не додають до 2374 тестів Study Plan та Frontend.

### 21.1. Повторний запуск перевірок

Frontend (у директорії `frontend`, після `npm ci`):

```cmd
npm run lint
npm run build
npx playwright install chromium
npx playwright test
```

Playwright може створювати тестових користувачів та ресурси; запускати лише в ізольованому середовищі. Для інших портів передбачено `TEST_AUTH_URL`, `TEST_STUDY_PLAN_URL`, `TEST_FRONTEND_URL`, `TEST_FRONTEND_COMMAND`. Набір тестів спільного доступу містить сценарії з імітацією API; він не замінює реальну міжсервісну перевірку.

Модульні тести Study Plan (із кореня проєкту):

```cmd
docker build --target test -t study-plan-tests:pz4 ./study-plan-service
docker run --rm study-plan-tests:pz4 python -m pytest tests --ignore=tests/integration --ignore=tests/test_database.py -q -p no:cacheprovider
```

Інтеграційні тести PostgreSQL та RabbitMQ запускати з окремими тестовими БД і брокером, передаючи відповідні змінні середовища; `RUN_DB_INTEGRATION=1` активує тести БД. Фікстури можуть очищати таблиці: не спрямовувати тести на робочу БД. Попередній скрипт `studyplanner_integration.py` належить до ПЗ №3; перед використанням з ПЗ №4 перевірити сумісність його сценаріїв з асинхронною синхронізацією.

### 21.2. Фінальна перевірка інтегрованої конфігурації

Дата: 15.12.2026. Версію ПЗ №4 опубліковано в `integration/pz4` (`aaa4cf0`).

| Перевірка | Результат |
|---|---:|
| Модульні тести Study Plan | 2001 passed |
| Інтеграційні тести PostgreSQL | 264 passed, 3 skipped |
| Playwright | 109 passed |
| Progress API | 58/58 |
| Progress Consumer | 17/17 |
| Усього успішних автоматизованих перевірок | 2449 |
| Окремі наскрізні сценарії | 4/4 |

Перевірено створення ресурсів, синхронізацію, зміни статусів та історію, ACL, каскадне видалення й очищення дозволів. Усі 12 подій Outbox опубліковано без невдалих спроб; Prometheus — 4/4 UP, Grafana — database=ok. Production build Frontend успішний. Модульний запуск не включав `tests/test_database.py` та `tests/integration` (інтеграційні тести запускалися окремо). Результати попередніх запусків не додаються до фінального підсумку. Відомі обмеження наведено в розділі 16.2.

## 22. Практична робота №5 — розгортання в Kubernetes

### 22.1. Загальна інформація

Практична робота №5 присвячена розгортанню інтегрованого мікросервісного застосунку StudyPlanner у Kubernetes (Docker Desktop). Основою є завершена ПЗ №4 (`integration/pz4`, `aaa4cf0`). Спільна гілка — `integration/pz5`.

Усі компоненти розміщуються в Namespace `studyplanner`. Функціональність попередніх практичних робіт збережено. Мікросервіси взаємодіють через REST API та RabbitMQ; PostgreSQL містить окремі схеми `auth`, `study_plan`, `progress` з окремими службовими користувачами.

### 22.2. Компоненти

| Компонент | Ресурс Kubernetes | Service | Порт |
|---|---|---|---|
| PostgreSQL | StatefulSet | postgres (headless) | 5432 |
| RabbitMQ | StatefulSet | rabbitmq (headless) | 5672, 15672 |
| Auth Service | Deployment | auth-service | 8000 |
| Study Plan Service | Deployment | study-plan-service | 8000 |
| Progress Service | Deployment | progress-service | 8000 |
| Frontend | Deployment | frontend | 80 |
| Prometheus | Deployment | prometheus | 9090 |
| Grafana | Deployment | grafana | 3000 |

Спільні параметри зберігаються у `studyplanner-config`, конфіденційні — у `studyplanner-secret`. Для PostgreSQL, RabbitMQ, Prometheus та Grafana передбачено по одному PVC обсягом 1 GiB. Зовнішні образи інфраструктури зафіксовано за SHA256 digest. Образи застосунку збираються локально з тегом `pz5` та використовують `imagePullPolicy: Never`.

Auth Service забезпечує реєстрацію, JWT, ролі та ACL. Study Plan Service забезпечує управління навчальними ресурсами, міграції, Transactional Outbox і споживання подій. Progress Service обробляє статуси, історію, прогрес, навчальні цілі та події Study Plan. Для мікросервісів налаштовано startup, readiness та liveness probes. React Frontend збирається в багатостадійному Dockerfile і обслуговується Nginx, який здійснює внутрішню DNS-маршрутизацію та передає заголовок Authorization.

### 22.3. Розгортання нового локального середовища

Передумови: Docker Desktop із запущеним Kubernetes, Docker CLI, kubectl, доступ до реєстрів образів, StorageClass за замовчуванням із підтримкою динамічного виділення PVC. Команди нижче призначені для Windows CMD і виконуються з кореня репозиторію у гілці `integration/pz5`. Перевіряйте успіх кожної команди перед наступною.

#### 22.3.1. Перевірка середовища та збирання образів

```cmd
kubectl config use-context docker-desktop
kubectl get nodes
kubectl get storageclass
docker build -t studyplanner/auth-service:pz5 ./auth-service
docker build -t studyplanner/study-plan-service:pz5 ./study-plan-service
docker build -t studyplanner/progress-service:pz5 ./progress-service
docker build -t studyplanner/frontend:pz5 ./frontend
```

Локальні образи повинні бути доступними вузлу Kubernetes. Dockerfile Frontend задає `VITE_RABBITMQ_SYNC_ENABLED=true` за замовчуванням на етапі збирання. Study Plan Deployment задає `RABBITMQ_WORKERS_ENABLED=true`.

#### 22.3.2. Namespace, ConfigMap і Secret

Для **нового** середовища створіть локальний файл конфіденційних параметрів:

```cmd
if not exist k8s\infrastructure\.env.k8s copy k8s\infrastructure\.env.example k8s\infrastructure\.env.k8s
notepad k8s\infrastructure\.env.k8s
```

Замініть усі сім шаблонних значень власними надійними секретами. Не додавайте цей файл до Git. Для наявного середовища використовуйте чинні секрети: заміна Secret не змінює автоматично паролі вже ініціалізованих баз чи брокера.

```cmd
kubectl apply -f k8s/infrastructure/namespace.yaml
kubectl apply -f k8s/infrastructure/configmap.yaml
kubectl create secret generic studyplanner-secret --from-env-file=k8s/infrastructure/.env.k8s -n studyplanner
```

Команда `create secret` призначена для першого розгортання. Якщо Secret уже існує, не створюйте його повторно та не змінюйте паролі без окремої процедури ротації.

#### 22.3.3. Інфраструктура

```cmd
kubectl apply -f k8s/infrastructure/postgres-init.yaml
kubectl apply -f k8s/infrastructure/postgres.yaml
kubectl apply -f k8s/infrastructure/rabbitmq.yaml
kubectl rollout status statefulset/postgres -n studyplanner --timeout=300s
kubectl rollout status statefulset/rabbitmq -n studyplanner --timeout=300s
kubectl apply -f k8s/infrastructure/prometheus-config.yaml
kubectl apply -f k8s/infrastructure/prometheus.yaml
kubectl apply -f k8s/infrastructure/grafana-datasources.yaml
kubectl apply -f k8s/infrastructure/grafana-providers.yaml
kubectl apply -f k8s/infrastructure/grafana-dashboards.yaml
kubectl apply -f k8s/infrastructure/grafana.yaml
```

Скрипти ініціалізації PostgreSQL створюють схеми та службових користувачів при першій ініціалізації порожнього каталогу даних. Не видаляйте PVC для повторного запуску. Prometheus збирає метрики з трьох мікросервісів і власного endpoint; Grafana використовує налаштоване джерело Prometheus та підготовлені dashboards.

#### 22.3.4. Мікросервіси та Frontend

```cmd
kubectl apply -f k8s/auth-service/
kubectl rollout status deployment/auth-service -n studyplanner --timeout=300s
kubectl apply -f k8s/study-plan-service/
kubectl apply -f k8s/progress-service/
kubectl rollout status deployment/study-plan-service -n studyplanner --timeout=300s
kubectl rollout status deployment/progress-service -n studyplanner --timeout=300s
kubectl apply -f k8s/frontend/
kubectl rollout status deployment -n studyplanner --timeout=300s
kubectl get pods,svc,pvc -n studyplanner
```

Очікуваний стан: 8 Pods `1/1 Running`, 8 Services, 4 PVC `Bound`. Якщо перевірка не пройдена, перевірте `kubectl describe pod` і `kubectl logs` відповідного компонента. При повторному збиранні образу з тим самим тегом виконайте `kubectl rollout restart deployment/<name> -n studyplanner` для відповідного Deployment та перевірте rollout.

### 22.4. Доступ до системи

Запустіть кожен port-forward в окремому терміналі (залишайте його відкритим):

```cmd
kubectl port-forward -n studyplanner svc/frontend 8080:80
kubectl port-forward -n studyplanner svc/prometheus 9091:9090
kubectl port-forward -n studyplanner svc/grafana 3001:3000
```

| Інтерфейс | URL |
|---|---|
| StudyPlanner | http://localhost:8080 |
| Prometheus targets | http://localhost:9091/targets |
| Grafana | http://localhost:3001 |
| OpenAPI Auth | http://localhost:8080/api/auth/openapi.json |
| OpenAPI Study Plan | http://localhost:8080/api/study-plan/openapi.json |
| OpenAPI Progress | http://localhost:8080/api/progress/openapi.json |

Nginx видаляє префікси `/api/auth`, `/api/study-plan` та `/api/progress` перед передаванням запиту відповідному Backend. Наприклад, маршрут реєстрації — `/api/auth/api/v1/auth/register`. Облікові записи й навчальні дані нового середовища Kubernetes не переносяться автоматично з Docker Compose.

### 22.5. Перевірка роботи

```cmd
curl -f http://localhost:8080/health
curl -f http://localhost:8080/api/study-plan/consumer-check
curl -f http://localhost:8080/api/study-plan/outbox-check
curl -f http://localhost:8080/api/progress/consumer-check
curl -f "http://localhost:9091/api/v1/query?query=up"
curl -f http://localhost:3001/api/health
kubectl exec -n studyplanner rabbitmq-0 -- rabbitmqctl list_queues name consumers messages_ready messages_unacknowledged
```

Автоматизовані перевірки Progress Service (створюють тестові ресурси; перевірка Consumer навмисно надсилає повторні й некоректні повідомлення):

```cmd
kubectl exec -n studyplanner deployment/progress-service -- python test_progress_api.py
kubectl exec -n studyplanner deployment/progress-service -- python test_events_consumer.py
```

### 22.6. Фактичні результати інтеграції (15.12.2026)

| Перевірка | Результат |
|---|---|
| Docker-образи застосунку | 4/4 зібрано |
| Pods / Services | 8/8 Running (Ready 1/1) / 8 Services |
| PVC | 4/4 Bound |
| Progress API | 58/58 |
| RabbitMQ Events | 17/17 |
| Наскрізні сценарії через Nginx | 4/4 |
| Transactional Outbox | 12/12 опубліковано; 0 pending, 0 failed, 0 failed_attempts |
| Study Plan Consumer | 22 processed, 0 duplicates, 0 rejected, last_error=null |
| Progress Consumer | 22 processed, 1 duplicate, 2 rejected, last_error=null |
| RabbitMQ | 3 черги, по 1 споживачу; 0 ready, 0 unacknowledged |
| Prometheus | 4/4 UP |
| Grafana | database=ok; перевірено підключення Prometheus та dashboard Study Plan |
| Frontend | HTTP 200; реєстрація та маршрутизація API підтверджені |

Чотири наскрізні сценарії виконано окремими локальними тестовими скриптами, адаптованими з ПЗ №4. Вони не входять до відстежуваного коду в цій версії. Перевірено створення ресурсів і синхронізацію завдань, оновлення статусів та історії, розрахунок прогресу (33,33% для одного виконаного завдання з трьох), ACL Viewer/Commenter і відкликання прав, каскадне видалення завдань, модулів, планів, цілей та ACL. Демонстраційний план залишився незмінним. Лічильники duplicate/rejected у Progress не збільшилися під час цих сценаріїв: вони є результатом попередніх навмисних негативних тестів.

Результати 75 перевірок і чотирьох сценаріїв отримано саме в Kubernetes; вони не є повторним підрахунком 2449 перевірок ПЗ №4.

### 22.7. Межі перевірки та безпека

Під час фінальної інтеграції використано раніше розгорнуту інфраструктуру та наявні PVC. Додано Auth і Progress, перебудовано чотири образи застосунку й оновлено Deployments. Повторний запуск усієї інфраструктури на чистому кластері за наведеною інструкцією не проводився. Окремі dashboards Auth і Progress не підтверджено візуально в цьому фінальному тестуванні; їхні метрики доступні Prometheus.

Конфігурація призначена для локального навчального середовища: по одній репліці, локальне сховище, доступ через port-forward, без підтвердженої високої доступності або production-hardening. Відомі обмеження ACL, зазначені в документації ПЗ №4, залишаються актуальними (зокрема довіра до параметра owner_id у службовій перевірці доступу та відсутність повного аудиту авторизації). Перевірка прапорця can_comment не є перевіркою реалізації коментарів.

Не додавайте до Git справжні `.env`, `.env.k8s`, резервні копії БД, персональні дані чи локальні результати тестування. Не видаляйте Namespace або PVC для звичайного оновлення системи.
