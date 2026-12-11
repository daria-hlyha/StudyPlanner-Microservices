
"""
REST API-маршрути навчальних планів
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
    CurrentAuthenticatedUser,
    Pagination
)

from schemas.common import ErrorResponse

from schemas.plans import (
    PlanType,
    PlanCreate,
    PlanUpdate,
    PlanResponse,
    PlanListResponse,
    PlanStructureResponse,
    SharedPlanListResponse
)

from services import plans as service


# ==========================================================
# 1. НАЛАШТУВАННЯ МАРШРУТИЗАТОРА
# ==========================================================

router = APIRouter(
    prefix="/plans",
    tags=["Plans"],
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
# 2. СТВОРЕННЯ НАВЧАЛЬНОГО ПЛАНУ
# ==========================================================

@router.post(
    "",
    response_model=PlanResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Створення навчального плану",
    responses={
        400: {
            "model": ErrorResponse,
            "description": "Invalid date range"
        }
    }
)
def create_plan(
    data: PlanCreate,
    user_id: CurrentUserId
):

    return service.create_plan(
        user_id=user_id,
        data=data
    )


# ==========================================================
# 3. ОТРИМАННЯ СПИСКУ ПЛАНІВ
# ==========================================================

@router.get(
    "",
    response_model=PlanListResponse,
    summary="Отримання списку навчальних планів"
)
def read_plans(
    user_id: CurrentUserId,
    pagination: Pagination,

    search: Annotated[
        str | None,
        Query(
            min_length=1,
            max_length=255,
            description="Пошук за назвою плану"
        )
    ] = None,

    plan_type: Annotated[
        PlanType | None,
        Query(
            description="Тип навчального плану"
        )
    ] = None
):

    return service.list_plans(
        user_id=user_id,
        pagination=pagination,
        search=search,
        plan_type=plan_type
    )



# ==========================================================
# 3.1. ОТРИМАННЯ СПІЛЬНИХ НАВЧАЛЬНИХ ПЛАНІВ
# ==========================================================

@router.get(
    "/shared",
    response_model=SharedPlanListResponse,
    summary="Отримання спільних навчальних планів"
)
def read_shared_plans(
    current_user: CurrentAuthenticatedUser,
    pagination: Pagination,

    search: Annotated[
        str | None,
        Query(
            min_length=1,
            max_length=255,
            description="Пошук за назвою плану"
        )
    ] = None,

    plan_type: Annotated[
        PlanType | None,
        Query(
            description="Тип навчального плану"
        )
    ] = None

) -> SharedPlanListResponse:
    """Отримання планів, до яких надано спільний доступ."""

    return service.list_shared_plans(
        user_id=current_user.user_id,
        token=current_user.token,
        pagination=pagination,
        search=search,
        plan_type=plan_type
    )




# ==========================================================
# 4. ОТРИМАННЯ ОКРЕМОГО ПЛАНУ
# ==========================================================

@router.get(
    "/{plan_id}",
    response_model=PlanResponse,
    summary="Отримання навчального плану",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "Study plan not found"
        }
    }
)
def read_plan(
    plan_id: UUID,
    current_user: CurrentAuthenticatedUser
) -> PlanResponse:
    """Отримання навчального плану за ідентифікатором."""

    return service.get_plan(
        user_id=current_user.user_id,
        plan_id=plan_id,
        token=current_user.token
    )


# ==========================================================
# 5. ЧАСТКОВЕ ОНОВЛЕННЯ ПЛАНУ
# ==========================================================

@router.patch(
    "/{plan_id}",
    response_model=PlanResponse,
    summary="Оновлення навчального плану",
    responses={
        400: {
            "model": ErrorResponse,
            "description": "Invalid update request"
        },
        404: {
            "model": ErrorResponse,
            "description": "Study plan not found"
        }
    }
)
def update_plan(
    plan_id: UUID,
    data: PlanUpdate,
    user_id: CurrentUserId
):

    return service.update_plan(
        user_id=user_id,
        plan_id=plan_id,
        data=data
    )


# ==========================================================
# 6. ВИДАЛЕННЯ НАВЧАЛЬНОГО ПЛАНУ
# ==========================================================

@router.delete(
    "/{plan_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Видалення навчального плану",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "Study plan not found"
        },
        409: {
            "model": ErrorResponse,
            "description": "Study plan has related resources"
        }
    }
)
def delete_plan(
    plan_id: UUID,
    user_id: CurrentUserId
) -> Response:
    """Безпечне видалення власного навчального плану."""

    service.delete_plan(
        user_id=user_id,
        plan_id=plan_id
    )

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )


# ==========================================================
# 7. ОТРИМАННЯ СТРУКТУРИ НАВЧАЛЬНОГО ПЛАНУ
# ==========================================================

@router.get(
    "/{plan_id}/structure",
    response_model=PlanStructureResponse,
    summary="Отримання структури навчального плану",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "Study plan not found"
        }
    }
)
def read_plan_structure(
    plan_id: UUID,
    current_user: CurrentAuthenticatedUser
) -> PlanStructureResponse:
    """Отримання структури навчального плану."""

    return service.get_plan_structure(
        user_id=current_user.user_id,
        plan_id=plan_id,
        token=current_user.token
    )