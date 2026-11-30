
"""
Репозиторій зв'язків навчальних планів із дисциплінами.

Забезпечує параметризовані SQL-запити,
перевірку залежностей та управління зв'язками.
"""

from typing import Any
from uuid import UUID

from psycopg import Connection
from psycopg.rows import dict_row


# ==========================================================
# 1. ОТРИМАННЯ ДИСЦИПЛІН НАВЧАЛЬНОГО ПЛАНУ
# ==========================================================

def list_plan_subjects(
    connection: Connection,
    user_id: UUID,
    plan_id: UUID,
    limit: int,
    offset: int
) -> tuple[list[dict[str, Any]], int]:

    from_clause = """
        FROM study_plan.study_plan_subjects AS ps

        JOIN study_plan.study_plans AS p
            ON p.id = ps.plan_id

        JOIN study_plan.subjects AS s
            ON s.id = ps.subject_id

        WHERE ps.plan_id = %s
          AND p.user_id = %s
          AND s.user_id = p.user_id
    """

    count_query = f"""
        SELECT COUNT(*) AS total
        {from_clause}
    """

    items_query = f"""
        SELECT
            s.id,
            s.name,
            s.short_name,
            s.academic_year,
            s.semester,
            s.assessment_type

        {from_clause}

        ORDER BY s.name ASC, s.id ASC

        LIMIT %s
        OFFSET %s
    """

    with connection.cursor(
        row_factory=dict_row
    ) as cursor:

        cursor.execute(
            count_query,
            (plan_id, user_id)
        )

        total = cursor.fetchone()["total"]

        cursor.execute(
            items_query,
            (plan_id, user_id, limit, offset)
        )

        items = cursor.fetchall()

    return items, total


# ==========================================================
# 2. ПЕРЕВІРКА ІСНУВАННЯ ЗВ'ЯЗКУ
# ==========================================================

def plan_subject_exists(
    connection: Connection,
    user_id: UUID,
    plan_id: UUID,
    subject_id: UUID
) -> bool:

    query = """
        SELECT EXISTS (

            SELECT 1

            FROM study_plan.study_plan_subjects AS ps

            JOIN study_plan.study_plans AS p
                ON p.id = ps.plan_id

            JOIN study_plan.subjects AS s
                ON s.id = ps.subject_id

            WHERE ps.plan_id = %s
              AND ps.subject_id = %s
              AND p.user_id = %s
              AND s.user_id = p.user_id
        )
    """

    with connection.cursor() as cursor:

        cursor.execute(
            query,
            (plan_id, subject_id, user_id)
        )

        return cursor.fetchone()[0]


# ==========================================================
# 3. ДОДАВАННЯ ДИСЦИПЛІНИ ДО ПЛАНУ
# ==========================================================

def add_plan_subject(
    connection: Connection,
    user_id: UUID,
    plan_id: UUID,
    subject_id: UUID
) -> bool:

    query = """
        INSERT INTO study_plan.study_plan_subjects (
            plan_id,
            subject_id
        )

        SELECT
            p.id,
            s.id

        FROM study_plan.study_plans AS p

        CROSS JOIN study_plan.subjects AS s

        WHERE p.id = %s
          AND s.id = %s
          AND p.user_id = %s
          AND s.user_id = p.user_id

        ON CONFLICT (plan_id, subject_id)
        DO NOTHING

        RETURNING subject_id
    """

    with connection.cursor() as cursor:

        cursor.execute(
            query,
            (plan_id, subject_id, user_id)
        )

        return cursor.fetchone() is not None


# ==========================================================
# 4. ПЕРЕВІРКА ЗАЛЕЖНИХ НАВЧАЛЬНИХ РЕСУРСІВ
# ==========================================================

def has_plan_subject_dependencies(
    connection: Connection,
    user_id: UUID,
    plan_id: UUID,
    subject_id: UUID
) -> bool:
    """
    Перевірка прямих та успадкованих зв'язків
    навчальних ресурсів із планом і дисципліною.
    """

    query = """
        WITH target AS (

            SELECT
                %s::uuid AS user_id,
                %s::uuid AS plan_id,
                %s::uuid AS subject_id

        )

        SELECT EXISTS (

            -- 1. Навчальні модулі дисципліни

            SELECT 1

            FROM study_plan.study_modules AS m

            CROSS JOIN target AS x

            WHERE m.plan_id = x.plan_id
              AND m.subject_id = x.subject_id

            UNION ALL

            -- 2. Прямі та успадковані завдання

            SELECT 1

            FROM study_plan.study_tasks AS t

            LEFT JOIN study_plan.study_modules AS m
                ON m.id = t.module_id

            CROSS JOIN target AS x

            WHERE t.user_id = x.user_id

              AND COALESCE(
                    m.plan_id,
                    t.plan_id
                  ) = x.plan_id

              AND COALESCE(
                    m.subject_id,
                    t.subject_id
                  ) = x.subject_id

            UNION ALL

            -- 3. Прямі та успадковані навчальні сесії

            SELECT 1

            FROM study_plan.study_sessions AS ss

            LEFT JOIN study_plan.study_tasks AS t
                ON t.id = ss.task_id
                AND t.user_id = ss.user_id

            LEFT JOIN study_plan.study_modules AS m
                ON m.id = t.module_id

            CROSS JOIN target AS x

            WHERE ss.user_id = x.user_id

              AND COALESCE(
                    m.plan_id,
                    t.plan_id,
                    ss.plan_id
                  ) = x.plan_id

              AND COALESCE(
                    m.subject_id,
                    t.subject_id,
                    ss.subject_id
                  ) = x.subject_id

            UNION ALL

            -- 4. Прямі та успадковані важливі події

            SELECT 1

            FROM study_plan.important_events AS e

            LEFT JOIN study_plan.study_tasks AS t
                ON t.id = e.task_id
                AND t.user_id = e.user_id

            LEFT JOIN study_plan.study_modules AS m
                ON m.id = t.module_id

            LEFT JOIN study_plan.scheduled_classes AS c
                ON c.id = e.class_id

            CROSS JOIN target AS x

            WHERE e.user_id = x.user_id

              AND COALESCE(
                    m.plan_id,
                    t.plan_id,
                    e.plan_id
                  ) = x.plan_id

              AND COALESCE(
                    m.subject_id,
                    t.subject_id,
                    c.subject_id,
                    e.subject_id
                  ) = x.subject_id
        )
    """

    with connection.cursor() as cursor:

        cursor.execute(
            query,
            (user_id, plan_id, subject_id)
        )

        return cursor.fetchone()[0]


# ==========================================================
# 5. ВИДАЛЕННЯ ЗВ'ЯЗКУ
# ==========================================================

def delete_plan_subject(
    connection: Connection,
    user_id: UUID,
    plan_id: UUID,
    subject_id: UUID
) -> bool:

    query = """
        DELETE FROM study_plan.study_plan_subjects AS ps

        USING
            study_plan.study_plans AS p,
            study_plan.subjects AS s

        WHERE ps.plan_id = p.id
          AND ps.subject_id = s.id
          AND ps.plan_id = %s
          AND ps.subject_id = %s
          AND p.user_id = %s
          AND s.user_id = p.user_id

        RETURNING ps.subject_id
    """

    with connection.cursor() as cursor:

        cursor.execute(
            query,
            (plan_id, subject_id, user_id)
        )

        return cursor.fetchone() is not None
