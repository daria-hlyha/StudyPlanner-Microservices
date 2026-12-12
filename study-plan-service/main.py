
"""
Основний FastAPI-застосунок Study Plan Service.

Модуль забезпечує створення та налаштування застосунку,
управління життєвим циклом, реєстрацію REST API,
обробку винятків та моніторинг.
"""

import logging

from contextlib import asynccontextmanager
from asyncio import to_thread

from fastapi import FastAPI, Request

from prometheus_client import (
    CollectorRegistry,
    ProcessCollector,
    PlatformCollector,
    GCCollector
)

from prometheus_fastapi_instrumentator import Instrumentator

from config import get_settings
from database import get_connection
from rabbitmq import get_rabbitmq_connection

from consumer import EventConsumer
from outbox_worker import OutboxWorker

from repositories import event_outbox as outbox_repository

from exceptions import (
    ServiceUnavailableError,
    register_exception_handlers
)

from logging_config import configure_logging
from schemas.common import ErrorResponse

from routers.dictionaries import router as dictionaries_router
from routers.subjects import router as subjects_router
from routers.plans import router as plans_router
from routers.plan_subjects import router as plan_subjects_router
from routers.subject_class_types import router as subject_class_types_router
from routers.modules import router as modules_router
from routers.tasks import router as tasks_router
from routers.classes import router as classes_router
from routers.sessions import router as sessions_router
from routers.events import router as events_router
from routers.calendar import router as calendar_router
from routers.duration_settings import router as duration_settings_router


logger = logging.getLogger(__name__)


# ==========================================================
# 1. ЖИТТЄВИЙ ЦИКЛ ЗАСТОСУНКУ
# ==========================================================

@asynccontextmanager
async def lifespan(application: FastAPI):

    """Управління запуском та завершенням роботи застосунку."""

    settings = get_settings()

    # Початковий стан фонових компонентів
    application.state.outbox_worker = None

    application.state.event_consumer = None

    logger.info(
        "%s started",
        application.title
    )

    try:

        # Запуск RabbitMQ лише за відповідного налаштування
        if settings.rabbitmq_workers_enabled:

            consumer = EventConsumer()

            consumer.start()

            application.state.event_consumer = consumer

            worker = OutboxWorker()

            worker.start()

            application.state.outbox_worker = worker

            logger.info(
                "RabbitMQ background workers enabled"
            )

        else:

            logger.info(
                "RabbitMQ background workers disabled"
            )

        yield

    finally:

        # Спочатку зупиняємо публікацію нових повідомлень
        worker = application.state.outbox_worker

        if worker is not None:

            await to_thread(worker.stop)

        # Потім зупиняємо отримання повідомлень
        consumer = application.state.event_consumer

        if consumer is not None:

            await to_thread(consumer.stop)

        logger.info(
            "%s stopped",
            application.title
        )


# ==========================================================
# 2. СЛУЖБОВІ МАРШРУТИ REST API
# ==========================================================

# ----------------------------------------------------------
# 2.1. Перевірка доступності мікросервісу
# ----------------------------------------------------------

def home():

    """Перевірка доступності Study Plan Service."""

    return {
        "message": "Study Plan Service is running"
    }


# ----------------------------------------------------------
# 2.2. Перевірка підключення до PostgreSQL
# ----------------------------------------------------------

def check_database():

    """Перевірка підключення до PostgreSQL."""

    try:

        with get_connection() as connection:

            with connection.cursor() as cursor:

                cursor.execute(
                    "SELECT current_user, "
                    "current_database(), current_schema()"
                )

                result = cursor.fetchone()

        return {
            "status": "connected",
            "user": result[0],
            "database": result[1],
            "current_schema": result[2]
        }

    except Exception as exc:

        logger.warning(
            "Database connection check failed: %s",
            type(exc).__name__
        )

        raise ServiceUnavailableError(
            "Database connection error"
        ) from None


# ----------------------------------------------------------
# 2.3. Перевірка підключення до RabbitMQ
# ----------------------------------------------------------

def check_rabbitmq():

    """Перевірка підключення до RabbitMQ."""

    try:

        connection = get_rabbitmq_connection()

        connection.close()

        return {
            "status": "connected"
        }

    except Exception as exc:

        logger.warning(
            "RabbitMQ connection check failed: %s",
            type(exc).__name__
        )

        raise ServiceUnavailableError(
            "RabbitMQ connection error"
        ) from None


