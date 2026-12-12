
"""
REST API-маршрути зв'язків навчальних
планів із дисциплінами.
"""

from uuid import UUID

from fastapi import (
    APIRouter,
    Response,
    status
)

from dependencies import (
    CurrentUserId,
    CurrentAuthenticatedUser,
    Pagination
)

from schemas.common import ErrorResponse

from schemas.plan_subjects import (
    PlanSubjectCreate,
    PlanSubjectResponse,
    PlanSubjectListResponse
)

from services import plan_subjects as service


# ==========================================================
# 1. НАЛАШТУВАННЯ МАРШРУТИЗАТОРА
# ==========================================================

router = APIRouter(
    prefix="/plans/{plan_id}/subjects",
    tags=["Plan Subjects"],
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
# 2. ОТРИМАННЯ ДИСЦИПЛІН НАВЧАЛЬНОГО ПЛАНУ
# ==========================================================

@router.get(
    "",
    response_model=PlanSubjectListResponse,
    summary="Отримання дисциплін навчального плану"
)


def read_plan_subjects(
    plan_id: UUID,
    current_user: CurrentAuthenticatedUser,
    pagination: Pagination
):

    return service.list_plan_subjects(
        user_id=current_user.user_id,
        plan_id=plan_id,
        pagination=pagination,
        token=current_user.token
    )


# ==========================================================
# 3. ДОДАВАННЯ ДИСЦИПЛІНИ ДО НАВЧАЛЬНОГО ПЛАНУ
# ==========================================================

@router.post(
    "",
    response_model=PlanSubjectResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Додавання дисципліни до навчального плану",
    responses={
        409: {
            "model": ErrorResponse,
            "description": "Subject already assigned"
        }
    }
)
def add_plan_subject(
    plan_id: UUID,
    data: PlanSubjectCreate,
    user_id: CurrentUserId
):

    return service.add_plan_subject(
        user_id=user_id,
        plan_id=plan_id,
        subject_id=data.subject_id
    )


# ==========================================================
# 4. ВИДАЛЕННЯ ДИСЦИПЛІНИ З НАВЧАЛЬНОГО ПЛАНУ
# ==========================================================

@router.delete(
    "/{subject_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Видалення дисципліни з навчального плану",
    responses={
        409: {
            "model": ErrorResponse,
            "description": "Subject has related resources"
        }
    }
)
def delete_plan_subject(
    plan_id: UUID,
    subject_id: UUID,
    user_id: CurrentUserId
) -> Response:

    service.delete_plan_subject(
        user_id=user_id,
        plan_id=plan_id,
        subject_id=subject_id
    )

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )
