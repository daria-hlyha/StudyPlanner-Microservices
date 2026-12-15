
"""
Репозиторій навчальних сесій Study Plan Service.

CRUD-операції, успадкування навчального контексту,
пошук, фільтрація та пагінація.
"""

from datetime import datetime
from typing import Any
from uuid import UUID

from psycopg import Connection, sql
from psycopg.rows import dict_row


# ==========================================================
# 1. СПІЛЬНІ SQL-КОНСТРУКЦІЇ
# ==========================================================

SESSION_COLUMNS = """
    ss.id,
    ss.user_id,

    COALESCE(
        m.subject_id,
        t.subject_id,
        ss.subject_id
    ) AS subject_id,

    COALESCE(
        m.plan_id,
        t.plan_id,
        ss.plan_id
    ) AS plan_id,

    ss.task_id,
    ss.session_type,
    ss.title,
    ss.description,
    ss.start_at,
    ss.end_at,
    ss.created_at,
    ss.updated_at,

    jsonb_build_object(
        'subject_id', ss.subject_id,
        'plan_id', ss.plan_id,
        'task_id', ss.task_id
    ) AS direct_links
"""


SESSION_FROM = """
    FROM study_plan.study_sessions AS ss

    LEFT JOIN study_plan.study_tasks AS t
        ON t.id = ss.task_id
        AND t.user_id = ss.user_id

    LEFT JOIN study_plan.study_modules AS m
        ON m.id = t.module_id
"""


UPDATABLE_FIELDS = (
    "subject_id",
    "plan_id",
    "task_id",
    "session_type",
    "title",
    "description",
    "start_at",
    "end_at"
)


# ==========================================================
# 2. СТВОРЕННЯ НАВЧАЛЬНОЇ СЕСІЇ
# ==========================================================

def create_session(
    connection: Connection,
    user_id: UUID,
    data: dict[str, Any]
) -> dict[str, Any] | None:

    query = """
        INSERT INTO study_plan.study_sessions (
            user_id,
            subject_id,
            plan_id,
            task_id,
            session_type,
            title,
            description,
            start_at,
            end_at
        )

        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)

        RETURNING id
    """

    parameters = (
        user_id,
        data.get("subject_id"),
        data.get("plan_id"),
        data.get("task_id"),
        data["session_type"],
        data["title"],
        data.get("description"),
        data["start_at"],
        data["end_at"]
    )

    with connection.cursor() as cursor:

        cursor.execute(query, parameters)
        session_id = cursor.fetchone()[0]

    # Отримання сесії з фактичним навчальним контекстом
    return get_session(
        connection=connection,
        user_id=user_id,
        session_id=session_id
    )


# ==========================================================
# 3. ОТРИМАННЯ СПИСКУ НАВЧАЛЬНИХ СЕСІЙ
# ==========================================================

