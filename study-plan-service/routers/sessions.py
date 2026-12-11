
"""
REST API-маршрути навчальних сесій.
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
from schemas.common import ErrorResponse, AwareDateTime

from schemas.sessions import (
    SessionType,
    SessionCreate,
    SessionUpdate,
    SessionResponse,
    SessionListResponse
)

from services import sessions as service


# ==========================================================
# 1. НАЛАШТУВАННЯ МАРШРУТИЗАТОРА
# ==========================================================

router = APIRouter(
    prefix="/sessions",
    tags=["Sessions"],
    responses={
        401: {
            "model": ErrorResponse,
            "description": "Authentication required"
        },
        404: {
            "model": ErrorResponse,
            "description": "Resource not found"
        },
        503: {
            "model": ErrorResponse,
            "description": "Service unavailable"
        }
    }
)


# ==========================================================
# 2. СТВОРЕННЯ НАВЧАЛЬНОЇ СЕСІЇ
# ==========================================================

@router.post(
    "",
    response_model=SessionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Створення навчальної сесії",
    responses={
        400: {
            "model": ErrorResponse,
            "description": "Invalid session context or time"
        },
        409: {
            "model": ErrorResponse,
            "description": "Resource conflict"
        }
    }
)
def create_session(
    data: SessionCreate,
    user_id: CurrentUserId
):

    return service.create_session(
        user_id=user_id,
        data=data
    )


# ==========================================================
# 3. ОТРИМАННЯ СПИСКУ НАВЧАЛЬНИХ СЕСІЙ
# ==========================================================

@router.get(
    "",
    response_model=SessionListResponse,
    summary="Отримання списку навчальних сесій",
    responses={
        400: {
            "model": ErrorResponse,
            "description": "Invalid time interval"
        }
    }
)

def read_sessions(
    current_user: CurrentAuthenticatedUser,
    pagination: Pagination,

    plan_id: UUID | None = None,
    subject_id: UUID | None = None,
    task_id: UUID | None = None,
    module_id: UUID | None = None,

    session_type: Annotated[
        SessionType | None,
        Query(description="Тип навчальної сесії")
    ] = None,

    date_from: Annotated[
        AwareDateTime | None,
        Query(description="Початок часового інтервалу")
    ] = None,

    date_to: Annotated[
        AwareDateTime | None,
        Query(description="Кінець часового інтервалу")
    ] = None,

    search: Annotated[
        str | None,
        Query(
            min_length=1,
            max_length=255,
            description="Пошук за назвою та описом"
        )
    ] = None
):

    return service.list_sessions(
        user_id=current_user.user_id,
        pagination=pagination,
        plan_id=plan_id,
        subject_id=subject_id,
        task_id=task_id,
        module_id=module_id,
        session_type=session_type,
        date_from=date_from,
        date_to=date_to,
        search=search,
        token=current_user.token
    )


# ==========================================================
# 4. ОТРИМАННЯ ОКРЕМОЇ НАВЧАЛЬНОЇ СЕСІЇ
# ==========================================================

@router.get(
    "/{session_id}",
    response_model=SessionResponse,
    summary="Отримання навчальної сесії"
)
def read_session(
    session_id: UUID,
    current_user: CurrentAuthenticatedUser
):

    return service.get_session(
        user_id=current_user.user_id,
        session_id=session_id,
        token=current_user.token
    )


# ==========================================================
# 5. ЧАСТКОВЕ ОНОВЛЕННЯ
# ==========================================================

@router.patch(
    "/{session_id}",
    response_model=SessionResponse,
    summary="Оновлення навчальної сесії",
    responses={
        400: {
            "model": ErrorResponse,
            "description": "Invalid update request"
        },
        409: {
            "model": ErrorResponse,
            "description": "Resource conflict"
        }
    }
)
def update_session(
    session_id: UUID,
    data: SessionUpdate,
    user_id: CurrentUserId
):

    return service.update_session(
        user_id=user_id,
        session_id=session_id,
        data=data
    )


# ==========================================================
# 6. ВИДАЛЕННЯ НАВЧАЛЬНОЇ СЕСІЇ
# ==========================================================

@router.delete(
    "/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Видалення навчальної сесії",
    responses={
        409: {
            "model": ErrorResponse,
            "description": "Resource conflict"
        }
    }
)
def delete_session(
    session_id: UUID,
    user_id: CurrentUserId
) -> Response:

    service.delete_session(
        user_id=user_id,
        session_id=session_id
    )

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )
