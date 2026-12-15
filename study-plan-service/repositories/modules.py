
"""
Репозиторій навчальних модулів Study Plan Service.

Забезпечує CRUD-операції, управління позиціями
та збереження залежних навчальних завдань.
"""

from typing import Any
from uuid import UUID

from psycopg import Connection, sql
from psycopg.rows import dict_row


# ==========================================================
# 1. СПІЛЬНІ ПАРАМЕТРИ
# ==========================================================

MODULE_COLUMNS = """
    m.id,
    m.plan_id,
    m.subject_id,
    m.title,
    m.description,
    m.position,
    m.created_at,
    m.updated_at
"""

UPDATABLE_FIELDS = (
    "title",
    "description"
)


# ==========================================================
# 2. ОТРИМАННЯ МОДУЛІВ ОКРЕМОЇ ГРУПИ
# ==========================================================

def get_module_group(
    connection: Connection,
    user_id: UUID,
    plan_id: UUID,
    subject_id: UUID | None
) -> list[dict[str, Any]]:

    query = f"""
        SELECT {MODULE_COLUMNS}

        FROM study_plan.study_modules AS m

        JOIN study_plan.study_plans AS p
            ON p.id = m.plan_id

        WHERE m.plan_id = %s
          AND m.subject_id IS NOT DISTINCT FROM %s
          AND p.user_id = %s

        ORDER BY m.position ASC, m.id ASC
    """

    with connection.cursor(
        row_factory=dict_row
    ) as cursor:

        cursor.execute(
            query,
            (plan_id, subject_id, user_id)
        )

        return cursor.fetchall()


# ==========================================================
# 3. СТВОРЕННЯ НАВЧАЛЬНОГО МОДУЛЯ
# ==========================================================

def create_module(
    connection: Connection,
    user_id: UUID,
    data: dict[str, Any],
    position: int
) -> dict[str, Any] | None:

    query = f"""
        INSERT INTO study_plan.study_modules AS m (
            plan_id,
            subject_id,
            title,
            description,
            position
        )

        SELECT
            p.id,
            %s,
            %s,
            %s,
            %s

        FROM study_plan.study_plans AS p

        WHERE p.id = %s
          AND p.user_id = %s

        RETURNING {MODULE_COLUMNS}
    """

    parameters = (
        data.get("subject_id"),
        data["title"],
        data.get("description"),
        position,
        data["plan_id"],
        user_id
    )

    with connection.cursor(
        row_factory=dict_row
    ) as cursor:

        cursor.execute(query, parameters)

        return cursor.fetchone()


# ==========================================================
# 4. ОТРИМАННЯ СПИСКУ МОДУЛІВ
# ==========================================================

def list_modules(
    connection: Connection,
    user_id: UUID,
    limit: int,
    offset: int,
    plan_id: UUID | None = None,
    subject_id: UUID | None = None,
    search: str | None = None
) -> tuple[list[dict[str, Any]], int]:

    conditions = ["p.user_id = %s"]

    parameters = [user_id]

    if plan_id is not None:

        conditions.append("m.plan_id = %s")
        parameters.append(plan_id)

    if subject_id is not None:

        conditions.append("m.subject_id = %s")
        parameters.append(subject_id)

    if search is not None:

        conditions.append("""
            STRPOS(
                LOWER(m.title),
                LOWER(%s)
            ) > 0
        """)

        parameters.append(search)

    where_clause = " AND ".join(conditions)

    from_clause = f"""
        FROM study_plan.study_modules AS m

        JOIN study_plan.study_plans AS p
            ON p.id = m.plan_id

        WHERE {where_clause}
    """

    count_query = f"""
        SELECT COUNT(*) AS total
        {from_clause}
    """

    items_query = f"""
        SELECT {MODULE_COLUMNS}

        {from_clause}

        ORDER BY
            m.plan_id ASC,
            m.subject_id ASC NULLS FIRST,
            m.position ASC,
            m.id ASC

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
# 5. ОТРИМАННЯ ОКРЕМОГО МОДУЛЯ
# ==========================================================

def get_module(
    connection: Connection,
    user_id: UUID,
    module_id: UUID
) -> dict[str, Any] | None:

    query = f"""
        SELECT {MODULE_COLUMNS}

        FROM study_plan.study_modules AS m

        JOIN study_plan.study_plans AS p
            ON p.id = m.plan_id

        WHERE m.id = %s
          AND p.user_id = %s
    """

    with connection.cursor(
        row_factory=dict_row
    ) as cursor:

        cursor.execute(
            query,
            (module_id, user_id)
        )

        return cursor.fetchone()


# ==========================================================
# 5.1. ОТРИМАННЯ ПЛАНУ НАВЧАЛЬНОГО МОДУЛЯ
# ==========================================================

def get_module_plan_id(
    connection: Connection,
    module_id: UUID
) -> UUID | None:
    """Отримання ідентифікатора плану, якому належить модуль."""

    query = """
        SELECT plan_id
        FROM study_plan.study_modules
        WHERE id = %s
    """

    with connection.cursor(
        row_factory=dict_row
    ) as cursor:

        cursor.execute(
            query,
            (module_id,)
        )

        result = cursor.fetchone()

        if result is None:
            return None

        return result["plan_id"]




# ==========================================================
# 6. ОНОВЛЕННЯ НАВЧАЛЬНОГО МОДУЛЯ
# ==========================================================

def update_module(
    connection: Connection,
    user_id: UUID,
    module_id: UUID,
    data: dict[str, Any]
) -> dict[str, Any] | None:

    if not data:

        raise ValueError(
            "Update data cannot be empty"
        )

    if any(
        field not in UPDATABLE_FIELDS
        for field in data
    ):

        raise ValueError(
            "Unsupported module update field"
        )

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
        UPDATE study_plan.study_modules AS m

        SET {assignments}

        FROM study_plan.study_plans AS p

        WHERE m.plan_id = p.id
          AND m.id = %s
          AND p.user_id = %s

        RETURNING {columns}
    """).format(
        assignments=sql.SQL(", ").join(assignments),
        columns=sql.SQL(MODULE_COLUMNS)
    )

    parameters.extend(
        [module_id, user_id]
    )

    with connection.cursor(
        row_factory=dict_row
    ) as cursor:

        cursor.execute(
            query,
            tuple(parameters)
        )

        return cursor.fetchone()