# ----------------------------------------------------------
# 2.4. Перевірка стану Consumer
# ----------------------------------------------------------

def check_consumer(request: Request):

    """Отримання поточного стану Consumer."""

    consumer = getattr(
        request.app.state,
        "event_consumer",
        None
    )

    if consumer is None:

        return {
            "enabled": False,

            "running": False,

            "connected": False,

            "processed": 0,

            "duplicates": 0,

            "rejected": 0,

            "last_error": None
        }

    return {
        "enabled": True,

        "running": consumer.is_running,

        **consumer.get_state()
    }


# ----------------------------------------------------------
# 2.5. Перевірка стану Transactional Outbox
# ----------------------------------------------------------

def check_outbox(request: Request):

    """Отримання стану публікації вихідних подій."""

    worker = getattr(
        request.app.state,
        "outbox_worker",
        None
    )

    try:

        with get_connection() as connection:

            statistics = (
                outbox_repository.get_outbox_statistics(
                    connection
                )
            )

        return {
            "enabled": worker is not None,

            "running": (
                worker.is_running
                if worker is not None
                else False
            ),

            **statistics
        }

    except Exception as error:

        logger.warning(
            "Outbox statistics check failed: %s",
            type(error).__name__
        )

        raise ServiceUnavailableError(
            "Outbox statistics unavailable"
        ) from None


# ==========================================================
# 3. СТВОРЕННЯ FASTAPI-ЗАСТОСУНКУ
# ==========================================================

def create_app() -> FastAPI:

    """Створення та налаштування FastAPI-застосунку."""

    # ------------------------------------------------------
    # 3.1. Отримання конфігурації та створення застосунку
    # ------------------------------------------------------

    settings = get_settings()

    application = FastAPI(
        title=settings.app_name,
        lifespan=lifespan
    )

    # ------------------------------------------------------
    # 3.2. Реєстрація обробників винятків
    # ------------------------------------------------------

    register_exception_handlers(application)

    unavailable_response = {
        503: {
            "model": ErrorResponse,
            "description": "Service unavailable"
        }
    }

    # ------------------------------------------------------
    # 3.3. Реєстрація службових маршрутів
    # ------------------------------------------------------

    application.get(
        "/",
        tags=["Infrastructure"]
    )(home)

    application.get(
        "/db-check",
        tags=["Infrastructure"],
        responses=unavailable_response
    )(check_database)

    application.get(
        "/rabbitmq-check",
        tags=["Infrastructure"],
        responses=unavailable_response
    )(check_rabbitmq)

    application.get(
        "/consumer-check",
        tags=["Infrastructure"]
    )(check_consumer)

    application.get(
        "/outbox-check",
        tags=["Infrastructure"],
        responses=unavailable_response
    )(check_outbox)

    # ------------------------------------------------------
    # 3.4. Реєстрація предметних маршрутизаторів
    # ------------------------------------------------------

    application.include_router(dictionaries_router)
    application.include_router(subjects_router)
    application.include_router(plans_router)
    application.include_router(plan_subjects_router)
    application.include_router(subject_class_types_router)
    application.include_router(modules_router)
    application.include_router(tasks_router)
    application.include_router(classes_router)
    application.include_router(sessions_router)
    application.include_router(events_router)
    application.include_router(calendar_router)
    application.include_router(duration_settings_router)

    # ------------------------------------------------------
    # 3.5. Налаштування моніторингу Prometheus
    # ------------------------------------------------------

    # Створення окремого реєстру метрик для застосунку
    registry = CollectorRegistry(auto_describe=True)

    # Реєстрація стандартних системних метрик
    ProcessCollector(registry=registry)
    PlatformCollector(registry=registry)
    GCCollector(registry=registry)

    # Підключення моніторингу Prometheus
    Instrumentator(
        registry=registry
    ).instrument(application).expose(application)

    return application


# ==========================================================
# 4. ІНІЦІАЛІЗАЦІЯ ЗАСТОСУНКУ
# ==========================================================

configure_logging()

app = create_app()
