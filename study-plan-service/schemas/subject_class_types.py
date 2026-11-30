
"""
Pydantic-схеми типів навчальних занять дисципліни.
"""

from typing import Annotated
from uuid import UUID

from pydantic import AfterValidator

from dictionaries import CLASS_TYPES

from schemas.common import (
    BaseSchema,
    ResponseSchema,
    PositiveSmallInt,
    PaginatedResponse
)


# ==========================================================
# 1. ТИП НАВЧАЛЬНОГО ЗАНЯТТЯ
# ==========================================================

def validate_class_type(value: str) -> str:
    """Перевірка типу заняття за предметним довідником."""

    if value not in CLASS_TYPES:

        raise ValueError(
            "Invalid class type"
        )

    return value


ClassType = Annotated[
    str,
    AfterValidator(validate_class_type)
]


# ==========================================================
# 2. СТВОРЕННЯ ТИПУ ЗАНЯТТЯ
# ==========================================================

class SubjectClassTypeCreate(BaseSchema):
    """Вхідні дані налаштування типу заняття."""

    class_type: ClassType

    total_classes: PositiveSmallInt | None = None


# ==========================================================
# 3. ЧАСТКОВЕ ОНОВЛЕННЯ
# ==========================================================

class SubjectClassTypeUpdate(BaseSchema):
    """Оновлення загальної кількості занять."""

    total_classes: PositiveSmallInt | None = None


# ==========================================================
# 4. СХЕМИ ВІДПОВІДЕЙ
# ==========================================================

class SubjectClassTypeResponse(ResponseSchema):
    """Інформація про налаштований тип заняття."""

    subject_id: UUID

    class_type: ClassType

    total_classes: PositiveSmallInt | None


SubjectClassTypeListResponse = PaginatedResponse[
    SubjectClassTypeResponse
]
