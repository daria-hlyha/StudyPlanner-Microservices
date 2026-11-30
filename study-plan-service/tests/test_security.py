
"""
Автоматизовані тести механізму JWT-автентифікації
Study Plan Service.

Тести використовують синтетичні токени та тестову
конфігурацію без підключення до зовнішніх сервісів.
"""

from time import time
from uuid import UUID, uuid4

import pytest
from jose import jwt

from exceptions import (
    UnauthorizedError,
    ServiceUnavailableError
)

from security import (
    validate_uuid,
    validate_token_time,
    verify_access_token
)


# ==========================================================
# 1. ПІДГОТОВКА ТЕСТОВИХ ДАНИХ
# ==========================================================

@pytest.fixture
def valid_claims(test_settings, test_user_id):
    """Створення коректного набору полів JWT."""

    issued_at = int(time())

    return {
        "sub": str(test_user_id),
        "iss": test_settings.jwt_issuer,
        "aud": test_settings.jwt_audience,
        "iat": issued_at,
        "exp": issued_at + 3600,
        "jti": str(uuid4()),
        "token_type": "access"
    }


@pytest.fixture
def token_factory(test_settings, valid_claims):
    """Фабрика JWT для позитивних і негативних тестів."""

    def create_token(claims=None, key=None, algorithm="HS256"):

        if claims is None:
            claims = valid_claims.copy()

        if key is None:
            key = test_settings.jwt_secret_key.get_secret_value()

        return jwt.encode(
            claims,
            key,
            algorithm=algorithm
        )

    return create_token


# ==========================================================
# 2. ПЕРЕВІРКА КОРЕКТНИХ ТОКЕНІВ
# ==========================================================

def test_valid_access_token(
    test_settings,
    test_user_id,
    token_factory
):
    """Коректний JWT повертає UUID користувача."""

    token = token_factory()

    result = verify_access_token(token, test_settings)

    assert result == test_user_id
    assert isinstance(result, UUID)


def test_valid_token_with_nbf(
    test_settings,
    test_user_id,
    valid_claims,
    token_factory
):
    """Коректне необов'язкове поле nbf."""

    valid_claims["nbf"] = valid_claims["iat"]

    token = token_factory(valid_claims)

    assert verify_access_token(
        token,
        test_settings
    ) == test_user_id


def test_valid_token_with_additional_claim(
    test_settings,
    test_user_id,
    valid_claims,
    token_factory
):
    """Додаткові поля не змінюють ідентифікацію."""

    valid_claims["custom_claim"] = "test-value"

    token = token_factory(valid_claims)

    assert verify_access_token(
        token,
        test_settings
    ) == test_user_id


# ==========================================================
# 3. ПЕРЕВІРКА КОНФІГУРАЦІЇ
# ==========================================================

def test_missing_secret_key(test_settings, token_factory):
    """Відсутність ключа призводить до закриття доступу."""

    settings = test_settings.model_copy(
        update={"jwt_secret_key": None}
    )

    token = token_factory()

    with pytest.raises(ServiceUnavailableError):
        verify_access_token(token, settings)


# ==========================================================
# 4. ПЕРЕВІРКА ФОРМАТУ ТОКЕНА
# ==========================================================

@pytest.mark.parametrize(
    "token",
    [
        None,
        "",
        " ",
        "invalid-token",
        "invalid.token",
        "invalid.token.signature",
        "a.b.c",
        123
    ]
)
def test_invalid_token_format(test_settings, token):
    """Некоректний формат JWT відхиляється."""

    with pytest.raises(UnauthorizedError):
        verify_access_token(token, test_settings)


# ==========================================================
# 5. ПЕРЕВІРКА ПІДПИСУ ТА АЛГОРИТМУ
# ==========================================================

def test_invalid_signature(test_settings, token_factory):
    """JWT, підписаний іншим ключем, відхиляється."""

    token = token_factory(
        key="different-test-key-not-for-production"
    )

    with pytest.raises(UnauthorizedError):
        verify_access_token(token, test_settings)


@pytest.mark.parametrize(
    "algorithm",
    ["HS384", "HS512"]
)
def test_unsupported_algorithm(
    test_settings,
    token_factory,
    algorithm
):
    """Алгоритми поза контрактом JWT відхиляються."""

    token = token_factory(algorithm=algorithm)

    with pytest.raises(UnauthorizedError):
        verify_access_token(token, test_settings)


# ==========================================================
# 6. ПЕРЕВІРКА ОБОВ'ЯЗКОВИХ ПОЛІВ
# ==========================================================

@pytest.mark.parametrize(
    "claim",
    [
        "sub",
        "iss",
        "aud",
        "iat",
        "exp",
        "jti",
        "token_type"
    ]
)
def test_missing_required_claim(
    test_settings,
    valid_claims,
    token_factory,
    claim
):
    """Відсутність обов'язкового поля JWT."""

    valid_claims.pop(claim)

    token = token_factory(valid_claims)

    with pytest.raises(UnauthorizedError):
        verify_access_token(token, test_settings)


# ==========================================================
# 7. ПЕРЕВІРКА ВИДАВЦЯ, АУДИТОРІЇ ТА ТИПУ
# ==========================================================

@pytest.mark.parametrize(
    "claim,value",
    [
        ("iss", "unknown-auth"),
        ("iss", ""),
        ("iss", None),
        ("aud", "unknown-api"),
        ("aud", ""),
        ("aud", None),
        ("aud", ["studyplanner-api"]),
        ("token_type", "refresh"),
        ("token_type", "ACCESS"),
        ("token_type", ""),
        ("token_type", None),
        ("token_type", 123)
    ]
)
def test_invalid_token_claim(
    test_settings,
    valid_claims,
    token_factory,
    claim,
    value
):
    """Поля JWT повинні відповідати контракту."""

    valid_claims[claim] = value

    token = token_factory(valid_claims)

    with pytest.raises(UnauthorizedError):
        verify_access_token(token, test_settings)


# ==========================================================
# 8. ПЕРЕВІРКА ІДЕНТИФІКАТОРІВ UUID
# ==========================================================

def test_valid_uuid(test_user_id):
    """Коректний UUID v4 успішно перевіряється."""

    result = validate_uuid(str(test_user_id))

    assert result == test_user_id
    assert isinstance(result, UUID)


@pytest.mark.parametrize(
    "value",
    [
        None,
        123,
        True,
        "",
        "invalid-uuid",
        "00000000-0000-0000-0000-000000000000",
        "550e8400-e29b-11d4-a716-446655440000",
        "550E8400-E29B-41D4-A716-446655440000",
        "550e8400e29b41d4a716446655440000"
    ]
)
def test_invalid_uuid(value):
    """Некоректне представлення UUID відхиляється."""

    with pytest.raises(UnauthorizedError):
        validate_uuid(value)


@pytest.mark.parametrize("claim", ["sub", "jti"])
@pytest.mark.parametrize(
    "value",
    [
        None,
        123,
        "invalid-uuid",
        "00000000-0000-0000-0000-000000000000",
        "550e8400-e29b-11d4-a716-446655440000"
    ]
)
def test_invalid_uuid_claim(
    test_settings,
    valid_claims,
    token_factory,
    claim,
    value
):
    """UUID користувача та токена повинні бути коректними."""

    valid_claims[claim] = value

    token = token_factory(valid_claims)

    with pytest.raises(UnauthorizedError):
        verify_access_token(token, test_settings)


# ==========================================================
# 9. ПЕРЕВІРКА ЧАСОВИХ ПАРАМЕТРІВ
# ==========================================================

def test_valid_token_time(test_settings, valid_claims):
    """Коректні часові параметри приймаються."""

    assert validate_token_time(
        valid_claims,
        test_settings
    ) is None


@pytest.mark.parametrize("claim", ["iat", "exp", "nbf"])
@pytest.mark.parametrize(
    "value",
    [
        None,
        True,
        False,
        "invalid",
        "1795860000",
        1795860000.5,
        -1
    ]
)
def test_invalid_time_claim_type(
    test_settings,
    valid_claims,
    claim,
    value
):
    """Часові поля повинні бути невід'ємними цілими числами."""

    valid_claims[claim] = value

    with pytest.raises(UnauthorizedError):
        validate_token_time(valid_claims, test_settings)


def test_expired_token(
    test_settings,
    valid_claims,
    token_factory
):
    """Прострочений токен відхиляється."""

    current_time = int(time())

    valid_claims["iat"] = current_time - 3600
    valid_claims["exp"] = current_time - 1

    token = token_factory(valid_claims)

    with pytest.raises(UnauthorizedError):
        verify_access_token(token, test_settings)


def test_future_issued_at(
    test_settings,
    valid_claims,
    token_factory
):
    """Токен не може бути виданий у майбутньому."""

    current_time = int(time())

    valid_claims["iat"] = current_time + 60
    valid_claims["exp"] = current_time + 3600

    token = token_factory(valid_claims)

    with pytest.raises(UnauthorizedError):
        verify_access_token(token, test_settings)


@pytest.mark.parametrize("difference", [0, -1])
def test_invalid_expiration_order(
    test_settings,
    valid_claims,
    difference
):
    """Час завершення повинен перевищувати час видачі."""

    valid_claims["iat"] = int(time()) - 60
    valid_claims["exp"] = valid_claims["iat"] + difference

    with pytest.raises(UnauthorizedError):
        validate_token_time(valid_claims, test_settings)


def test_excessive_token_lifetime(
    test_settings,
    valid_claims,
    token_factory
):
    """Токен не може перевищувати дозволений термін дії."""

    valid_claims["exp"] = valid_claims["iat"] + 3601

    token = token_factory(valid_claims)

    with pytest.raises(UnauthorizedError):
        verify_access_token(token, test_settings)


def test_future_not_before(
    test_settings,
    valid_claims,
    token_factory
):
    """Токен не можна використовувати до моменту nbf."""

    valid_claims["nbf"] = int(time()) + 60

    token = token_factory(valid_claims)

    with pytest.raises(UnauthorizedError):
        verify_access_token(token, test_settings)


def test_not_before_after_expiration(
    test_settings,
    valid_claims
):
    """Поле nbf не може дорівнювати або перевищувати exp."""

    valid_claims["nbf"] = valid_claims["exp"]

    with pytest.raises(UnauthorizedError):
        validate_token_time(valid_claims, test_settings)


def test_expiration_boundary(
    test_settings,
    valid_claims,
    monkeypatch
):
    """Токен відхиляється точно в момент завершення дії."""

    monkeypatch.setattr(
        "security.time",
        lambda: valid_claims["exp"]
    )

    with pytest.raises(UnauthorizedError):
        validate_token_time(valid_claims, test_settings)


def test_last_valid_second(
    test_settings,
    valid_claims,
    monkeypatch
):
    """Токен залишається дійсним до моменту exp."""

    monkeypatch.setattr(
        "security.time",
        lambda: valid_claims["exp"] - 1
    )

    assert validate_token_time(
        valid_claims,
        test_settings
    ) is None


# ==========================================================
# 10. ПЕРЕВІРКА КОНФІДЕНЦІЙНОСТІ ПОМИЛОК
# ==========================================================

def test_authentication_error_does_not_disclose_secrets(
    test_settings,
    token_factory
):
    """Помилки автентифікації не розкривають секретні дані."""

    token = token_factory(
        key="different-test-key-not-for-production"
    )

    secret = test_settings.jwt_secret_key.get_secret_value()

    with pytest.raises(UnauthorizedError) as error:
        verify_access_token(token, test_settings)

    assert token not in str(error.value)
    assert secret not in str(error.value)
