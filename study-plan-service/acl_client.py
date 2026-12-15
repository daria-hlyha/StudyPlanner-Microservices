
"""
HTTP-клієнт перевірки прав доступу до навчальних планів.
"""

import json

from dataclasses import dataclass
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import (
    Request,
    ProxyHandler,
    build_opener
)
from uuid import UUID

from auth_client import (
    NoRedirectHandler,
    MAX_RESPONSE_SIZE
)

from config import get_settings
from exceptions import (
    UnauthorizedError,
    ServiceUnavailableError
)


ACCESS_CHECK_PATH = "/api/v1/roles/access/check"

SHARED_ACCESS_PATH = "/api/v1/roles/access/my"

ACL_UNAVAILABLE_MESSAGE = (
    "Access control service unavailable"
)


# ==========================================================
# 1. МОДЕЛЬ ПРАВ ДОСТУПУ
# ==========================================================

@dataclass(frozen=True)
class AccessPermissions:
    has_access: bool
    role: str | None
    can_view: bool
    can_comment: bool
    can_edit: bool


# ==========================================================
# 2. ПЕРЕВІРКА ВІДПОВІДІ AUTH SERVICE
# ==========================================================

def validate_access_response(
    payload: object,
    resource_id: UUID,
    user_id: UUID,
    owner_id: UUID
) -> AccessPermissions:

    if not isinstance(payload, dict):
        raise ServiceUnavailableError(
            ACL_UNAVAILABLE_MESSAGE
        )

    if (
        payload.get("resource_id") != str(resource_id)
        or payload.get("user_id") != str(user_id)
    ):
        raise ServiceUnavailableError(
            ACL_UNAVAILABLE_MESSAGE
        )

    role = payload.get("role")

    expected_permissions = {
        None: (False, False, False, False),
        "owner": (True, True, True, True),
        "viewer": (True, True, False, False),
        "commenter": (True, True, True, False),
    }

    if (
        role is not None
        and (
            not isinstance(role, str)
            or role not in expected_permissions
        )
    ):
        raise ServiceUnavailableError(
            ACL_UNAVAILABLE_MESSAGE
        )

    if (role == "owner") != (user_id == owner_id):
        raise ServiceUnavailableError(
            ACL_UNAVAILABLE_MESSAGE
        )

    fields = (
        "has_access",
        "can_view",
        "can_comment",
        "can_edit"
    )

    permissions = tuple(
        payload.get(field)
        for field in fields
    )

    if not all(
        type(value) is bool
        for value in permissions
    ):
        raise ServiceUnavailableError(
            ACL_UNAVAILABLE_MESSAGE
        )

    if permissions != expected_permissions[role]:
        raise ServiceUnavailableError(
            ACL_UNAVAILABLE_MESSAGE
        )

    return AccessPermissions(
        has_access=payload["has_access"],
        role=role,
        can_view=payload["can_view"],
        can_comment=payload["can_comment"],
        can_edit=payload["can_edit"]
    )


# ==========================================================
# 3. ЗАПИТ ДО AUTH SERVICE
# ==========================================================

def check_resource_access(
    resource_id: UUID,
    user_id: UUID,
    owner_id: UUID
) -> AccessPermissions:

    # Власник має повний доступ до власного плану.
    # owner_id отримуємо з бази Study Plan Service.

    if user_id == owner_id:
        return AccessPermissions(
            has_access=True,
            role="owner",
            can_view=True,
            can_comment=True,
            can_edit=True
        )

    settings = get_settings()

    parameters = urlencode({
        "resource_id": str(resource_id),
        "user_id": str(user_id),
        "owner_id": str(owner_id)
    })

    url = (
        f"{settings.auth_service_url}"
        f"{ACCESS_CHECK_PATH}?{parameters}"
    )

    request = Request(
        url=url,
        headers={
            "Accept": "application/json"
        },
        method="GET"
    )

    opener = build_opener(
        ProxyHandler({}),
        NoRedirectHandler()
    )

    try:
        with opener.open(
            request,
            timeout=settings.auth_service_timeout
        ) as response:

            if response.status != 200:
                raise ServiceUnavailableError(
                    ACL_UNAVAILABLE_MESSAGE
                )

            if (
                response.headers.get_content_type()
                != "application/json"
            ):
                raise ServiceUnavailableError(
                    ACL_UNAVAILABLE_MESSAGE
                )

            raw_response = response.read(
                MAX_RESPONSE_SIZE + 1
            )

    except HTTPError as error:
        error.close()

        raise ServiceUnavailableError(
            ACL_UNAVAILABLE_MESSAGE
        ) from None

    except (URLError, OSError, HTTPException):
        raise ServiceUnavailableError(
            ACL_UNAVAILABLE_MESSAGE
        ) from None

    if len(raw_response) > MAX_RESPONSE_SIZE:
        raise ServiceUnavailableError(
            ACL_UNAVAILABLE_MESSAGE
        )

    try:
        payload = json.loads(
            raw_response.decode("utf-8")
        )

    except (ValueError, RecursionError):
        raise ServiceUnavailableError(
            ACL_UNAVAILABLE_MESSAGE
        ) from None

    return validate_access_response(
        payload=payload,
        resource_id=resource_id,
        user_id=user_id,
        owner_id=owner_id
    )



