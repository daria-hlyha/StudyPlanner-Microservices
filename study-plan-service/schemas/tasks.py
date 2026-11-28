
"""
Pydantic-схеми навчальних завдань Study Plan Service.
"""

from typing import Annotated, Self
from uuid import UUID

from pydantic import AfterValidator, model_validator

from dictionaries import TASK_TYPES

from schemas.common import (
    BaseSchema,
    ResponseSchema,
    TimestampSchema,
    PaginatedResponse,
    TitleString,
    PositiveSmallInt
)


# ==========================================================
# 1. ТИП НАВЧАЛЬНОГО ЗАВДАННЯ
# ==========================================================

def validate_task_type(value: str) -> str:

    if value not in TASK_TYPES:
        raise ValueError("Invalid task type")

    return value


TaskType = Annotated[
    str,
    AfterValidator(validate_task_type)
]


# ==========================================================
# 2. СТВОРЕННЯ НАВЧАЛЬНОГО ЗАВДАННЯ
# ==========================================================

class TaskCreate(BaseSchema):
    """Вхідні дані створення навчального завдання."""

    subject_id: UUID | None = None

    plan_id: UUID | None = None

    module_id: UUID | None = None

    task_type: TaskType

    task_number: PositiveSmallInt | None = None

    title: TitleString

    description: str | None = None


# ==========================================================
# 3. ЧАСТКОВЕ ОНОВЛЕННЯ
# ==========================================================

class TaskUpdate(BaseSchema):
    """Вхідні дані часткового оновлення завдання."""

    subject_id: UUID | None = None

    plan_id: UUID | None = None

    module_id: UUID | None = None

    task_type: TaskType | None = None

    task_number: PositiveSmallInt | None = None

    title: TitleString | None = None

    description: str | None = None

    @model_validator(mode="after")
    def validate_required_fields(self) -> Self:

        for field in ("task_type", "title"):

            if (
                field in self.model_fields_set
                and getattr(self, field) is None
            ):
                raise ValueError(
                    f"{field} cannot be null"
                )

        return self


# ==========================================================
# 4. БЕЗПОСЕРЕДНІ ЗВ'ЯЗКИ ЗАВДАННЯ
# ==========================================================

class TaskDirectLinks(ResponseSchema):
    """Зв'язки, які безпосередньо зберігаються в PostgreSQL."""

    subject_id: UUID | None

    plan_id: UUID | None

    module_id: UUID | None


# ==========================================================
# 5. СХЕМИ ВІДПОВІДЕЙ
# ==========================================================

class TaskResponse(TimestampSchema):
    """Завдання з фактичним навчальним контекстом."""

    id: UUID

    user_id: UUID

    subject_id: UUID | None

    plan_id: UUID | None

    module_id: UUID | None

    task_type: TaskType

    task_number: PositiveSmallInt | None

    title: TitleString

    description: str | None

    direct_links: TaskDirectLinks


TaskListResponse = PaginatedResponse[TaskResponse]
