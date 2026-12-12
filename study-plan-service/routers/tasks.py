
"""
REST API-маршрути навчальних завдань.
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

from schemas.tasks import (
    TaskType,
    TaskCreate,
    TaskUpdate,
    TaskResponse,
    TaskListResponse
)

from services import tasks as service


# ==========================================================
# 1. НАЛАШТУВАННЯ МАРШРУТИЗАТОРА
# ==========================================================

router = APIRouter(
    prefix="/tasks",
    tags=["Tasks"],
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
# 2. СТВОРЕННЯ НАВЧАЛЬНОГО ЗАВДАННЯ
# ==========================================================

@router.post(
    "",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Створення навчального завдання",
    responses={
        400: {
            "model": ErrorResponse,
            "description": "Invalid task context"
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
def create_task(
    data: TaskCreate,
    user_id: CurrentUserId
):

    return service.create_task(
        user_id=user_id,
        data=data
    )


# ==========================================================
# 3. ОТРИМАННЯ СПИСКУ НАВЧАЛЬНИХ ЗАВДАНЬ
# ==========================================================

@router.get(
    "",
    response_model=TaskListResponse,
    summary="Отримання списку навчальних завдань",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "Resource not found"
        }
    }
)

def read_tasks(
    current_user: CurrentAuthenticatedUser,
    pagination: Pagination,

    plan_id: UUID | None = None,

    subject_id: UUID | None = None,

    module_id: UUID | None = None,

    task_type: Annotated[
        TaskType | None,
        Query(description="Тип навчального завдання")
    ] = None,

    search: Annotated[
        str | None,
        Query(
            min_length=1,
            max_length=255,
            description="Пошук за назвою завдання"
        )
    ] = None
):

    return service.list_tasks(
        user_id=current_user.user_id,
        pagination=pagination,
        plan_id=plan_id,
        subject_id=subject_id,
        module_id=module_id,
        task_type=task_type,
        search=search,
        token=current_user.token
    )

# ==========================================================
# 4. ОТРИМАННЯ ОКРЕМОГО ЗАВДАННЯ
# ==========================================================

@router.get(
    "/{task_id}",
    response_model=TaskResponse,
    summary="Отримання навчального завдання",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "Study task not found"
        }
    }
)
def read_task(
    task_id: UUID,
    current_user: CurrentAuthenticatedUser
):

    return service.get_task(
        user_id=current_user.user_id,
        task_id=task_id,
        token=current_user.token
    )

# ==========================================================
# 5. ЧАСТКОВЕ ОНОВЛЕННЯ
# ==========================================================

@router.patch(
    "/{task_id}",
    response_model=TaskResponse,
    summary="Оновлення навчального завдання",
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
def update_task(
    task_id: UUID,
    data: TaskUpdate,
    user_id: CurrentUserId
):

    return service.update_task(
        user_id=user_id,
        task_id=task_id,
        data=data
    )


# ==========================================================
# 6. ВИДАЛЕННЯ НАВЧАЛЬНОГО ЗАВДАННЯ
# ==========================================================

@router.delete(
    "/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Видалення навчального завдання",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "Study task not found"
        },
        409: {
            "model": ErrorResponse,
            "description": "Resource conflict"
        }
    }
)
def delete_task(
    task_id: UUID,
    user_id: CurrentUserId
) -> Response:

    service.delete_task(
        user_id=user_id,
        task_id=task_id
    )

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )
