
"""
Репозиторій навчальних завдань Study Plan Service.

Забезпечує CRUD-операції, отримання фактичного
навчального контексту та збереження залежних ресурсів.
"""

from typing import Any
from uuid import UUID

from psycopg import Connection, sql
from psycopg.rows import dict_row


# ==========================================================
# 1. СПІЛЬНІ ПАРАМЕТРИ
# ==========================================================

TASK_COLUMNS = """
    t.id,
    t.user_id,

    COALESCE(
        m.subject_id,
        t.subject_id
    ) AS subject_id,

    COALESCE(
        m.plan_id,
        t.plan_id
    ) AS plan_id,

    t.module_id,
    t.task_type,
    t.task_number,
    t.title,
    t.description,
    t.created_at,
    t.updated_at,

    jsonb_build_object(
        'subject_id', t.subject_id,
        'plan_id', t.plan_id,
        'module_id', t.module_id
    ) AS direct_links
"""


TASK_FROM = """
    FROM study_plan.study_tasks AS t

    LEFT JOIN study_plan.study_modules AS m
        ON m.id = t.module_id
"""


UPDATABLE_FIELDS = (
    "subject_id",
    "plan_id",
    "module_id",
    "task_type",
    "task_number",
    "title",
    "description"
)


# ==========================================================
# 2. СТВОРЕННЯ НАВЧАЛЬНОГО ЗАВДАННЯ
# ==========================================================

def create_task(
    connection: Connection,
    user_id: UUID,
    data: dict[str, Any]
) -> dict[str, Any]:

    query = """
        INSERT INTO study_plan.study_tasks (
            user_id,
            subject_id,
            plan_id,
            module_id,
            task_type,
            task_number,
            title,
            description
        )

        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)

        RETURNING id
    """

    parameters = (
        user_id,
        data.get("subject_id"),
        data.get("plan_id"),
        data.get("module_id"),
        data["task_type"],
        data.get("task_number"),
        data["title"],
        data.get("description")
    )

    with connection.cursor() as cursor:

        cursor.execute(query, parameters)

        task_id = cursor.fetchone()[0]

    # Отримання завдання з фактичними зв'язками
    return get_task(
        connection=connection,
        user_id=user_id,
        task_id=task_id
    )


# ==========================================================
# 3. ОТРИМАННЯ СПИСКУ ЗАВДАНЬ
# ==========================================================

def list_tasks(
    connection: Connection,
    user_id: UUID,
    limit: int,
    offset: int,
    plan_id: UUID | None = None,
    subject_id: UUID | None = None,
    module_id: UUID | None = None,
    task_type: str | None = None,
    search: str | None = None
) -> tuple[list[dict[str, Any]], int]:

    conditions = ["t.user_id = %s"]

    parameters = [user_id]

    # Фільтрація за фактичним навчальним планом
    if plan_id is not None:

        conditions.append(
            "COALESCE(m.plan_id, t.plan_id) = %s"
        )

        parameters.append(plan_id)

    # Фільтрація за фактичною дисципліною
    if subject_id is not None:

        conditions.append(
            "COALESCE(m.subject_id, t.subject_id) = %s"
        )

        parameters.append(subject_id)

    if module_id is not None:

        conditions.append("t.module_id = %s")

        parameters.append(module_id)

    if task_type is not None:

        conditions.append("t.task_type = %s")

        parameters.append(task_type)

    # Пошук за назвою без урахування регістру
    if search is not None:

        conditions.append("""
            STRPOS(
                LOWER(t.title),
                LOWER(%s)
            ) > 0
        """)

        parameters.append(search)

    where_clause = " AND ".join(conditions)

    count_query = f"""
        SELECT COUNT(*) AS total

        {TASK_FROM}

        WHERE {where_clause}
    """

    items_query = f"""
        SELECT {TASK_COLUMNS}

        {TASK_FROM}

        WHERE {where_clause}

        ORDER BY
            t.title ASC,
            t.id ASC

        LIMIT %s
        OFFSET %s
    """

    with connection.cursor(
        row_factory=dict_row
    ) as cursor:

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
# 4. ОТРИМАННЯ ОКРЕМОГО ЗАВДАННЯ
# ==========================================================

