
"""
Pydantic-схеми навчального календаря Study Plan Service.
"""

from datetime import date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import AfterValidator, Field

from schemas.common import ResponseSchema, AwareDateTime


# ==========================================================
# 1. ДОПОМІЖНІ ТИПИ
# ==========================================================

CalendarItemType = Literal["class", "session", "event"]


def validate_timezone(value: str) -> str:
    """Перевірка часового поясу IANA."""

    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValueError("Invalid timezone") from None

    return value


CalendarTimezone = Annotated[
    str,
    AfterValidator(validate_timezone)
]


# ==========================================================
# 2. ЕЛЕМЕНТ НАВЧАЛЬНОГО КАЛЕНДАРЯ
# ==========================================================

class CalendarItem(ResponseSchema):
    """Уніфіковане представлення навчальної активності."""

    id: UUID
    item_type: CalendarItemType

    type_code: str
    type_label: str

    title: str
    description: str | None

    subject_id: UUID | None
    subject_name: str | None

    plan_id: UUID | None
    module_id: UUID | None
    task_id: UUID | None
    class_id: UUID | None

    date: date
    weekday: str

    all_day: bool

    start_at: AwareDateTime | None
    end_at: AwareDateTime | None

    duration_minutes: float | None

    details: dict[str, Any] = Field(default_factory=dict)

    related_events: list["CalendarItem"] = Field(
        default_factory=list
    )


# ==========================================================
# 3. ЗАГАЛЬНА ВІДПОВІДЬ КАЛЕНДАРЯ
# ==========================================================

class CalendarResponse(ResponseSchema):

    date_from: AwareDateTime
    date_to: AwareDateTime

    timezone: CalendarTimezone

    total: int

    class_count: int
    session_count: int
    event_count: int

    grouped_event_count: int

    items: list[CalendarItem]
