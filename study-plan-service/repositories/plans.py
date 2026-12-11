
"""
Репозиторій навчальних планів Study Plan Service.

Модуль забезпечує виконання параметризованих
SQL-запитів до таблиці study_plans.
"""

from datetime import date
from typing import Any
from uuid import UUID

from psycopg import Connection, sql
from psycopg.rows import dict_row


# ==========================================================
# 1. СПІЛЬНІ ПАРАМЕТРИ
# ==========================================================

PLAN_COLUMNS = """
    id,
    user_id,
    plan_type,
    title,
    description,
    start_date,
    end_date,
    created_at,
    updated_at
"""


UPDATABLE_FIELDS = (
    "plan_type",
    "title",
    "description",
    "start_date",
    "end_date"
)


# ==========================================================
# 2. СТВОРЕННЯ НАВЧАЛЬНОГО ПЛАНУ
# ==========================================================

def create_plan(
    connection: Connection,
    user_id: UUID,
    data: dict[str, Any]
) -> dict[str, Any]:

    query = f"""
        INSERT INTO study_plan.study_plans (
            user_id,
            plan_type,
            title,
            description,
            start_date,
            end_date
        )
        VALUES (%s, %s, %s, %s, %s, %s)
        RETURNING {PLAN_COLUMNS}
    """

    parameters = (
        user_id,
        data["plan_type"],
        data["title"],
        data.get("description"),
        data.get("start_date"),
        data.get("end_date")
    )

    with connection.cursor(
        row_factory=dict_row
    ) as cursor:

        cursor.execute(query, parameters)

        return cursor.fetchone()


# ==========================================================
# 3. ОТРИМАННЯ СПИСКУ ПЛАНІВ
# ==========================================================

