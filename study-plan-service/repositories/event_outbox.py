
"""
Репозиторій вихідних інтеграційних подій.

Забезпечує збереження повідомлень RabbitMQ
у таблиці Transactional Outbox.
"""

from uuid import UUID

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb


# ==========================================================
# 1. ЗБЕРЕЖЕННЯ НОВОЇ ПОДІЇ
# ==========================================================

def insert_event(
    connection,
    event: dict
) -> None:

    """Збереження події в поточній транзакції."""

    with connection.cursor() as cursor:

        cursor.execute(
            """
            INSERT INTO study_plan.event_outbox (
                event_id,
                event_type,
                event_version,
                source,
                data,
                occurred_at
            )
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                UUID(event["event_id"]),
                event["event_type"],
                event["event_version"],
                event["source"],
                Jsonb(event["data"]),
                event["occurred_at"]
            )
        )


# ==========================================================
# 2. ОТРИМАННЯ НАСТУПНОЇ НЕОПУБЛІКОВАНОЇ ПОДІЇ
# ==========================================================

def get_next_pending_event(connection):

    """Отримання наступної події в порядку черги."""

    with connection.cursor(
        row_factory=dict_row
    ) as cursor:

        cursor.execute(
            """
            SELECT
                event_id,
                event_type,
                event_version,
                source,
                data,
                occurred_at,
                attempts,
                next_attempt_at <= CURRENT_TIMESTAMP
                    AS ready_for_delivery

            FROM study_plan.event_outbox

            WHERE published_at IS NULL

            ORDER BY sequence_id

            LIMIT 1

            FOR UPDATE
            """
        )

        return cursor.fetchone()


# ==========================================================
# 3. ПОЗНАЧЕННЯ УСПІШНОЇ ПУБЛІКАЦІЇ
# ==========================================================

def mark_published(
    connection,
    event_id: UUID
) -> None:

    """Позначення повідомлення як опублікованого."""

    with connection.cursor() as cursor:

        cursor.execute(
            """
            UPDATE study_plan.event_outbox

            SET
                published_at = CURRENT_TIMESTAMP,
                last_error = NULL

            WHERE event_id = %s
            """,
            (event_id,)
        )


# ==========================================================
# 4. ЗБЕРЕЖЕННЯ НЕВДАЛОЇ СПРОБИ
# ==========================================================

def mark_failed(
    connection,
    event_id: UUID,
    error: str,
    retry_delay: int = 5
) -> None:

    """Збереження помилки та планування повторної спроби."""

    with connection.cursor() as cursor:

        cursor.execute(
            """
            UPDATE study_plan.event_outbox

            SET
                attempts = attempts + 1,

                last_error = %s,

                next_attempt_at =
                    CURRENT_TIMESTAMP
                    + (%s * INTERVAL '1 second')

            WHERE event_id = %s
            """,
            (
                error[:1000],
                retry_delay,
                event_id
            )
        )


# ==========================================================
# 5. ОТРИМАННЯ СТАТИСТИКИ OUTBOX
# ==========================================================

def get_outbox_statistics(connection) -> dict:

    """Отримання статистики вихідних повідомлень."""

    with connection.cursor(
        row_factory=dict_row
    ) as cursor:

        cursor.execute(
            """
            SELECT

                COUNT(*) AS total,

                COUNT(*) FILTER (
                    WHERE published_at IS NULL
                ) AS pending,

                COUNT(*) FILTER (
                    WHERE published_at IS NOT NULL
                ) AS published,

                COUNT(*) FILTER (
                    WHERE published_at IS NULL
                      AND attempts > 0
                ) AS failed,

                COALESCE(
                    SUM(attempts),
                    0
                ) AS failed_attempts

            FROM study_plan.event_outbox
            """
        )

        return cursor.fetchone()
