
"""
HTTP-клієнт Auth Service.

Модуль забезпечує перевірку актуальності JWT,
відкликання токенів та активності користувачів.
"""

import json
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.request import (
    Request,
    HTTPRedirectHandler,
    ProxyHandler,
    build_opener
)
from uuid import UUID

from config import Settings
from exceptions import (
    UnauthorizedError,
    ServiceUnavailableError
)


# ==========================================================
# 1. ПАРАМЕТРИ ВЗАЄМОДІЇ З AUTH SERVICE
# ==========================================================

VERIFY_PATH = "/api/v1/auth/verify"

# Максимальний розмір відповіді — 64 КБ
MAX_RESPONSE_SIZE = 64 * 1024

SERVICE_UNAVAILABLE_MESSAGE = (
    "Authentication service unavailable"
)


# ==========================================================
# 2. ЗАБОРОНА HTTP-ПЕРЕНАПРАВЛЕНЬ
# ==========================================================

class NoRedirectHandler(HTTPRedirectHandler):
    """Заборона перенаправлення запитів із JWT."""

    def redirect_request(
        self, req, fp, code, msg, headers, newurl
    ):
        return None


# ==========================================================
# 3. ПЕРЕВІРКА ВІДПОВІДІ AUTH SERVICE
# ==========================================================

def validate_auth_response(
    payload: object,
    user_id: UUID,
    token_id: UUID
) -> None:
    """Перевірка результату від Auth Service."""

    if not isinstance(payload, dict):
        raise ServiceUnavailableError(
            SERVICE_UNAVAILABLE_MESSAGE
        )

    # Auth Service повинен явно підтвердити валідність
    if payload.get("valid") is not True:
        raise ServiceUnavailableError(
            SERVICE_UNAVAILABLE_MESSAGE
        )

    # Перевірка відповідності ідентифікатора користувача
    if payload.get("user_id") != str(user_id):
        raise ServiceUnavailableError(
            SERVICE_UNAVAILABLE_MESSAGE
        )

    # Перевірка відповідності ідентифікатора токена
    if payload.get("jti") != str(token_id):
        raise ServiceUnavailableError(
            SERVICE_UNAVAILABLE_MESSAGE
        )

    # Перевірка структури списку ролей
    roles = payload.get("roles")

    if not isinstance(roles, list) or not all(
        isinstance(role, str) and role
        for role in roles
    ):
        raise ServiceUnavailableError(
            SERVICE_UNAVAILABLE_MESSAGE
        )


# ==========================================================
# 4. ПЕРЕВІРКА АКТУАЛЬНОСТІ JWT
# ==========================================================

def verify_token_with_auth_service(
    token: str,
    user_id: UUID,
    token_id: UUID,
    settings: Settings
) -> None:
    """
    Перевірка актуальності локально перевіреного JWT.

    Успішне завершення функції підтверджує,
    що Auth Service прийняв токен.
    """

    # ------------------------------------------------------
    # 4.1. Формування HTTP-запиту
    # ------------------------------------------------------

    url = f"{settings.auth_service_url}{VERIFY_PATH}"

    request = Request(
        url=url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json"
        },
        method="GET"
    )

    # Вимкнення проксі та HTTP-перенаправлень
    opener = build_opener(
        ProxyHandler({}),
        NoRedirectHandler()
    )

    # ------------------------------------------------------
    # 4.2. Виконання HTTP-запиту
    # ------------------------------------------------------

    try:
        with opener.open(
            request,
            timeout=settings.auth_service_timeout
        ) as response:

            if response.status != 200:
                raise ServiceUnavailableError(
                    SERVICE_UNAVAILABLE_MESSAGE
                )

            if (
                response.headers.get_content_type()
                != "application/json"
            ):
                raise ServiceUnavailableError(
                    SERVICE_UNAVAILABLE_MESSAGE
                )

            raw_response = response.read(
                MAX_RESPONSE_SIZE + 1
            )

    # ------------------------------------------------------
    # 4.3. Обробка HTTP-помилок
    # ------------------------------------------------------

    except HTTPError as error:

        status_code = error.code
        error.close()

        # Auth Service відхилив токен
        if status_code in {401, 403}:
            raise UnauthorizedError() from None

        # Інші HTTP-помилки
        raise ServiceUnavailableError(
            SERVICE_UNAVAILABLE_MESSAGE
        ) from None

    # ------------------------------------------------------
    # 4.4. Обробка помилок підключення
    # ------------------------------------------------------

    except (
        URLError,
        OSError,
        HTTPException
    ):
        raise ServiceUnavailableError(
            SERVICE_UNAVAILABLE_MESSAGE
        ) from None

    # ------------------------------------------------------
    # 4.5. Перевірка розміру та формату відповіді
    # ------------------------------------------------------

    if len(raw_response) > MAX_RESPONSE_SIZE:
        raise ServiceUnavailableError(
            SERVICE_UNAVAILABLE_MESSAGE
        )

    try:
        payload = json.loads(
            raw_response.decode("utf-8")
        )

    except (ValueError, RecursionError):
        raise ServiceUnavailableError(
            SERVICE_UNAVAILABLE_MESSAGE
        ) from None

    # ------------------------------------------------------
    # 4.6. Перевірка отриманих даних
    # ------------------------------------------------------

    validate_auth_response(
        payload=payload,
        user_id=user_id,
        token_id=token_id
    )
