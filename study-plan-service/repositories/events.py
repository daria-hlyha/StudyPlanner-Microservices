
"""
Репозиторій важливих подій Study Plan Service.

CRUD-операції, успадкування навчального контексту,
часу занять, пошук, фільтрація та пагінація.
"""

from datetime import datetime
from typing import Any
from uuid import UUID

from psycopg import Connection, sql
from psycopg.rows import dict_row


# ==========================================================
# 1. СПІЛЬНІ SQL-КОНСТРУКЦІЇ
# ==========================================================

EVENT_COLUMNS = """
    e.id,
    e.user_id,

    COALESCE(
        m.subject_id,
        t.subject_id,
        c.subject_id,
        e.subject_id
    ) AS subject_id,

    COALESCE(
        m.plan_id,
        t.plan_id,
        e.plan_id
    ) AS plan_id,

    e.task_id,
    e.class_id,
    e.event_type,
    e.title,
    e.description,
    e.event_date,

    COALESCE(
        c.start_at,
        e.start_at
    ) AS start_at,

    COALESCE(
        c.end_at,
        e.end_at
    ) AS end_at,

    e.event_url,
    e.created_at,
    e.updated_at,

    jsonb_build_object(
        'subject_id', e.subject_id,
        'plan_id', e.plan_id,
        'task_id', e.task_id,
        'class_id', e.class_id
    ) AS direct_links
"""


EVENT_FROM = """
    FROM study_plan.important_events AS e

    LEFT JOIN study_plan.study_tasks AS t
        ON t.id = e.task_id
        AND t.user_id = e.user_id

    LEFT JOIN study_plan.study_modules AS m
        ON m.id = t.module_id

    LEFT JOIN study_plan.scheduled_classes AS c
        ON c.id = e.class_id

        AND EXISTS (
            SELECT 1
            FROM study_plan.subjects AS s
            WHERE s.id = c.subject_id
              AND s.user_id = e.user_id
        )
"""


UPDATABLE_FIELDS = (
    "subject_id",
    "plan_id",
    "task_id",
    "class_id",
    "event_type",
    "title",
    "description",
    "event_date",
    "start_at",
    "end_at",
    "event_url"
)


# Фактичний початок та завершення події
EFFECTIVE_START = """
    COALESCE(c.start_at, e.start_at)
"""

EFFECTIVE_END = """
    COALESCE(c.end_at, e.end_at)
"""


# Межі локального дня для подій без точного часу
DATE_START = """
    (
        e.event_date::timestamp
        AT TIME ZONE %s
    )
"""

DATE_END = """
    (
        (e.event_date + 1)::timestamp
        AT TIME ZONE %s
    )
"""


# ==========================================================
# 2. СТВОРЕННЯ ВАЖЛИВОЇ ПОДІЇ
# ==========================================================

def create_event(
    connection: Connection,
    user_id: UUID,
    data: dict[str, Any]
) -> dict[str, Any] | None:

    query = """
        INSERT INTO study_plan.important_events (
            user_id,
            subject_id,
            plan_id,
            task_id,
            class_id,
            event_type,
            title,
            description,
            event_date,
            start_at,
            end_at,
            event_url
        )

        VALUES (
            %s, %s, %s, %s,
            %s, %s, %s, %s,
            %s, %s, %s, %s
        )

        RETURNING id
    """

    parameters = (
        user_id,
        data.get("subject_id"),
        data.get("plan_id"),
        data.get("task_id"),
        data.get("class_id"),
        data["event_type"],
        data["title"],
        data.get("description"),
        data.get("event_date"),
        data.get("start_at"),
        data.get("end_at"),
        data.get("event_url")
    )

    with connection.cursor() as cursor:

        cursor.execute(query, parameters)

        event_id = cursor.fetchone()[0]

    return get_event(
        connection=connection,
        user_id=user_id,
        event_id=event_id
    )


# ==========================================================
# 3. ОТРИМАННЯ СПИСКУ ВАЖЛИВИХ ПОДІЙ
# ==========================================================

