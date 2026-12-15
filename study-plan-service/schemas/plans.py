
"""
Pydantic-схеми навчальних планів Study Plan Service.

Модуль забезпечує валідацію створення,
часткового оновлення та вихідних відповідей.
"""

from datetime import date, datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import AfterValidator, model_validator

from dictionaries import PLAN_TYPES

from schemas.common import (
    BaseSchema,
    ResponseSchema,
    TimestampSchema,
    PaginatedResponse,
    TitleString
)


# ==========================================================
# 1. ТИП НАВЧАЛЬНОГО ПЛАНУ
# ==========================================================

def validate_plan_type(value: str) -> str:
    """Перевірка типу навчального плану."""

    if value not in PLAN_TYPES:

        raise ValueError(
            "Invalid study plan type"
        )

    return value


PlanType = Annotated[
    str,
    AfterValidator(validate_plan_type)
]


# ==========================================================
# 2. СТВОРЕННЯ НАВЧАЛЬНОГО ПЛАНУ
# ==========================================================

class PlanCreate(BaseSchema):
    """Вхідні дані створення навчального плану."""

    plan_type: PlanType

    title: TitleString

    description: str | None = None

    start_date: date | None = None

    end_date: date | None = None


# ==========================================================
# 3. ЧАСТКОВЕ ОНОВЛЕННЯ
# ==========================================================

class PlanUpdate(BaseSchema):
    """Вхідні дані часткового оновлення плану."""

    plan_type: PlanType | None = None

    title: TitleString | None = None

    description: str | None = None

    start_date: date | None = None

    end_date: date | None = None

    @model_validator(mode="after")
    def validate_required_fields(self) -> Self:
        """Заборона NULL для обов'язкових полів."""

        for field in ("plan_type", "title"):

            if (
                field in self.model_fields_set
                and getattr(self, field) is None
            ):

                raise ValueError(
                    f"{field} cannot be null"
                )

        return self


# ==========================================================
# 4. СХЕМА ВІДПОВІДІ
# ==========================================================

class PlanResponse(TimestampSchema):
    """Повна інформація про навчальний план."""

    id: UUID

    user_id: UUID

    plan_type: PlanType

    title: TitleString

    description: str | None

    start_date: date | None

    end_date: date | None


# ==========================================================
# 5. СПИСОК НАВЧАЛЬНИХ ПЛАНІВ
# ==========================================================

PlanListResponse = PaginatedResponse[PlanResponse]


# ==========================================================
# 6. СХЕМИ ПОВ'ЯЗАНИХ РЕСУРСІВ НАВЧАЛЬНОГО ПЛАНУ
# ==========================================================

class PlanSubjectItem(ResponseSchema):
    """Дисципліна, пов'язана з навчальним планом."""

    id: UUID

    name: str

    short_name: str | None

    academic_year: str | None

    semester: int | None

    assessment_type: str | None


class PlanModuleItem(ResponseSchema):
    """Навчальний модуль у структурі плану."""

    id: UUID

    plan_id: UUID

    subject_id: UUID | None

    title: str

    description: str | None

    position: int


class PlanTaskItem(ResponseSchema):
    """Навчальне завдання у структурі плану."""

    id: UUID

    plan_id: UUID

    subject_id: UUID | None

    module_id: UUID | None

    task_type: str

    task_number: int | None

    title: str

    description: str | None


class PlanSessionItem(ResponseSchema):
    """Навчальна сесія у структурі плану."""

    id: UUID

    plan_id: UUID

    subject_id: UUID | None

    task_id: UUID | None

    session_type: str

    title: str

    description: str | None

    start_at: datetime

    end_at: datetime


class PlanEventItem(ResponseSchema):
    """Важлива подія у структурі плану."""

    id: UUID

    plan_id: UUID

    subject_id: UUID | None

    task_id: UUID | None

    class_id: UUID | None

    event_type: str

    title: str

    description: str | None

    event_date: date | None

    start_at: datetime | None

    end_at: datetime | None

    event_url: str | None


# ==========================================================
# 7. ПОВНА СТРУКТУРА НАВЧАЛЬНОГО ПЛАНУ
# ==========================================================

class PlanStructureResponse(ResponseSchema):
    """Навчальний план та його пов'язані ресурси."""

    plan: PlanResponse

    subjects: list[PlanSubjectItem]

    modules: list[PlanModuleItem]

    tasks: list[PlanTaskItem]

    sessions: list[PlanSessionItem]

    events: list[PlanEventItem]



# ==========================================================
# 8. ПРАВА ДОСТУПУ ДО СПІЛЬНОГО НАВЧАЛЬНОГО ПЛАНУ
# ==========================================================

class SharedPlanPermissions(ResponseSchema):
    """Права користувача до спільного навчального плану."""

    role: Literal["viewer", "commenter"]

    can_view: Literal[True] = True

    can_comment: bool

    can_edit: Literal[False] = False

    @model_validator(mode="after")
    def validate_permissions(self) -> Self:
        """Перевірка відповідності прав ролі користувача."""

        if self.can_comment != (self.role == "commenter"):
            raise ValueError(
                "Permissions do not match the access role"
            )

        return self


# ==========================================================
# 9. СПІЛЬНИЙ НАВЧАЛЬНИЙ ПЛАН
# ==========================================================

class SharedPlanResponse(PlanResponse):
    """Навчальний план, до якого надано спільний доступ."""

    access_id: UUID

    permissions: SharedPlanPermissions


# ==========================================================
# 10. СПИСОК СПІЛЬНИХ НАВЧАЛЬНИХ ПЛАНІВ
# ==========================================================

SharedPlanListResponse = PaginatedResponse[SharedPlanResponse]
