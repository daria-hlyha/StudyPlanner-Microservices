
"""
Спільні залежності Study Plan Service.

Модуль забезпечує автентифікацію користувачів,
перевірку актуальності JWT через Auth Service
та отримання параметрів пагінації.
"""

from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Query
from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBearer
)

from auth_client import verify_token_with_auth_service
from config import get_settings
from exceptions import UnauthorizedError
from security import verify_access_token_claims


# ==========================================================
# 1. АВТЕНТИФІКАЦІЯ КОРИСТУВАЧА
# ==========================================================

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user_id(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme)
    ]
) -> UUID:
    """Отримання ідентифікатора автентифікованого користувача."""

    # Перевірка наявності Bearer-токена
    if credentials is None or not credentials.credentials:
        raise UnauthorizedError()

    # Перевірка схеми автентифікації
    if credentials.scheme.lower() != "bearer":
        raise UnauthorizedError()

    settings = get_settings()
    token = credentials.credentials

    # Локальна криптографічна перевірка JWT
    verified_token = verify_access_token_claims(
        token=token,
        settings=settings
    )

    # Перевірка відкликання JWT та активності користувача
    verify_token_with_auth_service(
        token=token,
        user_id=verified_token.user_id,
        token_id=verified_token.token_id,
        settings=settings
    )

    # Повернення UUID лише після успішних перевірок
    return verified_token.user_id


# ==========================================================
# 2. ПАРАМЕТРИ ПАГІНАЦІЇ
# ==========================================================

@dataclass(frozen=True)
class PaginationParams:
    """Параметри посторінкового отримання записів."""

    limit: int = 50
    offset: int = 0


def get_pagination(
    limit: Annotated[
        int,
        Query(
            ge=1,
            le=100,
            description="Максимальна кількість записів"
        )
    ] = 50,

    offset: Annotated[
        int,
        Query(
            ge=0,
            description="Кількість пропущених записів"
        )
    ] = 0
) -> PaginationParams:
    """Отримання перевірених параметрів пагінації."""

    return PaginationParams(
        limit=limit,
        offset=offset
    )


# ==========================================================
# 3. СПІЛЬНІ ТИПИ ЗАЛЕЖНОСТЕЙ
# ==========================================================

CurrentUserId = Annotated[
    UUID,
    Depends(get_current_user_id)
]

Pagination = Annotated[
    PaginationParams,
    Depends(get_pagination)
]


# ==========================================================
# 4. АВТЕНТИФІКОВАНИЙ КОРИСТУВАЧ І JWT
# ==========================================================

@dataclass(frozen=True)
class AuthenticatedUser:
    """Дані автентифікованого користувача."""

    user_id: UUID
    token: str


def get_authenticated_user(
    user_id: CurrentUserId,
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme)
    ]
) -> AuthenticatedUser:
    """Отримання перевіреного користувача та його JWT."""

    if credentials is None or not credentials.credentials:
        raise UnauthorizedError()

    if credentials.scheme.lower() != "bearer":
        raise UnauthorizedError()

    return AuthenticatedUser(
        user_id=user_id,
        token=credentials.credentials
    )


CurrentAuthenticatedUser = Annotated[
    AuthenticatedUser,
    Depends(get_authenticated_user)
]