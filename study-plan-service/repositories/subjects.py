
"""
Репозиторій навчальних дисциплін Study Plan Service.

Модуль забезпечує виконання параметризованих SQL-запитів.
Управління транзакціями здійснюється сервісним рівнем.
"""

from typing import Any
from uuid import UUID

from psycopg import Connection, sql
from psycopg.rows import dict_row


# ==========================================================
# 1. СПІЛЬНІ ПАРАМЕТРИ РЕПОЗИТОРІЮ
# ==========================================================

SUBJECT_COLUMNS = """
    id,
    user_id,
    name,
    short_name,
    description,
    academic_year,
    semester,
    assessment_type,
    created_at,
    updated_at
"""


# Поля, які дозволено оновлювати
UPDATABLE_FIELDS = (
    "name",
    "short_name",
    "description",
    "academic_year",
    "semester",
    "assessment_type"
)


# ==========================================================
# 2. СТВОРЕННЯ ДИСЦИПЛІНИ
# ==========================================================

def create_subject(
    connection: Connection,
    user_id: UUID,
    data: dict[str, Any]
) -> dict[str, Any]:
    """Створення нового запису навчальної дисципліни."""

    query = f"""
        INSERT INTO study_plan.subjects (
            user_id,
            name,
            short_name,
            description,
            academic_year,
            semester,
            assessment_type
        )
        VALUES (
            %s, %s, %s, %s, %s, %s, %s
        )
        RETURNING {SUBJECT_COLUMNS}
    """

    parameters = (
        user_id,
        data["name"],
        data.get("short_name"),
        data.get("description"),
        data.get("academic_year"),
        data.get("semester"),
        data.get("assessment_type")
    )

    with connection.cursor(
        row_factory=dict_row
    ) as cursor:

        cursor.execute(
            query,
            parameters
        )

        return cursor.fetchone()


# ==========================================================
# 3. ОТРИМАННЯ СПИСКУ ДИСЦИПЛІН
# ==========================================================

