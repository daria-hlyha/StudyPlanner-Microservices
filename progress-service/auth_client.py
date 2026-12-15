import json
import os
from http.client import HTTPException as HTTPClientError
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from uuid import UUID

from fastapi import HTTPException


# Перевірка актуальності JWT через Auth Service (маршрут /api/v1/auth/verify).
# Після виходу користувача (logout) Auth Service відкликає токен,
# і Progress Service перестає його приймати, навіть якщо підпис ще дійсний.

VERIFY_PATH = "/api/v1/auth/verify"
MAX_RESPONSE_SIZE = 64 * 1024
SERVICE_UNAVAILABLE_MESSAGE = "Authentication service unavailable"


class NoRedirectHandler(HTTPRedirectHandler):
    # Заборона перенаправлення запитів, що містять JWT
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def auth_unavailable() -> HTTPException:
    return HTTPException(status_code=503, detail=SERVICE_UNAVAILABLE_MESSAGE)


def get_auth_settings() -> tuple[str, float]:
    url = os.getenv("AUTH_SERVICE_URL", "http://auth-service:8000").strip().rstrip("/")
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise auth_unavailable()
    try:
        timeout = float(os.getenv("AUTH_SERVICE_TIMEOUT", "5.0"))
    except ValueError:
        raise auth_unavailable() from None
    if not 0 < timeout <= 30:
        raise auth_unavailable()
    return url, timeout


# Перевірка відповіді Auth Service: токен має бути підтверджений явно
# і належати тому самому користувачу та мати той самий jti
def validate_auth_response(payload: object, user_id: UUID, token_id: UUID) -> None:
    if not isinstance(payload, dict):
        raise auth_unavailable()
    if payload.get("valid") is not True:
        raise auth_unavailable()
    if payload.get("user_id") != str(user_id) or payload.get("jti") != str(token_id):
        raise auth_unavailable()
    roles = payload.get("roles")
    if not isinstance(roles, list) or not all(isinstance(r, str) and r for r in roles):
        raise auth_unavailable()


def verify_token_with_auth_service(token: str, user_id: UUID, token_id: UUID,
                                   unauthorized) -> None:
    base_url, timeout = get_auth_settings()
    request = Request(
        url=base_url + VERIFY_PATH,
        headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
        method="GET",
    )
    opener = build_opener(ProxyHandler({}), NoRedirectHandler())

    try:
        with opener.open(request, timeout=timeout) as response:
            if response.status != 200:
                raise auth_unavailable()
            if response.headers.get_content_type() != "application/json":
                raise auth_unavailable()
            raw = response.read(MAX_RESPONSE_SIZE + 1)
    except HTTPError as error:
        status_code = error.code
        error.close()
        # Auth Service відхилив токен (відкликаний, невідомий або неактивний користувач)
        if status_code in {401, 403}:
            raise unauthorized() from None
        raise auth_unavailable() from None
    except (URLError, OSError, HTTPClientError):
        raise auth_unavailable() from None

    if len(raw) > MAX_RESPONSE_SIZE:
        raise auth_unavailable()
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError):
        raise auth_unavailable() from None

    validate_auth_response(payload, user_id, token_id)


# ---------- Спільний доступ до навчальних планів (ПЗ № 4) ----------

# Перевірка прав через Auth Service (ролі owner / viewer / commenter).
# Права не дублюються в Progress Service: джерело правди — Auth Service.
ACCESS_CHECK_PATH = "/api/v1/roles/access/check"


def check_plan_access(plan_id: UUID, user_id: UUID, owner_id: UUID) -> dict:
    base_url, timeout = get_auth_settings()
    query = urlencode({"resource_id": str(plan_id), "user_id": str(user_id),
                       "owner_id": str(owner_id)})
    request = Request(
        url=f"{base_url}{ACCESS_CHECK_PATH}?{query}",
        headers={"Accept": "application/json"},
        method="GET",
    )
    opener = build_opener(ProxyHandler({}), NoRedirectHandler())

    try:
        with opener.open(request, timeout=timeout) as response:
            raw = response.read(MAX_RESPONSE_SIZE + 1)
    except HTTPError as error:
        status_code = error.code
        error.close()
        # Маршрут відсутній або доступ заборонено: доступу немає
        if status_code in {401, 403, 404}:
            return {"has_access": False, "can_view": False, "can_edit": False, "role": None}
        raise auth_unavailable() from None
    except (URLError, OSError, HTTPClientError):
        raise auth_unavailable() from None

    if len(raw) > MAX_RESPONSE_SIZE:
        raise auth_unavailable()
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError):
        raise auth_unavailable() from None
    if not isinstance(payload, dict):
        raise auth_unavailable()

    # Відповідь має стосуватися саме запитаного плану й користувача
    if payload.get("resource_id") not in (None, str(plan_id)) \
            or payload.get("user_id") not in (None, str(user_id)):
        raise auth_unavailable()

    return {
        "has_access": payload.get("has_access") is True,
        "can_view": payload.get("can_view") is True,
        "can_edit": payload.get("can_edit") is True,
        "role": payload.get("role"),
    }
