
"""
Автоматизовані тести спільних залежностей
Study Plan Service.
"""

from time import time
from uuid import UUID, uuid4

import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from jose import jwt

from config import get_settings

from dependencies import (
    CurrentUserId,
    Pagination,
    get_current_user_id
)

from exceptions import register_exception_handlers


# ==========================================================
# 1. ПІДГОТОВКА ТЕСТОВОГО ЗАСТОСУНКУ
# ==========================================================

@pytest.fixture
def application():
    """Створення ізольованого тестового застосунку."""

    app = FastAPI()

    register_exception_handlers(app)

    @app.get("/test-pagination")
    def test_pagination(pagination: Pagination):

        return {
            "limit": pagination.limit,
            "offset": pagination.offset
        }

    @app.get("/test-user")
    def test_user(user_id: CurrentUserId):

        return {
            "user_id": str(user_id)
        }

    return app


@pytest.fixture
def client(application, test_settings):
    """Створення HTTP-клієнта з ізольованою конфігурацією."""

    with TestClient(application) as test_client:
        yield test_client


# ==========================================================
# 2. ПЕРЕВІРКА ПАГІНАЦІЇ
# ==========================================================

def test_default_pagination(client):
    """Перевірка стандартних параметрів."""

    response = client.get("/test-pagination")

    assert response.status_code == 200

    assert response.json() == {
        "limit": 50,
        "offset": 0
    }


@pytest.mark.parametrize(
    "limit,offset",
    [
        (1, 0),
        (20, 40),
        (50, 100),
        (100, 0)
    ]
)
def test_valid_pagination(client, limit, offset):
    """Перевірка допустимих параметрів."""

    response = client.get(
        "/test-pagination",
        params={
            "limit": limit,
            "offset": offset
        }
    )

    assert response.status_code == 200

    assert response.json() == {
        "limit": limit,
        "offset": offset
    }


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": -1},
        {"limit": 101},
        {"limit": "invalid"},
        {"offset": -1},
        {"offset": "invalid"}
    ]
)
def test_invalid_pagination(client, params):
    """Перевірка відхилення некоректних параметрів."""

    response = client.get(
        "/test-pagination",
        params=params
    )

    assert response.status_code == 422

    assert isinstance(
        response.json()["detail"],
        list
    )



# ==========================================================
# 3. ПЕРЕВІРКА АВТЕНТИФІКАЦІЇ
# ==========================================================

@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Basic test"},
        {"Authorization": "Bearer"}
    ]
)
def test_missing_bearer_token(client, headers):
    """Перевірка відсутнього або некоректного Bearer-токена."""

    response = client.get(
        "/test-user",
        headers=headers
    )

    assert response.status_code == 401

    assert response.json() == {
        "detail": "Authentication required"
    }

    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_unverified_token_rejected(client):
    """Некоректний JWT не надає доступу."""

    response = client.get(
        "/test-user",
        headers={
            "Authorization": "Bearer unverified-test-token"
        }
    )

    assert response.status_code == 401

    assert response.json() == {
        "detail": "Authentication required"
    }

    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_missing_jwt_configuration(client, monkeypatch):
    """Відсутність секретного ключа не відкриває доступ."""

    monkeypatch.delenv(
        "JWT_SECRET_KEY",
        raising=False
    )

    get_settings.cache_clear()

    response = client.get(
        "/test-user",
        headers={
            "Authorization": "Bearer unverified-test-token"
        }
    )

    assert response.status_code == 503

    assert response.json() == {
        "detail": "Authentication service unavailable"
    }


@pytest.fixture
def access_token(test_settings, test_user_id):
    """Створення JWT виключно для автоматизованого тестування."""

    issued_at = int(time())

    claims = {
        "sub": str(test_user_id),
        "iss": test_settings.jwt_issuer,
        "aud": test_settings.jwt_audience,
        "iat": issued_at,
        "exp": issued_at + 3600,
        "jti": str(uuid4()),
        "token_type": "access"
    }

    return jwt.encode(
        claims,
        test_settings.jwt_secret_key.get_secret_value(),
        algorithm=test_settings.jwt_algorithm
    )


@pytest.mark.parametrize(
    "scheme",
    ["Bearer", "bearer", "BEARER"]
)
def test_valid_access_token(
    client,
    access_token,
    test_user_id,
    scheme
):
    """Отримання UUID після успішної перевірки JWT."""

    response = client.get(
        "/test-user",
        headers={
            "Authorization": f"{scheme} {access_token}"
        }
    )

    assert response.status_code == 200

    assert response.json() == {
        "user_id": str(test_user_id)
    }


def test_token_with_invalid_signature(
    client,
    test_settings,
    test_user_id
):
    """JWT з некоректним підписом відхиляється."""

    issued_at = int(time())

    claims = {
        "sub": str(test_user_id),
        "iss": test_settings.jwt_issuer,
        "aud": test_settings.jwt_audience,
        "iat": issued_at,
        "exp": issued_at + 3600,
        "jti": str(uuid4()),
        "token_type": "access"
    }

    # Окремий синтетичний ключ для негативного тесту
    token = jwt.encode(
        claims,
        "different-test-key-not-for-production",
        algorithm="HS256"
    )

    response = client.get(
        "/test-user",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    assert response.status_code == 401

    assert response.json() == {
        "detail": "Authentication required"
    }

    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_expired_access_token(
    client,
    test_settings,
    test_user_id
):
    """Прострочений JWT не надає доступу."""

    current_time = int(time())

    claims = {
        "sub": str(test_user_id),
        "iss": test_settings.jwt_issuer,
        "aud": test_settings.jwt_audience,
        "iat": current_time - 3600,
        "exp": current_time - 1,
        "jti": str(uuid4()),
        "token_type": "access"
    }

    token = jwt.encode(
        claims,
        test_settings.jwt_secret_key.get_secret_value(),
        algorithm=test_settings.jwt_algorithm
    )

    response = client.get(
        "/test-user",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    assert response.status_code == 401

    assert response.json() == {
        "detail": "Authentication required"
    }

    assert response.headers["WWW-Authenticate"] == "Bearer"



# ==========================================================
# 4. ПЕРЕВІРКА ВПРОВАДЖЕННЯ ЗАЛЕЖНОСТЕЙ
# ==========================================================

def test_current_user_dependency(application):
    """Перевірка отримання UUID через тестову залежність."""

    user_id = UUID(
        "11111111-1111-4111-8111-111111111111"
    )

    # Підміна автентифікації лише в тестовому застосунку
    application.dependency_overrides[
        get_current_user_id
    ] = lambda: user_id

    try:

        with TestClient(application) as client:

            response = client.get("/test-user")

        assert response.status_code == 200

        assert response.json() == {
            "user_id": str(user_id)
        }

    finally:

        application.dependency_overrides.clear()
