
"""
Основний FastAPI-застосунок Study Plan Service.

Модуль забезпечує створення та налаштування застосунку,
управління життєвим циклом, реєстрацію REST API,
обробку винятків та моніторинг.
"""

import logging

from contextlib import asynccontextmanager

from fastapi import FastAPI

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

    logger.info(
        "%s started",
        application.title
    )

    try:

        yield

    finally:

        logger.info(
            "%s stopped",
            application.title
        )


# ==========================================================
# 2. СЛУЖБОВІ МАРШРУТИ REST API
# ==========================================================

def home():
    """Перевірка доступності Study Plan Service."""

    return {
        "message": "Study Plan Service is running"
    }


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


# ==========================================================
# 3. СТВОРЕННЯ FASTAPI-ЗАСТОСУНКУ
# ==========================================================

def create_app() -> FastAPI:
    """Створення та налаштування FastAPI-застосунку."""

    # Отримання та перевірка централізованої конфігурації
    settings = get_settings()

    # Створення FastAPI-застосунку
    application = FastAPI(
        title=settings.app_name,
        lifespan=lifespan
    )

    # Реєстрація централізованих обробників винятків
    register_exception_handlers(application)

    # Документування службових помилок HTTP 503
    unavailable_response = {
        503: {
            "model": ErrorResponse,
            "description": "Service unavailable"
        }
    }

    # Реєстрація службових маршрутів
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

    
    # Реєстрація предметних маршрутизаторів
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
