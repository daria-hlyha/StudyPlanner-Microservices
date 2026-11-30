
"""
Автоматизовані тести конфігурації Auth Service.

Перевірка параметрів міжсервісної взаємодії,
адреси сервісу та тайм-ауту HTTP-запитів.
"""

import pytest

from pydantic import ValidationError

from config import Settings


# ==========================================================
# 1. ПЕРЕВІРКА КОНФІГУРАЦІЙНИХ ПАРАМЕТРІВ
# ==========================================================

def test_default_auth_settings(test_settings):
    """Перевірка стандартних параметрів Auth Service."""

    assert test_settings.auth_service_url == (
        "http://auth-service:8000"
    )

    assert test_settings.auth_service_timeout == 5.0


def test_auth_settings_from_environment(
    test_settings,
    monkeypatch
):
    """Отримання параметрів зі змінних середовища."""

    monkeypatch.setenv(
        "AUTH_SERVICE_URL",
        "https://auth.example.test"
    )

    monkeypatch.setenv(
        "AUTH_SERVICE_TIMEOUT",
        "10.0"
    )

    settings = Settings()

    assert settings.auth_service_url == (
        "https://auth.example.test"
    )

    assert settings.auth_service_timeout == 10.0


# ==========================================================
# 2. ПЕРЕВІРКА АДРЕСИ AUTH SERVICE
# ==========================================================

@pytest.mark.parametrize(
    "url,expected",
    [
        (
            "http://auth-service:8000",
            "http://auth-service:8000"
        ),
        (
            "http://auth-service:8000/",
            "http://auth-service:8000"
        ),
        (
            "https://auth.example.test",
            "https://auth.example.test"
        ),
        (
            "https://auth.example.test/",
            "https://auth.example.test"
        ),
        (
            "http://127.0.0.1:8000",
            "http://127.0.0.1:8000"
        ),
        (
            "http://[::1]:8000",
            "http://[::1]:8000"
        )
    ]
)
def test_valid_auth_service_url(
    test_settings,
    url,
    expected
):
    """Перевірка допустимих адрес та їх нормалізації."""

    settings = Settings(auth_service_url=url)

    assert settings.auth_service_url == expected


@pytest.mark.parametrize(
    "url",
    [
        "",
        " ",
        "auth-service:8000",
        "ftp://auth-service:8000",
        "http://",
        "http://:8000",
        "http://auth-service:0",
        "http://auth-service:-1",
        "http://auth-service:65536",
        "http://auth-service:abc",
        "http://user:password@auth-service:8000",
        "http://user@auth-service:8000",
        "http://auth-service:8000/api",
        "http://auth-service:8000?parameter=value",
        "http://auth-service:8000#fragment",
        " http://auth-service:8000",
        "http://auth-service:8000 ",
        "http://auth service:8000"
    ]
)
def test_invalid_auth_service_url(
    test_settings,
    url
):
    """Відхилення некоректних адрес Auth Service."""

    with pytest.raises(ValidationError) as error:
        Settings(auth_service_url=url)

    assert any(
        item["loc"] == ("auth_service_url",)
        for item in error.value.errors()
    )


# ==========================================================
# 3. ПЕРЕВІРКА ТАЙМ-АУТУ HTTP-ЗАПИТІВ
# ==========================================================

@pytest.mark.parametrize(
    "timeout",
    [0.1, 1.0, 5.0, 10.0, 30.0]
)
def test_valid_auth_service_timeout(
    test_settings,
    timeout
):
    """Перевірка допустимих значень тайм-ауту."""

    settings = Settings(
        auth_service_timeout=timeout
    )

    assert settings.auth_service_timeout == timeout


@pytest.mark.parametrize(
    "timeout",
    [
        0,
        -1,
        -5.0,
        30.1,
        31.0,
        100,
        "invalid",
        "",
        None,
        float("inf"),
        float("-inf"),
        float("nan")
    ]
)
def test_invalid_auth_service_timeout(
    test_settings,
    timeout
):
    """Відхилення недопустимих значень тайм-ауту."""

    with pytest.raises(ValidationError) as error:
        Settings(auth_service_timeout=timeout)

    assert any(
        item["loc"] == ("auth_service_timeout",)
        for item in error.value.errors()
    )
