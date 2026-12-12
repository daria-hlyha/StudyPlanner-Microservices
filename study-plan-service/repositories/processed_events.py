
"""
Репозиторій оброблених інтеграційних подій.

Забезпечує реєстрацію отриманих повідомлень
та захист від повторної обробки.
"""

from uuid import UUID


# ==========================================================
# 1. РЕЄСТРАЦІЯ ОТРИМАНОЇ ПОДІЇ
# ==========================================================

def register_event(
    connection,
    event_id: UUID,
    event_type: str,
    source: str
) -> bool:

    """Реєстрація події, якщо її ще не оброблено."""

    with connection.cursor() as cursor:

        cursor.execute(
            """
            INSERT INTO study_plan.processed_events (
                event_id,
                event_type,
                source
            )

            VALUES (%s, %s, %s)

            ON CONFLICT (event_id) DO NOTHING

            RETURNING event_id
            """,
            (
                event_id,
                event_type,
                source
            )
        )

        return cursor.fetchone() is not None