def list_subjects(
    connection: Connection,
    user_id: UUID,
    limit: int,
    offset: int,
    search: str | None = None,
    academic_year: str | None = None,
    semester: int | None = None,
    assessment_type: str | None = None
) -> tuple[list[dict[str, Any]], int]:
    """Отримання дисциплін із пошуком, фільтрами та пагінацією."""

    # Обов'язкова фільтрація за власником
    conditions = ["user_id = %s"]

    parameters = [user_id]

    # Пошук за повною або скороченою назвою
    if search is not None:

        conditions.append("""
            (
                STRPOS(
                    LOWER(name),
                    LOWER(%s)
                ) > 0

                OR

                STRPOS(
                    LOWER(COALESCE(short_name, '')),
                    LOWER(%s)
                ) > 0
            )
        """)

        parameters.extend(
            [search, search]
        )

    # Фільтрація за навчальним роком
    if academic_year is not None:

        conditions.append(
            "academic_year = %s"
        )

        parameters.append(academic_year)

    # Фільтрація за семестром
    if semester is not None:

        conditions.append(
            "semester = %s"
        )

        parameters.append(semester)

    # Фільтрація за типом підсумкового контролю
    if assessment_type is not None:

        conditions.append(
            "assessment_type = %s"
        )

        parameters.append(assessment_type)

    where_clause = " AND ".join(conditions)

    # Запит для визначення загальної кількості записів
    count_query = f"""
        SELECT COUNT(*) AS total
        FROM study_plan.subjects
        WHERE {where_clause}
    """

    # Запит для отримання поточної сторінки
    items_query = f"""
        SELECT {SUBJECT_COLUMNS}
        FROM study_plan.subjects
        WHERE {where_clause}
        ORDER BY name ASC, id ASC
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
# 4. ОТРИМАННЯ ОКРЕМОЇ ДИСЦИПЛІНИ
# ==========================================================

def get_subject(
    connection: Connection,
    user_id: UUID,
    subject_id: UUID
) -> dict[str, Any] | None:
    """Отримання дисципліни за ідентифікатором та власником."""

    query = f"""
        SELECT {SUBJECT_COLUMNS}
        FROM study_plan.subjects
        WHERE id = %s
          AND user_id = %s
    """

    with connection.cursor(
        row_factory=dict_row
    ) as cursor:

        cursor.execute(
            query,
            (subject_id, user_id)
        )

        return cursor.fetchone()


# ==========================================================
# 5. ЧАСТКОВЕ ОНОВЛЕННЯ ДИСЦИПЛІНИ
# ==========================================================

def update_subject(
    connection: Connection,
    user_id: UUID,
    subject_id: UUID,
    data: dict[str, Any]
) -> dict[str, Any] | None:
    """Оновлення лише явно переданих полів дисципліни."""

    if not data:
        raise ValueError(
            "Update data cannot be empty"
        )

    # Заборона оновлення службових та невідомих полів
    if any(
        field not in UPDATABLE_FIELDS
        for field in data
    ):
        raise ValueError(
            "Unsupported subject update field"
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

            parameters.append(
                data[field]
            )

    # Автоматичне оновлення часової позначки
    assignments.append(
        sql.SQL(
            "updated_at = CURRENT_TIMESTAMP"
        )
    )

    query = sql.SQL("""
        UPDATE study_plan.subjects
        SET {assignments}
        WHERE id = %s
          AND user_id = %s
        RETURNING {columns}
    """).format(
        assignments=sql.SQL(", ").join(assignments),
        columns=sql.SQL(SUBJECT_COLUMNS)
    )

    parameters.extend(
        [subject_id, user_id]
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
# 6. ВИДАЛЕННЯ ДИСЦИПЛІНИ
# ==========================================================

def delete_subject(
    connection: Connection,
    user_id: UUID,
    subject_id: UUID
) -> bool:
    """Видалення власної дисципліни та її залежностей в одній транзакції."""
    task_query = """
        SELECT t.id FROM study_plan.study_tasks AS t
        LEFT JOIN study_plan.study_modules AS m ON m.id = t.module_id
        WHERE t.user_id = %s AND (t.subject_id = %s OR m.subject_id = %s)
    """
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id FROM study_plan.subjects
            WHERE id = %s AND user_id = %s FOR UPDATE
        """, (subject_id, user_id))
        if cursor.fetchone() is None:
            return False

        cursor.execute("""
            DELETE FROM study_plan.study_sessions
            WHERE user_id = %s AND (subject_id = %s OR task_id IN (""" + task_query + "))",
            (user_id, subject_id, user_id, subject_id, subject_id)
        )
        cursor.execute("""
            DELETE FROM study_plan.important_events
            WHERE user_id = %s AND (subject_id = %s OR task_id IN (""" + task_query + """)
                OR class_id IN (SELECT id FROM study_plan.scheduled_classes WHERE subject_id = %s))
        """, (user_id, subject_id, user_id, subject_id, subject_id, subject_id))
        cursor.execute(
            "DELETE FROM study_plan.study_tasks WHERE id IN (" + task_query + ")",
            (user_id, subject_id, subject_id)
        )
        cursor.execute("""
            DELETE FROM study_plan.scheduled_classes WHERE subject_id = %s
        """, (subject_id,))
        cursor.execute("""
            DELETE FROM study_plan.study_modules AS m
            USING study_plan.study_plans AS p
            WHERE m.plan_id = p.id AND m.subject_id = %s AND p.user_id = %s
        """, (subject_id, user_id))
        # Наявні CASCADE видаляють налаштування типів занять і зв'язки з планами.
        cursor.execute("""
            DELETE FROM study_plan.subjects
            WHERE id = %s AND user_id = %s RETURNING id
        """, (subject_id, user_id))
        return cursor.fetchone() is not None


# ==========================================================
# 7. ОТРИМАННЯ ЗАВДАНЬ ДИСЦИПЛІНИ
# ==========================================================

def get_subject_task_ids(
    connection: Connection,
    user_id: UUID,
    subject_id: UUID
) -> list[UUID]:

    """Отримання ідентифікаторів залежних завдань."""

    with connection.cursor() as cursor:

        cursor.execute(
            """
            SELECT t.id

            FROM study_plan.study_tasks AS t

            LEFT JOIN study_plan.study_modules AS m
                ON m.id = t.module_id

            WHERE t.user_id = %s

              AND (
                  t.subject_id = %s
                  OR m.subject_id = %s
              )

            ORDER BY t.id
            """,
            (
                user_id,
                subject_id,
                subject_id
            )
        )

        return [
            row[0]
            for row in cursor.fetchall()
        ]


# ==========================================================
# 8. ОТРИМАННЯ МОДУЛІВ ДИСЦИПЛІНИ
# ==========================================================

def get_subject_modules(
    connection: Connection,
    user_id: UUID,
    subject_id: UUID
) -> list[dict]:

    """Отримання модулів, пов'язаних із дисципліною."""

    with connection.cursor(
        row_factory=dict_row
    ) as cursor:

        cursor.execute(
            """
            SELECT
                m.id,
                m.plan_id

            FROM study_plan.study_modules AS m

            JOIN study_plan.study_plans AS p
                ON p.id = m.plan_id

            WHERE p.user_id = %s
              AND m.subject_id = %s

            ORDER BY m.id
            """,
            (
                user_id,
                subject_id
            )
        )

        return cursor.fetchall()
