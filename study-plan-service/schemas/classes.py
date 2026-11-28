
"""
Pydantic-схеми навчальних занять Study Plan Service.
"""

from typing import Annotated, Self
from uuid import UUID

from pydantic import (
    AfterValidator,
    StringConstraints,
    HttpUrl,
    model_validator
)

from dictionaries import EDUCATION_FORMATS

from schemas.subject_class_types import ClassType

from schemas.common import (
    BaseSchema,
    TimestampSchema,
    PaginatedResponse,
    PositiveSmallInt,
    AwareDateTime
)


# ==========================================================
# 1. ДОПОМІЖНІ ТИПИ ДАНИХ
# ==========================================================

def validate_education_format(value: str) -> str:

    if value not in EDUCATION_FORMATS:
        raise ValueError("Invalid education format")

    return value


EducationFormat = Annotated[
    str,
    AfterValidator(validate_education_format)
]


TeacherString = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=255
    )
]


ClassroomString = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=100
    )
]


def validate_meeting_url(value: str) -> str:

    HttpUrl(value)

    return value


MeetingUrl = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=2083
    ),
    AfterValidator(validate_meeting_url)
]


# ==========================================================
# 2. СТВОРЕННЯ НАВЧАЛЬНОГО ЗАНЯТТЯ
# ==========================================================

class ClassCreate(BaseSchema):

    subject_id: UUID

    class_type: ClassType

    class_number: PositiveSmallInt | None = None

    education_format: EducationFormat | None = None

    start_at: AwareDateTime

    end_at: AwareDateTime

    teacher: TeacherString | None = None

    classroom: ClassroomString | None = None

    meeting_url: MeetingUrl | None = None

    description: str | None = None


# ==========================================================
# 3. ЧАСТКОВЕ ОНОВЛЕННЯ
# ==========================================================

class ClassUpdate(BaseSchema):

    subject_id: UUID | None = None

    class_type: ClassType | None = None

    class_number: PositiveSmallInt | None = None

    education_format: EducationFormat | None = None

    start_at: AwareDateTime | None = None

    end_at: AwareDateTime | None = None

    teacher: TeacherString | None = None

    classroom: ClassroomString | None = None

    meeting_url: MeetingUrl | None = None

    description: str | None = None

    @model_validator(mode="after")
    def validate_required_fields(self) -> Self:

        required_fields = (
            "subject_id",
            "class_type",
            "start_at",
            "end_at"
        )

        for field in required_fields:

            if (
                field in self.model_fields_set
                and getattr(self, field) is None
            ):

                raise ValueError(
                    f"{field} cannot be null"
                )

        return self


# ==========================================================
# 4. СХЕМИ ВІДПОВІДЕЙ
# ==========================================================

class ClassResponse(TimestampSchema):

    id: UUID

    subject_id: UUID

    class_type: ClassType

    class_number: PositiveSmallInt | None

    education_format: EducationFormat | None

    start_at: AwareDateTime

    end_at: AwareDateTime

    teacher: str | None

    classroom: str | None

    meeting_url: str | None

    description: str | None


ClassListResponse = PaginatedResponse[ClassResponse]