# ==========================================================
# 4. МОДЕЛЬ НАДАНОГО ДОСТУПУ
# ==========================================================

@dataclass(frozen=True)
class SharedPlanAccess:

    access_id: UUID
    resource_id: UUID
    owner_id: UUID
    user_id: UUID
    role: str


# ==========================================================
# 5. ПЕРЕВІРКА СПИСКУ СПІЛЬНИХ РЕСУРСІВ
# ==========================================================

def validate_shared_access_response(
    payload: object,
    user_id: UUID
) -> list[SharedPlanAccess]:
    """Перевірка списку отриманих дозволів ACL."""

    if not isinstance(payload, list):
        raise ServiceUnavailableError(
            ACL_UNAVAILABLE_MESSAGE
        )

    result = []
    resource_ids = set()

    for item in payload:

        if not isinstance(item, dict):
            raise ServiceUnavailableError(
                ACL_UNAVAILABLE_MESSAGE
            )

        resource_type = item.get("resource_type")

        if not isinstance(resource_type, str):
            raise ServiceUnavailableError(
                ACL_UNAVAILABLE_MESSAGE
            )

        # Study Plan Service обробляє лише навчальні плани
        if resource_type != "study_plan":
            continue

        try:
            identifiers = {}

            for field in (
                "access_id",
                "resource_id",
                "owner_id",
                "user_id"
            ):

                value = item.get(field)

                if not isinstance(value, str):
                    raise ValueError(
                        "Invalid UUID"
                    )

                identifiers[field] = UUID(value)

        except (ValueError, TypeError):
            raise ServiceUnavailableError(
                ACL_UNAVAILABLE_MESSAGE
            ) from None

        access_id = identifiers["access_id"]
        resource_id = identifiers["resource_id"]
        owner_id = identifiers["owner_id"]
        target_user_id = identifiers["user_id"]

        role = item.get("role")

        # Дозвіл повинен належати поточному користувачу
        if target_user_id != user_id:
            raise ServiceUnavailableError(
                ACL_UNAVAILABLE_MESSAGE
            )

        # Власний план не є спільним отриманим ресурсом
        if owner_id == user_id:
            raise ServiceUnavailableError(
                ACL_UNAVAILABLE_MESSAGE
            )

        # Допустимі ролі отримувача доступу
        if role not in ("viewer", "commenter"):
            raise ServiceUnavailableError(
                ACL_UNAVAILABLE_MESSAGE
            )

        # Заборона дублювання навчальних планів
        if resource_id in resource_ids:
            raise ServiceUnavailableError(
                ACL_UNAVAILABLE_MESSAGE
            )

        resource_ids.add(resource_id)

        result.append(
            SharedPlanAccess(
                access_id=access_id,
                resource_id=resource_id,
                owner_id=owner_id,
                user_id=target_user_id,
                role=role
            )
        )

    return result


# ==========================================================
# 6. ОТРИМАННЯ СПИСКУ СПІЛЬНИХ НАВЧАЛЬНИХ ПЛАНІВ
# ==========================================================

def list_shared_plan_access(
    token: str,
    user_id: UUID
) -> list[SharedPlanAccess]:
    """Отримання наданих користувачу дозволів через Auth Service."""

    if not token:
        raise UnauthorizedError()

    settings = get_settings()

    url = (
        f"{settings.auth_service_url}"
        f"{SHARED_ACCESS_PATH}"
    )

    request = Request(
        url=url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json"
        },
        method="GET"
    )

    opener = build_opener(
        ProxyHandler({}),
        NoRedirectHandler()
    )

    try:

        with opener.open(
            request,
            timeout=settings.auth_service_timeout
        ) as response:

            if response.status != 200:
                raise ServiceUnavailableError(
                    ACL_UNAVAILABLE_MESSAGE
                )

            if (
                response.headers.get_content_type()
                != "application/json"
            ):
                raise ServiceUnavailableError(
                    ACL_UNAVAILABLE_MESSAGE
                )

            raw_response = response.read(
                MAX_RESPONSE_SIZE + 1
            )

    except HTTPError as error:

        status_code = error.code
        error.close()

        if status_code in (401, 403):
            raise UnauthorizedError() from None

        raise ServiceUnavailableError(
            ACL_UNAVAILABLE_MESSAGE
        ) from None

    except (URLError, OSError, HTTPException):
        raise ServiceUnavailableError(
            ACL_UNAVAILABLE_MESSAGE
        ) from None

    if len(raw_response) > MAX_RESPONSE_SIZE:
        raise ServiceUnavailableError(
            ACL_UNAVAILABLE_MESSAGE
        )

    try:

        payload = json.loads(
            raw_response.decode("utf-8")
        )

    except (ValueError, RecursionError):
        raise ServiceUnavailableError(
            ACL_UNAVAILABLE_MESSAGE
        ) from None

    return validate_shared_access_response(
        payload=payload,
        user_id=user_id
    )
