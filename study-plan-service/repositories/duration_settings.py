
"""
Репозиторій персональних налаштувань
тривалості навчальних занять та сесій.

Забезпечує отримання, збереження, оновлення
та видалення налаштувань користувача.
"""

from typing import Any
from uuid import UUID

from psycopg import Connection
from psycopg.rows import dict_row


# ==========================================================
# 1. ОТРИМАННЯ ПЕРСОНАЛЬНИХ НАЛАШТУВАНЬ
# ==========================================================

def list_duration_settings(
    connection: Connection,
    user_id: UUID
) -> list[dict[str, Any]]:

    query = """
        SELECT
            user_id,
            activity_type,
            type_code,
            duration_minutes,
            created_at,
            updated_at

        FROM study_plan.duration_settings

        WHERE user_id = %s

        ORDER BY
            activity_type,
            type_code
    """

    with connection.cursor(
        row_factory=dict_row
    ) as cursor:

        cursor.execute(
            query,
            (user_id,)
        )

        return cursor.fetchall()


# ==========================================================
# 2. ЗБЕРЕЖЕННЯ ТА ОНОВЛЕННЯ НАЛАШТУВАНЬ
# ==========================================================

def upsert_duration_settings(
    connection: Connection,
    user_id: UUID,
    items: list[dict[str, Any]]
) -> None:

    query = """
        INSERT INTO study_plan.duration_settings (
            user_id,
            activity_type,
            type_code,
            duration_minutes
        )

        VALUES (%s, %s, %s, %s)

        ON CONFLICT (
            user_id,
            activity_type,
            type_code
        )

        DO UPDATE SET
            duration_minutes = EXCLUDED.duration_minutes,
            updated_at = CURRENT_TIMESTAMP
    """

    parameters = [
        (
            user_id,
            item["activity_type"],
            item["type_code"],
            item["duration_minutes"]
        )
        for item in items
    ]

    with connection.cursor() as cursor:

        cursor.executemany(
            query,
            parameters
        )



# ==========================================================
# 3. ВИДАЛЕННЯ ПЕРСОНАЛЬНИХ НАЛАШТУВАНЬ
# ==========================================================

def delete_duration_settings(
    connection: Connection,
    user_id: UUID,
    activity_type: str | None = None
) -> int:

    query = """
        DELETE FROM study_plan.duration_settings

        WHERE user_id = %s
    """

    parameters = [user_id]

    # Видалення налаштувань окремої категорії
    if activity_type is not None:

        query += " AND activity_type = %s"

        parameters.append(activity_type)

    with connection.cursor() as cursor:

        cursor.execute(
            query,
            tuple(parameters)
        )

        return cursor.rowcount