def list_sessions(
    connection: Connection,
    user_id: UUID,
    limit: int,
    offset: int,
    plan_id: UUID | None = None,
    subject_id: UUID | None = None,
    task_id: UUID | None = None,
    module_id: UUID | None = None,
    session_type: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    search: str | None = None
) -> tuple[list[dict[str, Any]], int]:

    conditions = ["ss.user_id = %s"]
    parameters = [user_id]

    # Фільтрація за фактичним навчальним контекстом
    if plan_id is not None:

        conditions.append(
            "COALESCE(m.plan_id, t.plan_id, ss.plan_id) = %s"
        )
        parameters.append(plan_id)

    if subject_id is not None:

        conditions.append(
            "COALESCE(m.subject_id, t.subject_id, ss.subject_id) = %s"
        )
        parameters.append(subject_id)

    if task_id is not None:

        conditions.append("ss.task_id = %s")
        parameters.append(task_id)

    # Модуль успадковується від завдання
    if module_id is not None:

        conditions.append("t.module_id = %s")
        parameters.append(module_id)

    if session_type is not None:

        conditions.append("ss.session_type = %s")
        parameters.append(session_type)

    # Перевірка перетину часових інтервалів
    if date_from is not None:

        conditions.append("ss.end_at > %s")
        parameters.append(date_from)

    if date_to is not None:

        conditions.append("ss.start_at < %s")
        parameters.append(date_to)

    # Пошук за назвою та описом сесії
    if search is not None:

        conditions.append("""
            (
                STRPOS(LOWER(ss.title), LOWER(%s)) > 0

                OR STRPOS(
                    LOWER(COALESCE(ss.description, '')),
                    LOWER(%s)
                ) > 0
            )
        """)

        parameters.extend([search, search])

    where_clause = " AND ".join(conditions)

    count_query = f"""
        SELECT COUNT(*) AS total

        {SESSION_FROM}

        WHERE {where_clause}
    """

    items_query = f"""
        SELECT {SESSION_COLUMNS}

        {SESSION_FROM}

        WHERE {where_clause}

        ORDER BY
            ss.start_at ASC,
            ss.id ASC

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
            tuple(parameters) + (limit, offset)
        )

        items = cursor.fetchall()

    return items, total


# ==========================================================
# 4. ОТРИМАННЯ ОКРЕМОЇ НАВЧАЛЬНОЇ СЕСІЇ
# ==========================================================

def get_session(
    connection: Connection,
    user_id: UUID,
    session_id: UUID
) -> dict[str, Any] | None:

    query = f"""
        SELECT {SESSION_COLUMNS}

        {SESSION_FROM}

        WHERE ss.id = %s
          AND ss.user_id = %s
    """

    with connection.cursor(row_factory=dict_row) as cursor:

        cursor.execute(
            query,
            (session_id, user_id)
        )

        return cursor.fetchone()


# ==========================================================
# 4.1. ОТРИМАННЯ ФАКТИЧНОГО КОНТЕКСТУ СЕСІЇ
# ==========================================================

def get_session_context(
    connection: Connection,
    session_id: UUID
) -> dict[str, Any] | None:
    """Отримання власника та фактичного плану сесії."""

    query = f"""
        SELECT
            ss.user_id,

            COALESCE(
                m.plan_id,
                t.plan_id,
                ss.plan_id
            ) AS plan_id

        {SESSION_FROM}

        WHERE ss.id = %s
    """

    with connection.cursor(
        row_factory=dict_row
    ) as cursor:

        cursor.execute(
            query,
            (session_id,)
        )

        return cursor.fetchone()




# ==========================================================
# 5. ЧАСТКОВЕ ОНОВЛЕННЯ
# ==========================================================

def update_session(
    connection: Connection,
    user_id: UUID,
    session_id: UUID,
    data: dict[str, Any]
) -> dict[str, Any] | None:

    if not data:
        raise ValueError("Update data cannot be empty")

    if any(field not in UPDATABLE_FIELDS for field in data):
        raise ValueError("Unsupported session update field")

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
        UPDATE study_plan.study_sessions

        SET {assignments}

        WHERE id = %s
          AND user_id = %s

        RETURNING id
    """).format(
        assignments=sql.SQL(", ").join(assignments)
    )

    parameters.extend([session_id, user_id])

    with connection.cursor() as cursor:

        cursor.execute(
            query,
            tuple(parameters)
        )

        if cursor.fetchone() is None:
            return None

    return get_session(
        connection=connection,
        user_id=user_id,
        session_id=session_id
    )


# ==========================================================
# 6. ВИДАЛЕННЯ НАВЧАЛЬНОЇ СЕСІЇ
# ==========================================================

def delete_session(
    connection: Connection,
    user_id: UUID,
    session_id: UUID
) -> bool:

    query = """
        DELETE FROM study_plan.study_sessions

        WHERE id = %s
          AND user_id = %s

        RETURNING id
    """

    with connection.cursor() as cursor:

        cursor.execute(
            query,
            (session_id, user_id)
        )

        return cursor.fetchone() is not None
