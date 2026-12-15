"""
Спільна основа автоматизованого тестування
Study Plan Service.

Модуль містить повторно використовувані fixtures
для конфігурації, FastAPI-застосунку,
HTTP-клієнтів та тестових користувачів.
"""

import os

from unittest.mock import patch
from uuid import UUID

import pytest

from fastapi.testclient import TestClient

from config import Settings, get_settings
from dependencies import get_current_user_id

from contextlib import ExitStack

# ==========================================================
# 1. ТЕСТОВА КОНФІГУРАЦІЯ
# ==========================================================

@pytest.fixture
def test_settings(monkeypatch):
    """Підготовка ізольованої конфігурації."""

    # Видалення наявних конфігураційних змінних
    field_names = {
        name.upper()
        for name in Settings.model_fields
    }

    for name in list(os.environ):

        if name.upper() in field_names:
            monkeypatch.delenv(name)

    # Встановлення синтетичних тестових параметрів
    values = {
        "DB_HOST": "test-postgres",
        "DB_PORT": "5432",
        "DB_NAME": "test_database",
        "DB_USER": "test_user",
        "DB_PASSWORD": "test_db_password",
        "RABBITMQ_USER": "test_user",
        "RABBITMQ_PASSWORD": "test_rabbitmq_password",

        # Параметри тестової JWT-автентифікації
        "JWT_SECRET_KEY": "test-only-jwt-secret-key-not-for-production",
        "JWT_ALGORITHM": "HS256",
        "JWT_ISSUER": "studyplanner-auth",
        "JWT_AUDIENCE": "studyplanner-api",
        "JWT_ACCESS_TOKEN_EXPIRE_MINUTES": "60"
    }

    for name, value in values.items():
        monkeypatch.setenv(name, value)

    get_settings.cache_clear()

    try:

        yield get_settings()

    finally:

        get_settings.cache_clear()


# ==========================================================
# 2. ТЕСТОВІ КОРИСТУВАЧІ
# ==========================================================

@pytest.fixture
def test_user_id():
    """Ідентифікатор першого тестового користувача."""

    return UUID(
        "11111111-1111-4111-8111-111111111111"
    )


@pytest.fixture
def other_user_id():
    """Ідентифікатор другого тестового користувача."""

    return UUID(
        "22222222-2222-4222-8222-222222222222"
    )


# ==========================================================
# 3. ТЕСТОВИЙ FASTAPI-ЗАСТОСУНОК
# ==========================================================

@pytest.fixture
def test_app(test_settings):
    """Створення ізольованого FastAPI-застосунку."""

    # Запобігання зміні налаштувань журналювання pytest
    with patch("logging_config.dictConfig"):

        from main import create_app

    application = create_app()

    try:

        yield application

    finally:

        application.dependency_overrides.clear()


# ==========================================================
# 4. ТЕСТОВІ HTTP-КЛІЄНТИ
# ==========================================================

@pytest.fixture
def api_client(test_app):
    """HTTP-клієнт без підміни автентифікації."""

    with TestClient(test_app) as client:

        yield client


@pytest.fixture
def authenticated_client(
    test_app,
    test_user_id
):
    """HTTP-клієнт першого тестового користувача."""

    test_app.dependency_overrides[
        get_current_user_id
    ] = lambda: test_user_id

    try:

        with TestClient(test_app, headers={"Authorization": "Bearer test-token"}) as client:

            yield client

    finally:

        test_app.dependency_overrides.pop(
            get_current_user_id,
            None
        )


@pytest.fixture
def other_user_client(
    test_app,
    other_user_id
):
    """HTTP-клієнт другого тестового користувача."""

    test_app.dependency_overrides[
        get_current_user_id
    ] = lambda: other_user_id

    try:

        with TestClient(test_app, headers={"Authorization": "Bearer test-token"}) as client:

            yield client

    finally:

        test_app.dependency_overrides.pop(
            get_current_user_id,
            None
        )


# ==========================================================
# 5. ФАБРИКА НЕЗАЛЕЖНИХ ТЕСТОВИХ HTTP-КЛІЄНТІВ
# ==========================================================

@pytest.fixture
def client_factory(test_settings):
    """Створення незалежних HTTP-клієнтів для різних користувачів."""

    with patch("logging_config.dictConfig"):

        from main import create_app

    with ExitStack() as stack:

        def create_client(user_id: UUID | None = None):

            # Кожен клієнт отримує окремий застосунок
            application = create_app()

            # Підміна автентифікації лише в тестовому середовищі
            if user_id is not None:

                application.dependency_overrides[
                    get_current_user_id
                ] = lambda: user_id

            # Очищення підмін після завершення тесту
            stack.callback(
                application.dependency_overrides.clear
            )

            return stack.enter_context(
                TestClient(application, headers={"Authorization": "Bearer test-token"} if user_id is not None else {})
            )

        yield create_client
# ==========================================================
# 6. ІМІТАЦІЯ ВЗАЄМОДІЇ З AUTH SERVICE
# ==========================================================

@pytest.fixture
def mock_auth_service(monkeypatch):
    """Імітація успішної перевірки JWT через Auth Service."""

    from unittest.mock import Mock

    mock_verify = Mock(return_value=None)

    monkeypatch.setattr(
        "dependencies.verify_token_with_auth_service",
        mock_verify
    )

    return mock_verify
