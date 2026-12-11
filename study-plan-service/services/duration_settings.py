
"""
Бізнес-логіка персональних налаштувань
тривалості навчальних занять та сесій.

Забезпечує використання стандартних значень,
збереження персональних налаштувань
та відновлення початкових значень.
"""

from uuid import UUID

from psycopg import Connection

from database import get_connection

from dictionaries import (
    CLASS_TYPES,
    SESSION_TYPES
)

from repositories import duration_settings as repository

from schemas.duration_settings import (
    ActivityType,
    DurationSettingsUpdate,
    DurationSettingResponse,
    DurationSettingsResponse
)

from services.common import write_transaction


# ==========================================================
# 1. СТАНДАРТНА ТРИВАЛІСТЬ НАВЧАЛЬНИХ ЗАНЯТЬ
# ==========================================================

DEFAULT_CLASS_DURATIONS = {
    "lecture": 95,
    "practical": 95,
    "laboratory": 95,
    "consultation": 30,
    "credit": 95,
    "exam": 95,
    "coursework": 95,
    "other": 60
}


# ==========================================================
# 2. СТАНДАРТНА ТРИВАЛІСТЬ НАВЧАЛЬНИХ СЕСІЙ
# ==========================================================

DEFAULT_SESSION_DURATIONS = {
    "self_study": 60,
    "exam_preparation": 120,
    "credit_preparation": 90,
    "assignment_work": 60,
    "defense_preparation": 60,
    "report_preparation": 60,
    "presentation_preparation": 60,
    "test_preparation": 90,
    "revision": 45,
    "reading": 45,
    "other": 60
}


# ==========================================================
# 3. ФОРМУВАННЯ ПОВНОГО СПИСКУ НАЛАШТУВАНЬ
# ==========================================================

def build_duration_settings(
    connection: Connection,
    user_id: UUID
) -> DurationSettingsResponse:

    """Об'єднання стандартних і персональних налаштувань."""

    saved_settings = repository.list_duration_settings(
        connection=connection,
        user_id=user_id
    )

    # Перетворення збережених налаштувань у словник
    custom_settings = {
        (
            item["activity_type"],
            item["type_code"]
        ): item["duration_minutes"]

        for item in saved_settings
    }

    items = []

    # Категорії навчальної активності
    categories = [
        (
            "class_type",
            CLASS_TYPES,
            DEFAULT_CLASS_DURATIONS
        ),
        (
            "session_type",
            SESSION_TYPES,
            DEFAULT_SESSION_DURATIONS
        )
    ]

    # Формування налаштувань для кожного типу
    for activity_type, dictionary, defaults in categories:

        for type_code, label in dictionary.items():

            key = (
                activity_type,
                type_code
            )

            default_duration = defaults[type_code]

            duration = custom_settings.get(
                key,
                default_duration
            )

            items.append(
                DurationSettingResponse(
                    activity_type=activity_type,
                    type_code=type_code,
                    label=label,
                    duration_minutes=duration,
                    default_duration_minutes=default_duration,
                    is_custom=key in custom_settings
                )
            )

    return DurationSettingsResponse(
        items=items
    )


# ==========================================================
# 4. ОТРИМАННЯ НАЛАШТУВАНЬ КОРИСТУВАЧА
# ==========================================================

def get_duration_settings(
    user_id: UUID
) -> DurationSettingsResponse:

    """Отримання повного списку налаштувань."""

    with get_connection() as connection:

        response = build_duration_settings(
            connection=connection,
            user_id=user_id
        )

    return response


# ==========================================================
# 5. ЗБЕРЕЖЕННЯ ПЕРСОНАЛЬНИХ НАЛАШТУВАНЬ
# ==========================================================

def update_duration_settings(
    user_id: UUID,
    data: DurationSettingsUpdate
) -> DurationSettingsResponse:

    """Збереження або оновлення налаштувань."""

    items = [
        item.model_dump()
        for item in data.items
    ]

    with write_transaction(user_id) as connection:

        repository.upsert_duration_settings(
            connection=connection,
            user_id=user_id,
            items=items
        )

        response = build_duration_settings(
            connection=connection,
            user_id=user_id
        )

    return response



# ==========================================================
# 6. ВІДНОВЛЕННЯ СТАНДАРТНИХ НАЛАШТУВАНЬ
# ==========================================================

def reset_duration_settings(
    user_id: UUID,
    activity_type: ActivityType | None = None
) -> DurationSettingsResponse:

    """Відновлення всіх налаштувань або окремої категорії."""

    with write_transaction(user_id) as connection:

        repository.delete_duration_settings(
            connection=connection,
            user_id=user_id,
            activity_type=activity_type
        )

        response = build_duration_settings(
            connection=connection,
            user_id=user_id
        )

    return response
