
"""
Pydantic-схеми навчальних дисциплін Study Plan Service.

Модуль забезпечує валідацію вхідних даних,
часткового оновлення та вихідних HTTP-відповідей.
"""

from typing import Annotated, Self
from uuid import UUID

from pydantic import (
    AfterValidator,
    StringConstraints,
    model_validator
)

from dictionaries import ASSESSMENT_TYPES

from schemas.common import (
    BaseSchema,
    TimestampSchema,
    PaginatedResponse,
    TitleString,
    PositiveSmallInt
)


# ==========================================================
# 1. ДОПОМІЖНІ ТИПИ ДАНИХ
# ==========================================================

# Скорочена назва дисципліни
ShortNameString = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=50
    )
]


def validate_academic_year(value: str) -> str:
    """Перевірка послідовності років навчального року."""

    start_year, end_year = map(
        int,
        value.split("/")
    )

    if end_year != start_year + 1:
        raise ValueError(
            "Academic year must contain consecutive years"
        )

    return value


AcademicYear = Annotated[
    str,
    StringConstraints(
        pattern=r"^[0-9]{4}/[0-9]{4}$"
    ),
    AfterValidator(validate_academic_year)
]


def validate_assessment_type(value: str) -> str:
    """Перевірка типу підсумкового контролю."""

    if value not in ASSESSMENT_TYPES:
        raise ValueError(
            "Invalid assessment type"
        )

    return value


AssessmentType = Annotated[
    str,
    AfterValidator(validate_assessment_type)
]


# ==========================================================
# 2. СХЕМА СТВОРЕННЯ ДИСЦИПЛІНИ
# ==========================================================

class SubjectCreate(BaseSchema):
    """Вхідні дані для створення навчальної дисципліни."""

    name: TitleString

    short_name: ShortNameString | None = None

    description: str | None = None

    academic_year: AcademicYear | None = None

    semester: PositiveSmallInt | None = None

    assessment_type: AssessmentType | None = None


# ==========================================================
# 3. СХЕМА ЧАСТКОВОГО ОНОВЛЕННЯ
# ==========================================================

class SubjectUpdate(BaseSchema):
    """Вхідні дані для часткового оновлення дисципліни."""

    name: TitleString | None = None

    short_name: ShortNameString | None = None

    description: str | None = None

    academic_year: AcademicYear | None = None

    semester: PositiveSmallInt | None = None

    assessment_type: AssessmentType | None = None

    @model_validator(mode="after")
    def validate_required_fields(self) -> Self:
        """Заборона явного NULL для обов'язкової назви."""

        if (
            "name" in self.model_fields_set
            and self.name is None
        ):
            raise ValueError(
                "Subject name cannot be null"
            )

        return self


# ==========================================================
# 4. СХЕМА ВІДПОВІДІ
# ==========================================================

class SubjectResponse(TimestampSchema):
    """Повна інформація про навчальну дисципліну."""

    id: UUID

    user_id: UUID

    name: TitleString

    short_name: ShortNameString | None

    description: str | None

    academic_year: AcademicYear | None

    semester: PositiveSmallInt | None

    assessment_type: AssessmentType | None


# ==========================================================
# 5. СХЕМА СПИСКУ ДИСЦИПЛІН
# ==========================================================

SubjectListResponse = PaginatedResponse[SubjectResponse]
