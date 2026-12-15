
"""
REST API-маршрути навчальних модулів.
"""

from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    Query,
    Response,
    status
)

from dependencies import (
    CurrentUserId,
    CurrentAuthenticatedUser,
    Pagination
)

from schemas.common import ErrorResponse

from schemas.modules import (
    ModuleCreate,
    ModuleUpdate,
    ModuleReorder,
    ModuleResponse,
    ModuleListResponse
)

from services import modules as service


# ==========================================================
# 1. НАЛАШТУВАННЯ МАРШРУТИЗАТОРА
# ==========================================================

router = APIRouter(
    prefix="/modules",
    tags=["Modules"],
    responses={
        401: {
            "model": ErrorResponse,
            "description": "Authentication required"
        },
        503: {
            "model": ErrorResponse,
            "description": "Service unavailable"
        }
    }
)


# ==========================================================
# 2. СТВОРЕННЯ НАВЧАЛЬНОГО МОДУЛЯ
# ==========================================================

@router.post(
    "",
    response_model=ModuleResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Створення навчального модуля",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "Resource not found"
        },
        409: {
            "model": ErrorResponse,
            "description": "Resource conflict"
        }
    }
)
def create_module(
    data: ModuleCreate,
    user_id: CurrentUserId
):

    return service.create_module(
        user_id=user_id,
        data=data
    )


# ==========================================================
# 3. ОТРИМАННЯ СПИСКУ МОДУЛІВ
# ==========================================================

@router.get(
    "",
    response_model=ModuleListResponse,
    summary="Отримання списку навчальних модулів",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "Resource not found"
        }
    }
)


def read_modules(
    current_user: CurrentAuthenticatedUser,
    pagination: Pagination,

    plan_id: UUID | None = None,

    subject_id: UUID | None = None,

    search: Annotated[
        str | None,
        Query(
            min_length=1,
            max_length=255,
            description="Пошук за назвою модуля"
        )
    ] = None
):

    return service.list_modules(
        user_id=current_user.user_id,
        pagination=pagination,
        plan_id=plan_id,
        subject_id=subject_id,
        search=search,
        token=current_user.token
    )


# ==========================================================
# 4. ЗМІНА ПОРЯДКУ МОДУЛІВ
# ==========================================================

@router.patch(
    "/reorder",
    response_model=list[ModuleResponse],
    summary="Зміна порядку навчальних модулів",
    responses={
        400: {
            "model": ErrorResponse,
            "description": "Invalid module group"
        },
        404: {
            "model": ErrorResponse,
            "description": "Resource not found"
        },
        409: {
            "model": ErrorResponse,
            "description": "Resource conflict"
        }
    }
)
def reorder_modules(
    data: ModuleReorder,
    user_id: CurrentUserId
):

    return service.reorder_modules(
        user_id=user_id,
        data=data
    )


# ==========================================================
# 5. ОТРИМАННЯ ОКРЕМОГО МОДУЛЯ
# ==========================================================

@router.get(
    "/{module_id}",
    response_model=ModuleResponse,
    summary="Отримання навчального модуля",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "Study module not found"
        }
    }
)
def read_module(
    module_id: UUID,
    current_user: CurrentAuthenticatedUser
):

    return service.get_module(
        user_id=current_user.user_id,
        module_id=module_id,
        token=current_user.token
    )


# ==========================================================
# 6. ОНОВЛЕННЯ НАВЧАЛЬНОГО МОДУЛЯ
# ==========================================================

@router.patch(
    "/{module_id}",
    response_model=ModuleResponse,
    summary="Оновлення навчального модуля",
    responses={
        400: {
            "model": ErrorResponse,
            "description": "Invalid update request"
        },
        404: {
            "model": ErrorResponse,
            "description": "Study module not found"
        }
    }
)
def update_module(
    module_id: UUID,
    data: ModuleUpdate,
    user_id: CurrentUserId
):

    return service.update_module(
        user_id=user_id,
        module_id=module_id,
        data=data
    )


# ==========================================================
# 7. ВИДАЛЕННЯ НАВЧАЛЬНОГО МОДУЛЯ
# ==========================================================

@router.delete(
    "/{module_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Видалення навчального модуля",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "Study module not found"
        },
        409: {
            "model": ErrorResponse,
            "description": "Resource conflict"
        }
    }
)
def delete_module(
    module_id: UUID,
    user_id: CurrentUserId
) -> Response:

    service.delete_module(
        user_id=user_id,
        module_id=module_id
    )

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )
