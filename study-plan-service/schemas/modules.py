
"""
Pydantic-схеми навчальних модулів Study Plan Service.
"""

from typing import Self
from uuid import UUID

from pydantic import Field, model_validator

from schemas.common import (
    BaseSchema,
    TimestampSchema,
    PaginatedResponse,
    TitleString,
    PositiveSmallInt
)


# ==========================================================
# 1. СТВОРЕННЯ НАВЧАЛЬНОГО МОДУЛЯ
# ==========================================================

class ModuleCreate(BaseSchema):
    """Вхідні дані створення навчального модуля."""

    plan_id: UUID

    subject_id: UUID | None = None

    title: TitleString

    description: str | None = None


# ==========================================================
# 2. ЧАСТКОВЕ ОНОВЛЕННЯ
# ==========================================================

class ModuleUpdate(BaseSchema):
    """Оновлення назви та опису модуля."""

    title: TitleString | None = None

    description: str | None = None

    @model_validator(mode="after")
    def validate_required_fields(self) -> Self:

        if (
            "title" in self.model_fields_set
            and self.title is None
        ):

            raise ValueError(
                "Module title cannot be null"
            )

        return self


# ==========================================================
# 3. ЗМІНА ПОРЯДКУ МОДУЛІВ
# ==========================================================

class ModuleReorder(BaseSchema):
    """Новий порядок усіх модулів відповідної групи."""

    plan_id: UUID

    subject_id: UUID | None

    module_ids: list[UUID] = Field(
        min_length=1,
        max_length=32767
    )

    @model_validator(mode="after")
    def validate_unique_ids(self) -> Self:

        if len(self.module_ids) != len(set(self.module_ids)):

            raise ValueError(
                "Module identifiers must be unique"
            )

        return self


# ==========================================================
# 4. СХЕМИ ВІДПОВІДЕЙ
# ==========================================================

class ModuleResponse(TimestampSchema):
    """Повна інформація про навчальний модуль."""

    id: UUID

    plan_id: UUID

    subject_id: UUID | None

    title: TitleString

    description: str | None

    position: PositiveSmallInt


ModuleListResponse = PaginatedResponse[
    ModuleResponse
]
