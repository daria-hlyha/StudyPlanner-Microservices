
"""
Pydantic-схеми персональних налаштувань
тривалості навчальних занять та сесій.
"""

from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from dictionaries import CLASS_TYPES, SESSION_TYPES

from schemas.common import BaseSchema, ResponseSchema


# ==========================================================
# 1. ДОПОМІЖНІ ТИПИ ДАНИХ
# ==========================================================

ActivityType = Literal[
    "class_type",
    "session_type"
]


DurationMinutes = Annotated[
    int,
    Field(
        strict=True,
        ge=1,
        le=1440
    )
]


# ==========================================================
# 2. ОКРЕМЕ НАЛАШТУВАННЯ ТРИВАЛОСТІ
# ==========================================================

class DurationSettingItem(BaseSchema):
    """Персональна тривалість навчальної активності."""

    activity_type: ActivityType

    type_code: str

    duration_minutes: DurationMinutes

    @model_validator(mode="after")
    def validate_type_code(self) -> Self:

        if self.activity_type == "class_type":
            dictionary = CLASS_TYPES
        else:
            dictionary = SESSION_TYPES

        if self.type_code not in dictionary:
            raise ValueError(
                "Invalid activity type code"
            )

        return self


# ==========================================================
# 3. ЗБЕРЕЖЕННЯ НАЛАШТУВАНЬ
# ==========================================================

class DurationSettingsUpdate(BaseSchema):
    """Список персональних налаштувань тривалості."""

    items: list[DurationSettingItem] = Field(
        min_length=1,
        max_length=len(CLASS_TYPES) + len(SESSION_TYPES)
    )

    @model_validator(mode="after")
    def validate_unique_settings(self) -> Self:

        keys = set()

        for item in self.items:

            key = (
                item.activity_type,
                item.type_code
            )

            if key in keys:
                raise ValueError(
                    "Duplicate duration setting"
                )

            keys.add(key)

        return self


# ==========================================================
# 4. СХЕМИ ВІДПОВІДЕЙ
# ==========================================================

class DurationSettingResponse(ResponseSchema):
    """Інформація про тривалість навчальної активності."""

    activity_type: ActivityType

    type_code: str

    label: str

    duration_minutes: DurationMinutes

    default_duration_minutes: DurationMinutes

    is_custom: bool


class DurationSettingsResponse(ResponseSchema):
    """Налаштування тривалості навчання користувача."""

    items: list[DurationSettingResponse]