def get_task(
    connection: Connection,
    user_id: UUID,
    task_id: UUID
) -> dict[str, Any] | None:

    query = f"""
        SELECT {TASK_COLUMNS}

        {TASK_FROM}

        WHERE t.id = %s
          AND t.user_id = %s
    """

    with connection.cursor(
        row_factory=dict_row
    ) as cursor:

        cursor.execute(
            query,
            (task_id, user_id)
        )

        return cursor.fetchone()


# ==========================================================
# 5. ОНОВЛЕННЯ НАВЧАЛЬНОГО ЗАВДАННЯ
# ==========================================================

def update_task(
    connection: Connection,
    user_id: UUID,
    task_id: UUID,
    data: dict[str, Any]
) -> dict[str, Any] | None:

    if not data:
        raise ValueError("Update data cannot be empty")

    if any(
        field not in UPDATABLE_FIELDS
        for field in data
    ):
        raise ValueError("Unsupported task update field")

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
        UPDATE study_plan.study_tasks

        SET {assignments}

        WHERE id = %s
          AND user_id = %s

        RETURNING id
    """).format(
        assignments=sql.SQL(", ").join(assignments)
    )

    parameters.extend([task_id, user_id])

    with connection.cursor() as cursor:

        cursor.execute(
            query,
            tuple(parameters)
        )

        if cursor.fetchone() is None:
            return None

    return get_task(
        connection=connection,
        user_id=user_id,
        task_id=task_id
    )


# ==========================================================
# 6. ПЕРЕВІРКА ЗАЛЕЖНИХ РЕСУРСІВ
# ==========================================================

def has_task_dependencies(
    connection: Connection,
    user_id: UUID,
    task_id: UUID
) -> bool:

    query = """
        SELECT EXISTS (

            SELECT 1

            FROM study_plan.study_sessions

            WHERE task_id = %s
              AND user_id = %s

            UNION ALL

            SELECT 1

            FROM study_plan.important_events

            WHERE task_id = %s
              AND user_id = %s
        )
    """

    with connection.cursor() as cursor:

        cursor.execute(
            query,
            (
                task_id,
                user_id,
                task_id,
                user_id
            )
        )

        return cursor.fetchone()[0]


# ==========================================================
# 7. ЗБЕРЕЖЕННЯ ПОВ'ЯЗАНИХ НАВЧАЛЬНИХ СЕСІЙ
# ==========================================================

def detach_task_sessions(
    connection: Connection,
    user_id: UUID,
    task_id: UUID,
    plan_id: UUID | None,
    subject_id: UUID | None
) -> int:

    query = """
        UPDATE study_plan.study_sessions

        SET
            task_id = NULL,
            plan_id = %s,
            subject_id = %s,
            updated_at = CURRENT_TIMESTAMP

        WHERE task_id = %s
          AND user_id = %s
    """

    with connection.cursor() as cursor:

        cursor.execute(
            query,
            (
                plan_id,
                subject_id,
                task_id,
                user_id
            )
        )

        return cursor.rowcount


# ==========================================================
# 8. ЗБЕРЕЖЕННЯ ПОВ'ЯЗАНИХ ВАЖЛИВИХ ПОДІЙ
# ==========================================================

def detach_task_events(
    connection: Connection,
    user_id: UUID,
    task_id: UUID,
    plan_id: UUID | None,
    subject_id: UUID | None
) -> int:

    query = """
        UPDATE study_plan.important_events

        SET
            task_id = NULL,

            plan_id = %s,

            subject_id = CASE

                -- Подія зберігає дисципліну заняття
                WHEN class_id IS NOT NULL
                    THEN NULL

                -- Інакше зберігається фактична
                -- дисципліна завдання або власна
                -- дисципліна події
                ELSE COALESCE(
                    %s,
                    subject_id
                )

            END,

            updated_at = CURRENT_TIMESTAMP

        WHERE task_id = %s
          AND user_id = %s
    """

    with connection.cursor() as cursor:

        cursor.execute(
            query,
            (
                plan_id,
                subject_id,
                task_id,
                user_id
            )
        )

        return cursor.rowcount


# ==========================================================
# 9. ВИДАЛЕННЯ НАВЧАЛЬНОГО ЗАВДАННЯ
# ==========================================================

def delete_task(
    connection: Connection,
    user_id: UUID,
    task_id: UUID
) -> bool:

    query = """
        DELETE FROM study_plan.study_tasks

        WHERE id = %s
          AND user_id = %s

        RETURNING id
    """

    with connection.cursor() as cursor:

        cursor.execute(
            query,
            (task_id, user_id)
        )

        return cursor.fetchone() is not None
