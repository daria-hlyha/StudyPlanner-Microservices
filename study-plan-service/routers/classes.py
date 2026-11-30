
"""
REST API-маршрути навчальних занять.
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
    Pagination
)

from schemas.common import (
    ErrorResponse,
    AwareDateTime
)

from schemas.subject_class_types import ClassType

from schemas.classes import (
    EducationFormat,
    ClassCreate,
    ClassUpdate,
    ClassResponse,
    ClassListResponse
)

from services import classes as service


# ==========================================================
# 1. НАЛАШТУВАННЯ МАРШРУТИЗАТОРА
# ==========================================================

router = APIRouter(
    prefix="/classes",
    tags=["Classes"],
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
# 2. СТВОРЕННЯ ЗАНЯТТЯ
# ==========================================================

@router.post(
    "",
    response_model=ClassResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Створення навчального заняття",
    responses={
        400: {
            "model": ErrorResponse,
            "description": "Invalid time interval"
        },
        404: {
            "model": ErrorResponse,
            "description": "Subject not found"
        },
        409: {
            "model": ErrorResponse,
            "description": "Resource conflict"
        }
    }
)
def create_class(
    data: ClassCreate,
    user_id: CurrentUserId
):

    return service.create_class(
        user_id=user_id,
        data=data
    )


# ==========================================================
# 3. ОТРИМАННЯ СПИСКУ ЗАНЯТЬ
# ==========================================================

@router.get(
    "",
    response_model=ClassListResponse,
    summary="Отримання списку навчальних занять",
    responses={
        400: {
            "model": ErrorResponse,
            "description": "Invalid time interval"
        },
        404: {
            "model": ErrorResponse,
            "description": "Subject not found"
        }
    }
)
def read_classes(
    user_id: CurrentUserId,
    pagination: Pagination,

    subject_id: UUID | None = None,

    class_type: Annotated[
        ClassType | None,
        Query(description="Тип навчального заняття")
    ] = None,

    education_format: Annotated[
        EducationFormat | None,
        Query(description="Формат навчання")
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
            description="Пошук навчальних занять"
        )
    ] = None
):

    return service.list_classes(
        user_id=user_id,
        pagination=pagination,
        subject_id=subject_id,
        class_type=class_type,
        education_format=education_format,
        date_from=date_from,
        date_to=date_to,
        search=search
    )


# ==========================================================
# 4. ОТРИМАННЯ ОКРЕМОГО ЗАНЯТТЯ
# ==========================================================

@router.get(
    "/{class_id}",
    response_model=ClassResponse,
    summary="Отримання навчального заняття",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "Scheduled class not found"
        }
    }
)
def read_class(
    class_id: UUID,
    user_id: CurrentUserId
):

    return service.get_class(
        user_id=user_id,
        class_id=class_id
    )


# ==========================================================
# 5. ЧАСТКОВЕ ОНОВЛЕННЯ
# ==========================================================

@router.patch(
    "/{class_id}",
    response_model=ClassResponse,
    summary="Оновлення навчального заняття",
    responses={
        400: {
            "model": ErrorResponse,
            "description": "Invalid update request"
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
def update_class(
    class_id: UUID,
    data: ClassUpdate,
    user_id: CurrentUserId
):

    return service.update_class(
        user_id=user_id,
        class_id=class_id,
        data=data
    )


# ==========================================================
# 6. ВИДАЛЕННЯ НАВЧАЛЬНОГО ЗАНЯТТЯ
# ==========================================================

@router.delete(
    "/{class_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Видалення навчального заняття",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "Scheduled class not found"
        },
        409: {
            "model": ErrorResponse,
            "description": "Resource conflict"
        }
    }
)
def delete_class(
    class_id: UUID,
    user_id: CurrentUserId
) -> Response:

    service.delete_class(
        user_id=user_id,
        class_id=class_id
    )

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )
