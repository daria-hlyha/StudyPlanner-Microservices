
"""
REST API навчального календаря Study Plan Service.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from dependencies import CurrentUserId

from schemas.common import ErrorResponse, AwareDateTime

from schemas.subject_class_types import ClassType
from schemas.classes import EducationFormat
from schemas.sessions import SessionType
from schemas.events import EventType

from schemas.calendar import (
    CalendarItemType,
    CalendarTimezone,
    CalendarResponse
)

from services import calendar as service


# ==========================================================
# 1. НАЛАШТУВАННЯ МАРШРУТИЗАТОРА
# ==========================================================

router = APIRouter(
    prefix="/calendar",
    tags=["Calendar"],
    responses={
        400: {
            "model": ErrorResponse,
            "description": "Invalid calendar interval or size"
        },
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
# 2. ОТРИМАННЯ НАВЧАЛЬНОГО КАЛЕНДАРЯ
# ==========================================================

@router.get(
    "",
    response_model=CalendarResponse,
    summary="Отримання навчального календаря"
)
def read_calendar(
    user_id: CurrentUserId,

    date_from: Annotated[
        AwareDateTime,
        Query(description="Початок часового інтервалу")
    ],

    date_to: Annotated[
        AwareDateTime,
        Query(description="Кінець часового інтервалу")
    ],

    timezone: Annotated[
        CalendarTimezone,
        Query(description="Часовий пояс IANA")
    ] = "Europe/Kyiv",

    item_type: Annotated[
        list[CalendarItemType] | None,
        Query(description="Категорії елементів календаря")
    ] = None,

    plan_id: UUID | None = None,
    subject_id: UUID | None = None,
    module_id: UUID | None = None,
    task_id: UUID | None = None,
    class_id: UUID | None = None,

    class_type: Annotated[
        ClassType | None,
        Query(description="Тип навчального заняття")
    ] = None,

    session_type: Annotated[
        SessionType | None,
        Query(description="Тип навчальної сесії")
    ] = None,

    event_type: Annotated[
        EventType | None,
        Query(description="Тип важливої події")
    ] = None,

    education_format: Annotated[
        EducationFormat | None,
        Query(description="Формат навчання")
    ] = None,

    search: Annotated[
        str | None,
        Query(
            min_length=1,
            max_length=255,
            description="Пошук елементів календаря"
        )
    ] = None
):

    return service.get_calendar(
        user_id=user_id,
        date_from=date_from,
        date_to=date_to,
        timezone_name=timezone,
        item_types=item_type,
        plan_id=plan_id,
        subject_id=subject_id,
        module_id=module_id,
        task_id=task_id,
        class_id=class_id,
        class_type=class_type,
        session_type=session_type,
        event_type=event_type,
        education_format=education_format,
        search=search
    )
