
"""
REST API-маршрути типів навчальних занять дисципліни.
"""

from uuid import UUID

from fastapi import (
    APIRouter,
    Response,
    status
)

from dependencies import (
    CurrentUserId,
    Pagination
)

from schemas.common import ErrorResponse

from schemas.subject_class_types import (
    ClassType,
    SubjectClassTypeCreate,
    SubjectClassTypeUpdate,
    SubjectClassTypeResponse,
    SubjectClassTypeListResponse
)

from services import subject_class_types as service


# ==========================================================
# 1. НАЛАШТУВАННЯ МАРШРУТИЗАТОРА
# ==========================================================

router = APIRouter(
    prefix="/subjects/{subject_id}/class-types",
    tags=["Subject Class Types"],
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
# 2. СТВОРЕННЯ ТИПУ ЗАНЯТТЯ
# ==========================================================

@router.post(
    "",
    response_model=SubjectClassTypeResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Налаштування типу навчального заняття",
    responses={
        409: {
            "model": ErrorResponse,
            "description": "Class type already configured"
        }
    }
)
def create_subject_class_type(
    subject_id: UUID,
    data: SubjectClassTypeCreate,
    user_id: CurrentUserId
):

    return service.create_subject_class_type(
        user_id=user_id,
        subject_id=subject_id,
        data=data
    )


# ==========================================================
# 3. ОТРИМАННЯ СПИСКУ ТИПІВ ЗАНЯТЬ
# ==========================================================

@router.get(
    "",
    response_model=SubjectClassTypeListResponse,
    summary="Отримання типів занять дисципліни"
)
def read_subject_class_types(
    subject_id: UUID,
    user_id: CurrentUserId,
    pagination: Pagination
):

    return service.list_subject_class_types(
        user_id=user_id,
        subject_id=subject_id,
        pagination=pagination
    )


# ==========================================================
# 4. ОТРИМАННЯ ОКРЕМОГО ТИПУ ЗАНЯТТЯ
# ==========================================================

@router.get(
    "/{class_type}",
    response_model=SubjectClassTypeResponse,
    summary="Отримання налаштування типу заняття"
)
def read_subject_class_type(
    subject_id: UUID,
    class_type: ClassType,
    user_id: CurrentUserId
):

    return service.get_subject_class_type(
        user_id=user_id,
        subject_id=subject_id,
        class_type=class_type
    )


# ==========================================================
# 5. ОНОВЛЕННЯ КІЛЬКОСТІ ЗАНЯТЬ
# ==========================================================

@router.patch(
    "/{class_type}",
    response_model=SubjectClassTypeResponse,
    summary="Оновлення кількості навчальних занять",
    responses={
        400: {
            "model": ErrorResponse,
            "description": "Invalid update request"
        },
        409: {
            "model": ErrorResponse,
            "description": "Invalid total classes"
        }
    }
)
def update_subject_class_type(
    subject_id: UUID,
    class_type: ClassType,
    data: SubjectClassTypeUpdate,
    user_id: CurrentUserId
):

    return service.update_subject_class_type(
        user_id=user_id,
        subject_id=subject_id,
        class_type=class_type,
        data=data
    )


# ==========================================================
# 6. ВИДАЛЕННЯ ТИПУ ЗАНЯТТЯ
# ==========================================================

@router.delete(
    "/{class_type}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Видалення налаштування типу заняття",
    responses={
        409: {
            "model": ErrorResponse,
            "description": "Class type has scheduled classes"
        }
    }
)
def delete_subject_class_type(
    subject_id: UUID,
    class_type: ClassType,
    user_id: CurrentUserId
) -> Response:

    service.delete_subject_class_type(
        user_id=user_id,
        subject_id=subject_id,
        class_type=class_type
    )

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )
