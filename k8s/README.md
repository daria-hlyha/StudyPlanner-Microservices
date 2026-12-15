
# StudyPlanner — Kubernetes (ПЗ №5)

## Загальна інформація

У межах практичної роботи №5 виконується
кубернізація мікросервісного застосунку StudyPlanner
за допомогою Kubernetes у Docker Desktop.

Усі компоненти розміщуються в окремому Namespace
`studyplanner`.

## Спільна інфраструктура

Реалізовано Kubernetes-конфігурації для:

- PostgreSQL — зберігання даних;
- RabbitMQ — асинхронний обмін повідомленнями;
- Prometheus — збирання метрик;
- Grafana — візуалізація метрик.

Для розгортання використовуються StatefulSet,
Deployment, Service, ConfigMap, Secret та
PersistentVolumeClaim.

Спільні налаштування зберігаються у ConfigMap,
конфіденційні параметри — у Secret.

Для зовнішніх Docker-образів зафіксовано SHA256 digest.
Постійне зберігання даних забезпечується через PVC.

## Study Plan Service

Реалізовано Deployment та ClusterIP Service.

Забезпечено:

- підключення до PostgreSQL;
- автоматичне виконання міграцій;
- підключення до RabbitMQ;
- роботу RabbitMQ consumer та outbox worker;
- перевірки startupProbe, readinessProbe, livenessProbe;
- збирання та візуалізацію метрик;
- доступність REST API та Swagger UI.

Docker-образ: studyplanner/study-plan-service:pz5

## Frontend

Реалізовано контейнеризацію React-застосунку
за допомогою багатостадійного Dockerfile
з використанням Node.js та Nginx.

Забезпечено:

- розгортання через Deployment та ClusterIP Service;
- маршрутизацію API-запитів до мікросервісів;
- автоматичне визначення DNS-сервера;
- підтримку React Router;
- перевірку працездатності через /health.

Docker-образ: studyplanner/frontend:pz5

## Мережеві налаштування

| Компонент | Service | Порт |
|---|---|---:|
| PostgreSQL | postgres | 5432 |
| RabbitMQ | rabbitmq | 5672, 15672 |
| Auth Service | auth-service | 8000 |
| Study Plan Service | study-plan-service | 8000 |
| Progress Service | progress-service | 8000 |
| Prometheus | prometheus | 9090 |
| Grafana | grafana | 3000 |
| Frontend | frontend | 80 |

## Конфіденційні параметри

Файл infrastructure/.env.example містить шаблон
необхідних конфіденційних параметрів.

Файл infrastructure/.env.k8s створюється локально
та не додається до Git.

## Результати тестування

Підтверджено:

- успішне розгортання шести компонентів;
- готовність усіх шести Pod (1/1 Running);
- підключення чотирьох PVC (Bound);
- працездатність Study Plan Service;
- підключення до PostgreSQL та RabbitMQ;
- збирання метрик через Prometheus;
- відображення метрик у Grafana;
- доступність Frontend;
- маршрутизацію API через Nginx;
- автоматичне визначення DNS;
- успішне проходження шести HTTP-перевірок;
- доступність Docker-образів за зафіксованими digest.

## Поточний стан

- Спільна інфраструктура — реалізовано.
- Study Plan Service — реалізовано та перевірено.
- Frontend — реалізовано та перевірено.
- Auth Service — очікується інтеграція.
- Progress Service — очікується інтеграція.

Повна інструкція розгортання, комплексне тестування
та остаточні результати будуть додані після завершення
робіт усіх учасників команди.

Повторне розгортання інфраструктури із зафіксованими
digest також перевірятиметься під час інтеграції.
