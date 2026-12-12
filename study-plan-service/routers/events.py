
"""
REST API-маршрути важливих подій.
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

from schemas.events import (
    EventType,
    EventCreate,
    EventUpdate,
    EventResponse,
    EventListResponse
)

from services import events as service

from schemas.calendar import CalendarTimezone


# ==========================================================
# 1. НАЛАШТУВАННЯ МАРШРУТИЗАТОРА
# ==========================================================

router = APIRouter(
    prefix="/events",
    tags=["Events"],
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
# 2. СТВОРЕННЯ ВАЖЛИВОЇ ПОДІЇ
# ==========================================================

@router.post(
    "",
    response_model=EventResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Створення важливої події",
    responses={
        400: {
            "model": ErrorResponse,
            "description": "Invalid event context or time"
        },
        409: {
            "model": ErrorResponse,
            "description": "Resource conflict"
        }
    }
)
def create_event(
    data: EventCreate,
    user_id: CurrentUserId
):

    return service.create_event(
        user_id=user_id,
        data=data
    )


# ==========================================================
# 3. ОТРИМАННЯ СПИСКУ ВАЖЛИВИХ ПОДІЙ
# ==========================================================

@router.get(
    "",
    response_model=EventListResponse,
    summary="Отримання списку важливих подій",
    responses={
        400: {
            "model": ErrorResponse,
            "description": "Invalid time interval"
        }
    }
)

def read_events(
    current_user: CurrentAuthenticatedUser,
    pagination: Pagination,

    plan_id: UUID | None = None,
    subject_id: UUID | None = None,
    task_id: UUID | None = None,
    class_id: UUID | None = None,
    module_id: UUID | None = None,

    event_type: Annotated[
        EventType | None,
        Query(description="Тип важливої події")
    ] = None,

    date_from: Annotated[
        AwareDateTime | None,
        Query(description="Початок часового інтервалу")
    ] = None,

    date_to: Annotated[
        AwareDateTime | None,
        Query(description="Кінець часового інтервалу")
    ] = None,

    timezone: Annotated[
        CalendarTimezone,
        Query(description="Часовий пояс IANA")
    ] = "Europe/Kyiv",

    search: Annotated[
        str | None,
        Query(
            min_length=1,
            max_length=255,
            description="Пошук за назвою та описом"
        )
    ] = None
):

    return service.list_events(
        user_id=current_user.user_id,
        pagination=pagination,
        plan_id=plan_id,
        subject_id=subject_id,
        task_id=task_id,
        class_id=class_id,
        module_id=module_id,
        event_type=event_type,
        date_from=date_from,
        date_to=date_to,
        search=search,
        timezone_name=timezone,
        token=current_user.token
    )

# ==========================================================
# 4. ОТРИМАННЯ ОКРЕМОЇ ВАЖЛИВОЇ ПОДІЇ
# ==========================================================

@router.get(
    "/{event_id}",
    response_model=EventResponse,
    summary="Отримання важливої події"
)

def read_event(
    event_id: UUID,
    current_user: CurrentAuthenticatedUser
):

    return service.get_event(
        user_id=current_user.user_id,
        event_id=event_id,
        token=current_user.token
    )


# ==========================================================
# 5. ЧАСТКОВЕ ОНОВЛЕННЯ
# ==========================================================

@router.patch(
    "/{event_id}",
    response_model=EventResponse,
    summary="Оновлення важливої події",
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
def update_event(
    event_id: UUID,
    data: EventUpdate,
    user_id: CurrentUserId
):

    return service.update_event(
        user_id=user_id,
        event_id=event_id,
        data=data
    )


# ==========================================================
# 6. ВИДАЛЕННЯ ВАЖЛИВОЇ ПОДІЇ
# ==========================================================

@router.delete(
    "/{event_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Видалення важливої події",
    responses={
        409: {
            "model": ErrorResponse,
            "description": "Resource conflict"
        }
    }
)
def delete_event(
    event_id: UUID,
    user_id: CurrentUserId
) -> Response:

    service.delete_event(
        user_id=user_id,
        event_id=event_id
    )

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )
