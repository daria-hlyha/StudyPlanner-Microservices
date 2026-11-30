
"""
Механізм перевірки JWT-токенів Study Plan Service.

Модуль забезпечує криптографічну перевірку токенів
доступу відповідно до контракту автентифікації
мікросервісної системи StudyPlanner.
"""
from dataclasses import dataclass
from time import time
from uuid import UUID, RFC_4122

from jose import jwt
from jose.exceptions import JOSEError

from config import Settings
from exceptions import (
    UnauthorizedError,
    ServiceUnavailableError
)


# ==========================================================
# 1. ПАРАМЕТРИ ПЕРЕВІРКИ JWT
# ==========================================================

REQUIRED_JWT_CLAIMS = frozenset({
    "sub",
    "iss",
    "aud",
    "iat",
    "exp",
    "jti",
    "token_type"
})

@dataclass(frozen=True)
class VerifiedAccessToken:
    """Дані криптографічно перевіреного JWT."""

    user_id: UUID
    token_id: UUID

# ==========================================================
# 2. ПЕРЕВІРКА ІДЕНТИФІКАТОРІВ UUID
# ==========================================================

def validate_uuid(value: object) -> UUID:
    """Перевірка ідентифікатора UUID версії 4."""

    # Ідентифікатор у JWT повинен бути рядком
    if not isinstance(value, str):
        raise UnauthorizedError()

    try:
        identifier = UUID(value)

    except ValueError:
        raise UnauthorizedError() from None

    # Перевірка версії та стандарту UUID
    if (
        identifier.version != 4
        or identifier.variant != RFC_4122
    ):
        raise UnauthorizedError()

    # Перевірка стандартного текстового представлення
    if str(identifier) != value:
        raise UnauthorizedError()

    return identifier


# ==========================================================
# 3. ПЕРЕВІРКА ЧАСОВИХ ПАРАМЕТРІВ JWT
# ==========================================================

def validate_token_time(
    claims: dict,
    settings: Settings
) -> None:
    """Перевірка часових параметрів токена доступу."""

    issued_at = claims["iat"]
    expires_at = claims["exp"]

    # NumericDate повинен бути цілим числом
    # Логічні значення також відхиляються
    if type(issued_at) is not int:
        raise UnauthorizedError()

    if type(expires_at) is not int:
        raise UnauthorizedError()

    current_time = int(time())

    # Перевірка допустимості часових значень
    if issued_at < 0 or expires_at < 0:
        raise UnauthorizedError()

    # Токен не може бути виданий у майбутньому
    if issued_at > current_time:
        raise UnauthorizedError()

    # Перевірка завершення терміну дії
    if expires_at <= current_time:
        raise UnauthorizedError()

    # Термін завершення повинен перевищувати час видачі
    if expires_at <= issued_at:
        raise UnauthorizedError()

    # Максимальна тривалість дії токена
    max_lifetime = (
        settings.jwt_access_token_expire_minutes * 60
    )

    if expires_at - issued_at > max_lifetime:
        raise UnauthorizedError()

    # Перевірка необов'язкового поля nbf
    if "nbf" in claims:

        not_before = claims["nbf"]

        if type(not_before) is not int:
            raise UnauthorizedError()

        if not_before < 0:
            raise UnauthorizedError()

        if not_before > current_time:
            raise UnauthorizedError()

        if not_before >= expires_at:
            raise UnauthorizedError()


# ==========================================================
# 4. ПЕРЕВІРКА JWT-ТОКЕНА ДОСТУПУ
# ==========================================================

def verify_access_token_claims(
    token: str,
    settings: Settings
) -> VerifiedAccessToken:
    """
    Криптографічна перевірка JWT.

    Повертає перевірені ідентифікатори
    користувача та токена.
    """

    # ------------------------------------------------------
    # 4.1. Перевірка доступності конфігурації
    # ------------------------------------------------------

    if settings.jwt_secret_key is None:
        raise ServiceUnavailableError(
            "Authentication service unavailable"
        )

    # ------------------------------------------------------
    # 4.2. Перевірка вхідного токена
    # ------------------------------------------------------

    if not isinstance(token, str) or not token.strip():
        raise UnauthorizedError()

    secret_key = settings.jwt_secret_key.get_secret_value()

    # ------------------------------------------------------
    # 4.3. Криптографічна перевірка JWT
    # ------------------------------------------------------

    try:

        claims = jwt.decode(
            token,
            secret_key,
            algorithms=[settings.jwt_algorithm],
            issuer=settings.jwt_issuer,
            audience=settings.jwt_audience,
            options={
                "verify_signature": True,
                "verify_iss": True,
                "verify_aud": True,
                "verify_exp": True,
                "verify_iat": True,
                "verify_nbf": True,
                "verify_sub": True,
                "verify_jti": True,
                "verify_at_hash": False,
                "require_exp": True,
                "require_iat": True,
                "require_iss": True,
                "require_aud": True,
                "require_sub": True,
                "require_jti": True,
                "leeway": 0
            }
        )

    except (JOSEError, ValueError, TypeError, OverflowError):

        # Внутрішні деталі JWT не передаються клієнту
        raise UnauthorizedError() from None

    # ------------------------------------------------------
    # 4.4. Перевірка обов'язкових полів
    # ------------------------------------------------------

    if not REQUIRED_JWT_CLAIMS.issubset(claims):
        raise UnauthorizedError()

    # ------------------------------------------------------
    # 4.5. Перевірка видавця та аудиторії
    # ------------------------------------------------------

    if claims["iss"] != settings.jwt_issuer:
        raise UnauthorizedError()

    if claims["aud"] != settings.jwt_audience:
        raise UnauthorizedError()

    # ------------------------------------------------------
    # 4.6. Перевірка типу токена
    # ------------------------------------------------------

    if claims["token_type"] != "access":
        raise UnauthorizedError()

    # ------------------------------------------------------
    # 4.7. Перевірка часових параметрів
    # ------------------------------------------------------

    validate_token_time(claims, settings)

    # ------------------------------------------------------
    # 4.8. Перевірка ідентифікаторів
    # ------------------------------------------------------

    user_id = validate_uuid(claims["sub"])
    token_id = validate_uuid(claims["jti"])

    # ------------------------------------------------------
    # 4.9. Повернення перевірених даних JWT
    # ------------------------------------------------------

    return VerifiedAccessToken(
        user_id=user_id,
        token_id=token_id
    )


# ==========================================================
# 5. ОТРИМАННЯ ІДЕНТИФІКАТОРА КОРИСТУВАЧА
# ==========================================================

def verify_access_token(
    token: str,
    settings: Settings
) -> UUID:
    """Локальна перевірка JWT та отримання UUID користувача."""

    verified_token = verify_access_token_claims(
        token=token,
        settings=settings
    )

    return verified_token.user_id