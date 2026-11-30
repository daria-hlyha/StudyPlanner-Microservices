
"""
Pydantic-схеми важливих подій Study Plan Service.
"""

from datetime import date
from typing import Annotated, Self
from uuid import UUID

from pydantic import AfterValidator, model_validator

from dictionaries import EVENT_TYPES
from schemas.classes import MeetingUrl

from schemas.common import (
    BaseSchema,
    ResponseSchema,
    TimestampSchema,
    PaginatedResponse,
    TitleString,
    AwareDateTime
)


# ==========================================================
# 1. ТИП ВАЖЛИВОЇ ПОДІЇ
# ==========================================================

def validate_event_type(value: str) -> str:

    if value not in EVENT_TYPES:
        raise ValueError("Invalid event type")

    return value


EventType = Annotated[
    str,
    AfterValidator(validate_event_type)
]


# ==========================================================
# 2. СТВОРЕННЯ ВАЖЛИВОЇ ПОДІЇ
# ==========================================================

class EventCreate(BaseSchema):

    subject_id: UUID | None = None
    plan_id: UUID | None = None
    task_id: UUID | None = None
    class_id: UUID | None = None

    event_type: EventType
    title: TitleString
    description: str | None = None

    event_date: date | None = None
    start_at: AwareDateTime | None = None
    end_at: AwareDateTime | None = None

    event_url: MeetingUrl | None = None


# ==========================================================
# 3. ЧАСТКОВЕ ОНОВЛЕННЯ
# ==========================================================

class EventUpdate(BaseSchema):

    subject_id: UUID | None = None
    plan_id: UUID | None = None
    task_id: UUID | None = None
    class_id: UUID | None = None

    event_type: EventType | None = None
    title: TitleString | None = None
    description: str | None = None

    event_date: date | None = None
    start_at: AwareDateTime | None = None
    end_at: AwareDateTime | None = None

    event_url: MeetingUrl | None = None

    @model_validator(mode="after")
    def validate_required_fields(self) -> Self:

        for field in ("event_type", "title"):

            if (
                field in self.model_fields_set
                and getattr(self, field) is None
            ):

                raise ValueError(f"{field} cannot be null")

        return self


# ==========================================================
# 4. БЕЗПОСЕРЕДНІ ЗВ'ЯЗКИ
# ==========================================================

class EventDirectLinks(ResponseSchema):

    subject_id: UUID | None
    plan_id: UUID | None
    task_id: UUID | None
    class_id: UUID | None


# ==========================================================
# 5. СХЕМИ ВІДПОВІДЕЙ
# ==========================================================

class EventResponse(TimestampSchema):

    id: UUID
    user_id: UUID

    subject_id: UUID | None
    plan_id: UUID | None
    task_id: UUID | None
    class_id: UUID | None

    event_type: EventType
    title: TitleString
    description: str | None

    event_date: date | None
    start_at: AwareDateTime | None
    end_at: AwareDateTime | None

    event_url: str | None

    direct_links: EventDirectLinks


EventListResponse = PaginatedResponse[EventResponse]