def list_plans(
    connection: Connection,
    user_id: UUID,
    limit: int,
    offset: int,
    search: str | None = None,
    plan_type: str | None = None
) -> tuple[list[dict[str, Any]], int]:

    conditions = ["user_id = %s"]

    parameters = [user_id]

    # Пошук за назвою плану
    if search is not None:

        conditions.append("""
            STRPOS(
                LOWER(title),
                LOWER(%s)
            ) > 0
        """)

        parameters.append(search)

    # Фільтрація за типом плану
    if plan_type is not None:

        conditions.append(
            "plan_type = %s"
        )

        parameters.append(plan_type)

    where_clause = " AND ".join(conditions)

    count_query = f"""
        SELECT COUNT(*) AS total
        FROM study_plan.study_plans
        WHERE {where_clause}
    """

    items_query = f"""
        SELECT {PLAN_COLUMNS}
        FROM study_plan.study_plans
        WHERE {where_clause}
        ORDER BY title ASC, id ASC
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
# 4. ОТРИМАННЯ ОКРЕМОГО ПЛАНУ
# ==========================================================

def get_plan(
    connection: Connection,
    user_id: UUID,
    plan_id: UUID
) -> dict[str, Any] | None:

    query = f"""
        SELECT {PLAN_COLUMNS}
        FROM study_plan.study_plans
        WHERE id = %s
          AND user_id = %s
    """

    with connection.cursor(
        row_factory=dict_row
    ) as cursor:

        cursor.execute(
            query,
            (plan_id, user_id)
        )

        return cursor.fetchone()



# ==========================================================
# 4.1. ОТРИМАННЯ ВЛАСНИКА НАВЧАЛЬНОГО ПЛАНУ
# ==========================================================

def get_plan_owner_id(
    connection: Connection,
    plan_id: UUID
) -> UUID | None:
    """Отримання фактичного власника навчального плану."""

    query = """
        SELECT user_id
        FROM study_plan.study_plans
        WHERE id = %s
    """

    with connection.cursor(
        row_factory=dict_row
    ) as cursor:

        cursor.execute(
            query,
            (plan_id,)
        )

        result = cursor.fetchone()

        if result is None:
            return None

        return result["user_id"]


# ==========================================================
# 5. ЧАСТКОВЕ ОНОВЛЕННЯ ПЛАНУ
# ==========================================================

def update_plan(
    connection: Connection,
    user_id: UUID,
    plan_id: UUID,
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
            "Unsupported plan update field"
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
        sql.SQL(
            "updated_at = CURRENT_TIMESTAMP"
        )
    )

    query = sql.SQL("""
        UPDATE study_plan.study_plans
        SET {assignments}
        WHERE id = %s
          AND user_id = %s
        RETURNING {columns}
    """).format(
        assignments=sql.SQL(", ").join(assignments),
        columns=sql.SQL(PLAN_COLUMNS)
    )

    parameters.extend(
        [plan_id, user_id]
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
# 6. ВИДАЛЕННЯ ЗАЛЕЖНИХ РЕСУРСІВ ПЛАНУ
# ==========================================================

def delete_plan_resources(
    connection: Connection,
    user_id: UUID,
    plan_id: UUID
) -> None:
    """Видалення прямих і успадкованих ресурсів власного плану."""

    # Завдання можуть належати плану прямо або через модуль.
    task_query = """
        SELECT t.id
        FROM study_plan.study_tasks AS t
        LEFT JOIN study_plan.study_modules AS m ON m.id = t.module_id
        WHERE t.user_id = %s
          AND (t.plan_id = %s OR m.plan_id = %s)
    """

    with connection.cursor() as cursor:
        # Спочатку ресурси, що посилаються на завдання.
        for table in ("study_sessions", "important_events"):
            query = sql.SQL("""
                DELETE FROM study_plan.{table}
                WHERE user_id = %s
                  AND (plan_id = %s OR task_id IN ({tasks}))
            """).format(
                table=sql.Identifier(table),
                tasks=sql.SQL(task_query)
            )
            cursor.execute(query, (user_id, plan_id, user_id, plan_id, plan_id))

        cursor.execute(
            """DELETE FROM study_plan.study_tasks
               WHERE id IN (""" + task_query + ")",
            (user_id, plan_id, plan_id)
        )


# ==========================================================
# 8. ВИДАЛЕННЯ МОДУЛІВ НАВЧАЛЬНОГО ПЛАНУ
# ==========================================================

def delete_plan_modules(
    connection: Connection,
    user_id: UUID,
    plan_id: UUID
) -> int:
    """Видалення модулів після видалення залежних завдань."""

    query = """
        DELETE FROM study_plan.study_modules AS m

        USING study_plan.study_plans AS p

        WHERE m.plan_id = p.id
          AND p.id = %s
          AND p.user_id = %s
    """

    with connection.cursor() as cursor:

        cursor.execute(
            query,
            (plan_id, user_id)
        )

        return cursor.rowcount


# ==========================================================
# 9. ВИДАЛЕННЯ НАВЧАЛЬНОГО ПЛАНУ
# ==========================================================

def delete_plan(
    connection: Connection,
    user_id: UUID,
    plan_id: UUID
) -> bool:
    """Видалення навчального плану поточного користувача."""

    query = """
        DELETE FROM study_plan.study_plans

        WHERE id = %s
          AND user_id = %s

        RETURNING id
    """

    with connection.cursor() as cursor:

        cursor.execute(
            query,
            (plan_id, user_id)
        )

        return cursor.fetchone() is not None


# ==========================================================
# 10. ОТРИМАННЯ ДИСЦИПЛІН НАВЧАЛЬНОГО ПЛАНУ
# ==========================================================

def get_plan_subjects(
    connection: Connection,
    user_id: UUID,
    plan_id: UUID
) -> list[dict[str, Any]]:
    """Отримання дисциплін, доданих до навчального плану."""

    query = """
        SELECT
            s.id,
            s.name,
            s.short_name,
            s.academic_year,
            s.semester,
            s.assessment_type

        FROM study_plan.study_plan_subjects AS ps

        JOIN study_plan.subjects AS s
            ON s.id = ps.subject_id

        JOIN study_plan.study_plans AS p
            ON p.id = ps.plan_id

        WHERE ps.plan_id = %s
          AND p.user_id = %s
          AND s.user_id = p.user_id

        ORDER BY s.name ASC, s.id ASC
    """

    with connection.cursor(
        row_factory=dict_row
    ) as cursor:

        cursor.execute(
            query,
            (plan_id, user_id)
        )

        return cursor.fetchall()


# ==========================================================
# 11. ОТРИМАННЯ МОДУЛІВ НАВЧАЛЬНОГО ПЛАНУ
# ==========================================================

def get_plan_modules(
    connection: Connection,
    user_id: UUID,
    plan_id: UUID
) -> list[dict[str, Any]]:
    """Отримання модулів навчального плану."""

    query = """
        SELECT
            m.id,
            m.plan_id,
            m.subject_id,
            m.title,
            m.description,
            m.position

        FROM study_plan.study_modules AS m

        JOIN study_plan.study_plans AS p
            ON p.id = m.plan_id

        WHERE m.plan_id = %s
          AND p.user_id = %s

        ORDER BY
            m.subject_id ASC NULLS FIRST,
            m.position ASC,
            m.id ASC
    """

    with connection.cursor(
        row_factory=dict_row
    ) as cursor:

        cursor.execute(
            query,
            (plan_id, user_id)
        )

        return cursor.fetchall()


# ==========================================================
# 12. ОТРИМАННЯ ЗАВДАНЬ НАВЧАЛЬНОГО ПЛАНУ
# ==========================================================

def get_plan_tasks(
    connection: Connection,
    user_id: UUID,
    plan_id: UUID
) -> list[dict[str, Any]]:
    """Отримання прямих і успадкованих завдань плану."""

    query = """
        SELECT
            t.id,

            COALESCE(
                m.plan_id,
                t.plan_id
            ) AS plan_id,

            COALESCE(
                m.subject_id,
                t.subject_id
            ) AS subject_id,

            t.module_id,
            t.task_type,
            t.task_number,
            t.title,
            t.description

        FROM study_plan.study_tasks AS t

        LEFT JOIN study_plan.study_modules AS m
            ON m.id = t.module_id

        WHERE t.user_id = %s

          AND COALESCE(
                m.plan_id,
                t.plan_id
              ) = %s

        ORDER BY
            t.title ASC,
            t.id ASC
    """

    with connection.cursor(
        row_factory=dict_row
    ) as cursor:

        cursor.execute(
            query,
            (user_id, plan_id)
        )

        return cursor.fetchall()


# ==========================================================
# 13. ОТРИМАННЯ НАВЧАЛЬНИХ СЕСІЙ ПЛАНУ
# ==========================================================

def get_plan_sessions(
    connection: Connection,
    user_id: UUID,
    plan_id: UUID
) -> list[dict[str, Any]]:
    """Отримання прямих і успадкованих навчальних сесій."""

    query = """
        SELECT
            ss.id,

            COALESCE(
                m.plan_id,
                t.plan_id,
                ss.plan_id
            ) AS plan_id,

            COALESCE(
                m.subject_id,
                t.subject_id,
                ss.subject_id
            ) AS subject_id,

            ss.task_id,
            ss.session_type,
            ss.title,
            ss.description,
            ss.start_at,
            ss.end_at

        FROM study_plan.study_sessions AS ss

        LEFT JOIN study_plan.study_tasks AS t
            ON t.id = ss.task_id
            AND t.user_id = ss.user_id

        LEFT JOIN study_plan.study_modules AS m
            ON m.id = t.module_id

        WHERE ss.user_id = %s

          AND COALESCE(
                m.plan_id,
                t.plan_id,
                ss.plan_id
              ) = %s

        ORDER BY
            ss.start_at ASC,
            ss.id ASC
    """

    with connection.cursor(
        row_factory=dict_row
    ) as cursor:

        cursor.execute(
            query,
            (user_id, plan_id)
        )

        return cursor.fetchall()


# ==========================================================
# 14. ОТРИМАННЯ ВАЖЛИВИХ ПОДІЙ ПЛАНУ
# ==========================================================

def get_plan_events(
    connection: Connection,
    user_id: UUID,
    plan_id: UUID
) -> list[dict[str, Any]]:
    """Отримання важливих подій та їхнього фактичного контексту."""

    query = """
        SELECT
            e.id,

            COALESCE(
                m.plan_id,
                t.plan_id,
                e.plan_id
            ) AS plan_id,

            COALESCE(
                m.subject_id,
                t.subject_id,
                c.subject_id,
                e.subject_id
            ) AS subject_id,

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

            e.event_url

        FROM study_plan.important_events AS e

        LEFT JOIN study_plan.study_tasks AS t
            ON t.id = e.task_id
            AND t.user_id = e.user_id

        LEFT JOIN study_plan.study_modules AS m
            ON m.id = t.module_id

        LEFT JOIN study_plan.scheduled_classes AS c
            ON c.id = e.class_id

        WHERE e.user_id = %s

          AND COALESCE(
                m.plan_id,
                t.plan_id,
                e.plan_id
              ) = %s

        ORDER BY
            COALESCE(c.start_at, e.start_at)
                ASC NULLS LAST,
            e.event_date ASC NULLS LAST,
            e.id ASC
    """

    with connection.cursor(
        row_factory=dict_row
    ) as cursor:

        cursor.execute(
            query,
            (user_id, plan_id)
        )

        return cursor.fetchall()