def list_events(
    connection: Connection,
    user_id: UUID,
    limit: int,
    offset: int,
    plan_id: UUID | None = None,
    subject_id: UUID | None = None,
    task_id: UUID | None = None,
    class_id: UUID | None = None,
    module_id: UUID | None = None,
    event_type: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    search: str | None = None,
    timezone_name: str = "Europe/Kyiv"
) -> tuple[list[dict[str, Any]], int]:

    conditions = ["e.user_id = %s"]
    parameters = [user_id]

    if plan_id is not None:

        conditions.append(
            "COALESCE(m.plan_id, t.plan_id, e.plan_id) = %s"
        )

        parameters.append(plan_id)

    if subject_id is not None:

        conditions.append("""
            COALESCE(
                m.subject_id,
                t.subject_id,
                c.subject_id,
                e.subject_id
            ) = %s
        """)

        parameters.append(subject_id)

    if task_id is not None:

        conditions.append("e.task_id = %s")
        parameters.append(task_id)

    if class_id is not None:

        conditions.append("e.class_id = %s")
        parameters.append(class_id)

    if module_id is not None:

        conditions.append("t.module_id = %s")
        parameters.append(module_id)

    if event_type is not None:

        conditions.append("e.event_type = %s")
        parameters.append(event_type)

    # Нижня межа часового інтервалу
    if date_from is not None:

        conditions.append(f"""
            (
                (
                    e.event_date IS NOT NULL
                    AND {DATE_END} > %s
                )

                OR (
                    e.event_date IS NULL
                    AND {EFFECTIVE_END} IS NOT NULL
                    AND {EFFECTIVE_END} > %s
                )

                OR (
                    e.event_date IS NULL
                    AND {EFFECTIVE_END} IS NULL
                    AND {EFFECTIVE_START} >= %s
                )
            )
        """)

        parameters.extend([
            timezone_name,
            date_from,
            date_from,
            date_from
        ])

    # Верхня межа часового інтервалу
    if date_to is not None:

        conditions.append(f"""
            (
                (
                    e.event_date IS NOT NULL
                    AND {DATE_START} < %s
                )

                OR (
                    e.event_date IS NULL
                    AND {EFFECTIVE_START} < %s
                )
            )
        """)

        parameters.extend([
            timezone_name,
            date_to,
            date_to
        ])

    # Пошук за назвою та описом
    if search is not None:

        conditions.append("""
            (
                STRPOS(LOWER(e.title), LOWER(%s)) > 0

                OR STRPOS(
                    LOWER(COALESCE(e.description, '')),
                    LOWER(%s)
                ) > 0
            )
        """)

        parameters.extend([search, search])

    where_clause = " AND ".join(conditions)

    count_query = f"""
        SELECT COUNT(*) AS total

        {EVENT_FROM}

        WHERE {where_clause}
    """

    items_query = f"""
        SELECT {EVENT_COLUMNS}

        {EVENT_FROM}

        WHERE {where_clause}

        ORDER BY
            COALESCE(
                {EFFECTIVE_START},
                {DATE_START}
            ) ASC,

            e.id ASC

        LIMIT %s
        OFFSET %s
    """

    with connection.cursor(row_factory=dict_row) as cursor:

        cursor.execute(
            count_query,
            tuple(parameters)
        )

        total = cursor.fetchone()["total"]

        cursor.execute(
            items_query,
            tuple(parameters) + (
                timezone_name,
                limit,
                offset
            )
        )

        items = cursor.fetchall()

    return items, total


# ==========================================================
# 4. ОТРИМАННЯ ОКРЕМОЇ ВАЖЛИВОЇ ПОДІЇ
# ==========================================================

def get_event(
    connection: Connection,
    user_id: UUID,
    event_id: UUID
) -> dict[str, Any] | None:

    query = f"""
        SELECT {EVENT_COLUMNS}

        {EVENT_FROM}

        WHERE e.id = %s
          AND e.user_id = %s
    """

    with connection.cursor(row_factory=dict_row) as cursor:

        cursor.execute(
            query,
            (event_id, user_id)
        )

        return cursor.fetchone()


# ==========================================================
# 4.1. ОТРИМАННЯ ФАКТИЧНОГО КОНТЕКСТУ ПОДІЇ
# ==========================================================

def get_event_context(
    connection: Connection,
    event_id: UUID
) -> dict[str, Any] | None:
    """Отримання власника та фактичного плану події."""

    query = f"""
        SELECT
            e.user_id,

            COALESCE(
                m.plan_id,
                t.plan_id,
                e.plan_id
            ) AS plan_id

        {EVENT_FROM}

        WHERE e.id = %s
    """

    with connection.cursor(
        row_factory=dict_row
    ) as cursor:

        cursor.execute(
            query,
            (event_id,)
        )

        return cursor.fetchone()



# ==========================================================
# 5. ЧАСТКОВЕ ОНОВЛЕННЯ ВАЖЛИВОЇ ПОДІЇ
# ==========================================================

def update_event(
    connection: Connection,
    user_id: UUID,
    event_id: UUID,
    data: dict[str, Any]
) -> dict[str, Any] | None:

    if not data:
        raise ValueError("Update data cannot be empty")

    if any(field not in UPDATABLE_FIELDS for field in data):
        raise ValueError("Unsupported event update field")

    assignments = []
    parameters = []

    for field in UPDATABLE_FIELDS:

        if field in data:

            assignments.append(
                sql.SQL("{} = %s").format(
                    sql.Identifier(field)
                )
            )

            parameters.append(data[field])

    assignments.append(
        sql.SQL("updated_at = CURRENT_TIMESTAMP")
    )

    query = sql.SQL("""
        UPDATE study_plan.important_events

        SET {assignments}

        WHERE id = %s
          AND user_id = %s

        RETURNING id
    """).format(
        assignments=sql.SQL(", ").join(assignments)
    )

    parameters.extend([event_id, user_id])

    with connection.cursor() as cursor:

        cursor.execute(
            query,
            tuple(parameters)
        )

        if cursor.fetchone() is None:
            return None

    return get_event(
        connection=connection,
        user_id=user_id,
        event_id=event_id
    )


# ==========================================================
# 6. ВИДАЛЕННЯ ВАЖЛИВОЇ ПОДІЇ
# ==========================================================

def delete_event(
    connection: Connection,
    user_id: UUID,
    event_id: UUID
) -> bool:

    query = """
        DELETE FROM study_plan.important_events

        WHERE id = %s
          AND user_id = %s

        RETURNING id
    """

    with connection.cursor() as cursor:

        cursor.execute(
            query,
            (event_id, user_id)
        )

        return cursor.fetchone() is not None
