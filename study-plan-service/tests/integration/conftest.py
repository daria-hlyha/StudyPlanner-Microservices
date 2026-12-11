
"""
Спільна основа інтеграційного тестування Study Plan Service.

Тести використовують окремий контейнер PostgreSQL
та реальну предметну схему study_plan.
"""

import os

import pytest

from config import get_settings
from database import get_connection


# ==========================================================
# 1. ПАРАМЕТРИ ІЗОЛЬОВАНОГО СЕРЕДОВИЩА
# ==========================================================

TEST_DB_HOST = "study-plan-integration-db"

TEST_DB_NAME = "studyplanner"

TEST_DB_USER = "study_plan_user"

TEST_DB_SCHEMA = "study_plan"


# ==========================================================
# 2. ОЧИЩЕННЯ ПРЕДМЕТНИХ ТАБЛИЦЬ
# ==========================================================

TRUNCATE_QUERY = """
    TRUNCATE TABLE
        study_plan.event_outbox,
        study_plan.processed_events,
        study_plan.duration_settings,
        study_plan.important_events,
        study_plan.study_sessions,
        study_plan.scheduled_classes,
        study_plan.study_tasks,
        study_plan.study_modules,
        study_plan.subject_class_types,
        study_plan.study_plan_subjects,
        study_plan.study_plans,
        study_plan.subjects
"""


# ==========================================================
# 3. ПЕРЕВІРКА ТЕСТОВОЇ КОНФІГУРАЦІЇ
# ==========================================================

@pytest.fixture
def test_settings():
    """Використання реальної конфігурації тестової PostgreSQL."""

    # Інтеграційні тести запускаються лише явно
    if os.getenv("RUN_DB_INTEGRATION") != "1":

        pytest.skip(
            "Database integration testing is disabled"
        )

    get_settings.cache_clear()

    try:

        settings = get_settings()

        # Захист від використання звичайної робочої конфігурації
        if (
            settings.db_host != TEST_DB_HOST
            or settings.db_name != TEST_DB_NAME
            or settings.db_user != TEST_DB_USER
            or settings.db_port != 5432
        ):

            pytest.fail(
                "Invalid integration database configuration"
            )

        yield settings

    finally:

        get_settings.cache_clear()


# ==========================================================
# 4. ПЕРЕВІРКА ПІДКЛЮЧЕННЯ
# ==========================================================

def verify_database(connection):
    """Перевірка ідентичності тестової бази даних."""

    with connection.cursor() as cursor:

        cursor.execute("""
            SELECT
                current_database(),
                current_user,
                current_schema()
        """)

        identity = cursor.fetchone()

    expected = (
        TEST_DB_NAME,
        TEST_DB_USER,
        TEST_DB_SCHEMA
    )

    if identity != expected:

        raise RuntimeError(
            "Unexpected integration database identity"
        )


# ==========================================================
# 5. ОЧИЩЕННЯ ТЕСТОВИХ ДАНИХ
# ==========================================================

def clear_database():
    """Очищення лише предметних таблиць тестової БД."""

    with get_connection() as connection:

        # Перевірка виконується перед очищенням
        verify_database(connection)

        with connection.cursor() as cursor:

            cursor.execute(TRUNCATE_QUERY)


# ==========================================================
# 6. ІЗОЛЯЦІЯ ТЕСТОВИХ СЦЕНАРІЇВ
# ==========================================================

@pytest.fixture(autouse=True)
def clean_database(test_settings):
    """Підготовка порожньої БД для кожного тесту."""

    # Очищення залишкових даних перед тестом
    clear_database()

    try:

        yield

    finally:

        # Видалення тестових записів після завершення
        clear_database()


# ==========================================================
# 7. ІМІТАЦІЯ ЗОВНІШНЬОГО ACL SERVICE
# ==========================================================

@pytest.fixture(autouse=True)
def mock_acl_service(monkeypatch, test_settings):
    """
    Імітація відповіді Auth Service для інтеграційних
    тестів Study Plan Service.

    За замовчуванням користувачі не мають
    дозволів на чужі навчальні плани.
    """

    from unittest.mock import Mock

    mock_shared_access = Mock(return_value=[])

    monkeypatch.setattr(
        "services.plan_access.list_shared_plan_access",
        mock_shared_access
    )

    return mock_shared_access