# ==========================================================
# 7. ОНОВЛЕННЯ ПОЗИЦІЙ МОДУЛІВ
# ==========================================================

def reorder_modules(
    connection: Connection,
    user_id: UUID,
    plan_id: UUID,
    subject_id: UUID | None,
    module_ids: list[UUID]
) -> None:

    query = """
        UPDATE study_plan.study_modules AS m

        SET
            position = %s,
            updated_at = CURRENT_TIMESTAMP

        FROM study_plan.study_plans AS p

        WHERE m.plan_id = p.id
          AND m.id = %s
          AND m.plan_id = %s
          AND m.subject_id IS NOT DISTINCT FROM %s
          AND p.user_id = %s
          AND m.position <> %s
    """

    with connection.cursor() as cursor:

        for position, module_id in enumerate(
            module_ids,
            start=1
        ):

            cursor.execute(
                query,
                (
                    position,
                    module_id,
                    plan_id,
                    subject_id,
                    user_id,
                    position
                )
            )


# ==========================================================
# 8. ВИДАЛЕННЯ ЗАВДАНЬ МОДУЛЯ
# ==========================================================

def delete_module_tasks(
    connection: Connection,
    user_id: UUID,
    module_id: UUID
) -> int:
    """Видалення завдань модуля та їхніх залежних записів."""
    task_query = """
        SELECT t.id FROM study_plan.study_tasks AS t
        JOIN study_plan.study_modules AS m ON m.id = t.module_id
        JOIN study_plan.study_plans AS p ON p.id = m.plan_id
        WHERE m.id = %s AND p.user_id = %s AND t.user_id = p.user_id
    """
    with connection.cursor() as cursor:
        for table in ("study_sessions", "important_events"):
            query = sql.SQL("""
                DELETE FROM study_plan.{table}
                WHERE user_id = %s AND task_id IN ({tasks})
            """).format(table=sql.Identifier(table), tasks=sql.SQL(task_query))
            cursor.execute(query, (user_id, module_id, user_id))
        cursor.execute(
            "DELETE FROM study_plan.study_tasks WHERE id IN (" + task_query + ")",
            (module_id, user_id)
        )
        return cursor.rowcount


# ==========================================================
# 9. ВИДАЛЕННЯ НАВЧАЛЬНОГО МОДУЛЯ
# ==========================================================

def delete_module(
    connection: Connection,
    user_id: UUID,
    module_id: UUID
) -> bool:

    query = """
        DELETE FROM study_plan.study_modules AS m

        USING study_plan.study_plans AS p

        WHERE m.plan_id = p.id
          AND m.id = %s
          AND p.user_id = %s

        RETURNING m.id
    """

    with connection.cursor() as cursor:

        cursor.execute(
            query,
            (module_id, user_id)
        )

        return cursor.fetchone() is not None
