
"""
Pydantic-схеми навчальних сесій Study Plan Service.
"""

from typing import Annotated, Self
from uuid import UUID

from pydantic import AfterValidator, model_validator

from dictionaries import SESSION_TYPES

from schemas.common import (
    BaseSchema,
    ResponseSchema,
    TimestampSchema,
    PaginatedResponse,
    TitleString,
    AwareDateTime
)


# ==========================================================
# 1. ТИП НАВЧАЛЬНОЇ СЕСІЇ
# ==========================================================

def validate_session_type(value: str) -> str:

    if value not in SESSION_TYPES:
        raise ValueError("Invalid session type")

    return value


SessionType = Annotated[
    str,
    AfterValidator(validate_session_type)
]


# ==========================================================
# 2. СТВОРЕННЯ НАВЧАЛЬНОЇ СЕСІЇ
# ==========================================================

class SessionCreate(BaseSchema):
    """Вхідні дані створення навчальної сесії."""

    subject_id: UUID | None = None
    plan_id: UUID | None = None
    task_id: UUID | None = None

    session_type: SessionType
    title: TitleString
    description: str | None = None

    start_at: AwareDateTime
    end_at: AwareDateTime


# ==========================================================
# 3. ЧАСТКОВЕ ОНОВЛЕННЯ
# ==========================================================

class SessionUpdate(BaseSchema):
    """Часткове оновлення навчальної сесії."""

    subject_id: UUID | None = None
    plan_id: UUID | None = None
    task_id: UUID | None = None

    session_type: SessionType | None = None
    title: TitleString | None = None
    description: str | None = None

    start_at: AwareDateTime | None = None
    end_at: AwareDateTime | None = None

    @model_validator(mode="after")
    def validate_required_fields(self) -> Self:

        required_fields = (
            "session_type",
            "title",
            "start_at",
            "end_at"
        )

        for field in required_fields:

            if (
                field in self.model_fields_set
                and getattr(self, field) is None
            ):
                raise ValueError(f"{field} cannot be null")

        return self


# ==========================================================
# 4. БЕЗПОСЕРЕДНІ ЗВ'ЯЗКИ СЕСІЇ
# ==========================================================

class SessionDirectLinks(ResponseSchema):
    """Зв'язки, які безпосередньо зберігаються у БД."""

    subject_id: UUID | None
    plan_id: UUID | None
    task_id: UUID | None


# ==========================================================
# 5. СХЕМИ ВІДПОВІДЕЙ
# ==========================================================

class SessionResponse(TimestampSchema):
    """Навчальна сесія з фактичним навчальним контекстом."""

    id: UUID
    user_id: UUID

    subject_id: UUID | None
    plan_id: UUID | None
    task_id: UUID | None

    session_type: SessionType
    title: TitleString
    description: str | None

    start_at: AwareDateTime
    end_at: AwareDateTime

    direct_links: SessionDirectLinks


SessionListResponse = PaginatedResponse[SessionResponse]
