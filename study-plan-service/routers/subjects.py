
"""
REST API-маршрути навчальних дисциплін
Study Plan Service.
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

from schemas.common import ErrorResponse

from schemas.subjects import (
    SubjectCreate,
    SubjectUpdate,
    SubjectResponse,
    SubjectListResponse,
    AcademicYear,
    AssessmentType
)

from services import subjects as service


# ==========================================================
# 1. НАЛАШТУВАННЯ МАРШРУТИЗАТОРА
# ==========================================================

router = APIRouter(
    prefix="/subjects",
    tags=["Subjects"],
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
# 2. СТВОРЕННЯ ДИСЦИПЛІНИ
# ==========================================================

@router.post(
    "",
    response_model=SubjectResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Створення навчальної дисципліни"
)
def create_subject(
    data: SubjectCreate,
    user_id: CurrentUserId
):
    """Створення дисципліни поточного користувача."""

    return service.create_subject(
        user_id=user_id,
        data=data
    )


# ==========================================================
# 3. ОТРИМАННЯ СПИСКУ ДИСЦИПЛІН
# ==========================================================

@router.get(
    "",
    response_model=SubjectListResponse,
    summary="Отримання списку навчальних дисциплін"
)
def read_subjects(
    user_id: CurrentUserId,
    pagination: Pagination,

    search: Annotated[
        str | None,
        Query(
            min_length=1,
            max_length=255,
            description="Пошук за назвою дисципліни"
        )
    ] = None,

    academic_year: Annotated[
        AcademicYear | None,
        Query(
            description="Навчальний рік"
        )
    ] = None,

    semester: Annotated[
        int | None,
        Query(
            ge=1,
            le=32767,
            description="Номер семестру"
        )
    ] = None,

    assessment_type: Annotated[
        AssessmentType | None,
        Query(
            description="Тип підсумкового контролю"
        )
    ] = None
):
    """Отримання власних дисциплін із фільтрацією."""

    return service.list_subjects(
        user_id=user_id,
        pagination=pagination,
        search=search,
        academic_year=academic_year,
        semester=semester,
        assessment_type=assessment_type
    )


# ==========================================================
# 4. ОТРИМАННЯ ОКРЕМОЇ ДИСЦИПЛІНИ
# ==========================================================

@router.get(
    "/{subject_id}",
    response_model=SubjectResponse,
    summary="Отримання навчальної дисципліни",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "Subject not found"
        }
    }
)
def read_subject(
    subject_id: UUID,
    user_id: CurrentUserId
):
    """Отримання дисципліни за ідентифікатором."""

    return service.get_subject(
        user_id=user_id,
        subject_id=subject_id
    )


# ==========================================================
# 5. ЧАСТКОВЕ ОНОВЛЕННЯ ДИСЦИПЛІНИ
# ==========================================================

@router.patch(
    "/{subject_id}",
    response_model=SubjectResponse,
    summary="Оновлення навчальної дисципліни",
    responses={
        400: {
            "model": ErrorResponse,
            "description": "Invalid update request"
        },
        404: {
            "model": ErrorResponse,
            "description": "Subject not found"
        }
    }
)
def update_subject(
    subject_id: UUID,
    data: SubjectUpdate,
    user_id: CurrentUserId
):
    """Часткове оновлення дисципліни користувача."""

    return service.update_subject(
        user_id=user_id,
        subject_id=subject_id,
        data=data
    )


# ==========================================================
# 6. ВИДАЛЕННЯ ДИСЦИПЛІНИ
# ==========================================================

@router.delete(
    "/{subject_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Видалення навчальної дисципліни",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "Subject not found"
        },
        409: {
            "model": ErrorResponse,
            "description": "Subject has related resources"
        }
    }
)
def delete_subject(
    subject_id: UUID,
    user_id: CurrentUserId
) -> Response:
    """Видалення власної навчальної дисципліни."""

    service.delete_subject(
        user_id=user_id,
        subject_id=subject_id
    )

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )
