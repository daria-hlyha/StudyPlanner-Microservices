
"""
Репозиторій навчальних занять Study Plan Service.

CRUD-операції, фільтрація за розкладом,
перевірка власності та збереження пов'язаних подій.
"""

from datetime import datetime
from typing import Any
from uuid import UUID

from psycopg import Connection, sql
from psycopg.rows import dict_row


# ==========================================================
# 1. СПІЛЬНІ ПАРАМЕТРИ
# ==========================================================

CLASS_COLUMNS = """
    c.id,
    c.subject_id,
    c.class_type,
    c.class_number,
    c.education_format,
    c.start_at,
    c.end_at,
    c.teacher,
    c.classroom,
    c.meeting_url,
    c.description,
    c.created_at,
    c.updated_at
"""


CLASS_FROM = """
    FROM study_plan.scheduled_classes AS c

    JOIN study_plan.subjects AS s
        ON s.id = c.subject_id
"""


UPDATABLE_FIELDS = (
    "subject_id",
    "class_type",
    "class_number",
    "education_format",
    "start_at",
    "end_at",
    "teacher",
    "classroom",
    "meeting_url",
    "description"
)


# ==========================================================
# 2. СТВОРЕННЯ НАВЧАЛЬНОГО ЗАНЯТТЯ
# ==========================================================

def create_class(
    connection: Connection,
    user_id: UUID,
    data: dict[str, Any]
) -> dict[str, Any] | None:

    query = f"""
        INSERT INTO study_plan.scheduled_classes AS c (
            subject_id,
            class_type,
            class_number,
            education_format,
            start_at,
            end_at,
            teacher,
            classroom,
            meeting_url,
            description
        )

        SELECT
            s.id,
            %s,
            %s,
            %s,
            %s,
            %s,
            %s,
            %s,
            %s,
            %s

        FROM study_plan.subjects AS s

        WHERE s.id = %s
          AND s.user_id = %s

        RETURNING {CLASS_COLUMNS}
    """

    parameters = (
        data["class_type"],
        data.get("class_number"),
        data.get("education_format"),
        data["start_at"],
        data["end_at"],
        data.get("teacher"),
        data.get("classroom"),
        data.get("meeting_url"),
        data.get("description"),
        data["subject_id"],
        user_id
    )

    with connection.cursor(
        row_factory=dict_row
    ) as cursor:

        cursor.execute(query, parameters)

        return cursor.fetchone()


# ==========================================================
# 3. ОТРИМАННЯ СПИСКУ НАВЧАЛЬНИХ ЗАНЯТЬ
# ==========================================================

def list_classes(
    connection: Connection,
    user_id: UUID,
    limit: int,
    offset: int,
    subject_id: UUID | None = None,
    class_type: str | None = None,
    education_format: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    search: str | None = None
) -> tuple[list[dict[str, Any]], int]:

    conditions = ["s.user_id = %s"]

    parameters = [user_id]

    if subject_id is not None:

        conditions.append("c.subject_id = %s")
        parameters.append(subject_id)

    if class_type is not None:

        conditions.append("c.class_type = %s")
        parameters.append(class_type)

    if education_format is not None:

        conditions.append("c.education_format = %s")
        parameters.append(education_format)

    # Заняття повинно перетинатися
    # із заданим часовим інтервалом
    if date_from is not None:

        conditions.append("c.end_at > %s")
        parameters.append(date_from)

    if date_to is not None:

        conditions.append("c.start_at < %s")
        parameters.append(date_to)

    # Пошук за дисципліною, викладачем,
    # аудиторією або описом заняття
    if search is not None:

        conditions.append("""
            (
                STRPOS(LOWER(s.name), LOWER(%s)) > 0

                OR STRPOS(
                    LOWER(COALESCE(s.short_name, '')),
                    LOWER(%s)
                ) > 0

                OR STRPOS(
                    LOWER(COALESCE(c.teacher, '')),
                    LOWER(%s)
                ) > 0

                OR STRPOS(
                    LOWER(COALESCE(c.classroom, '')),
                    LOWER(%s)
                ) > 0

                OR STRPOS(
                    LOWER(COALESCE(c.description, '')),
                    LOWER(%s)
                ) > 0
            )
        """)

        parameters.extend([search] * 5)

    where_clause = " AND ".join(conditions)

    count_query = f"""
        SELECT COUNT(*) AS total

        {CLASS_FROM}

        WHERE {where_clause}
    """

    items_query = f"""
        SELECT {CLASS_COLUMNS}

        {CLASS_FROM}

        WHERE {where_clause}

        ORDER BY
            c.start_at ASC,
            c.id ASC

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
# 4. ОТРИМАННЯ ОКРЕМОГО ЗАНЯТТЯ
# ==========================================================

def get_class(
    connection: Connection,
    user_id: UUID,
    class_id: UUID
) -> dict[str, Any] | None:

    query = f"""
        SELECT {CLASS_COLUMNS}

        {CLASS_FROM}

        WHERE c.id = %s
          AND s.user_id = %s
    """

    with connection.cursor(
        row_factory=dict_row
    ) as cursor:

        cursor.execute(
            query,
            (class_id, user_id)
        )

        return cursor.fetchone()


# ==========================================================
# 5. ОНОВЛЕННЯ НАВЧАЛЬНОГО ЗАНЯТТЯ
# ==========================================================

def update_class(
    connection: Connection,
    user_id: UUID,
    class_id: UUID,
    data: dict[str, Any]
) -> dict[str, Any] | None:

    if not data:
        raise ValueError("Update data cannot be empty")

    if any(
        field not in UPDATABLE_FIELDS
        for field in data
    ):
        raise ValueError("Unsupported class update field")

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
        UPDATE study_plan.scheduled_classes AS c

        SET {assignments}

        FROM study_plan.subjects AS s

        WHERE c.subject_id = s.id
          AND c.id = %s
          AND s.user_id = %s

        RETURNING {columns}
    """).format(
        assignments=sql.SQL(", ").join(assignments),
        columns=sql.SQL(CLASS_COLUMNS)
    )

    parameters.extend([class_id, user_id])

    with connection.cursor(
        row_factory=dict_row
    ) as cursor:

        cursor.execute(
            query,
            tuple(parameters)
        )

        return cursor.fetchone()


# ==========================================================
# 6. ПЕРЕВІРКА ПОВ'ЯЗАНИХ ПОДІЙ
# ==========================================================

def has_class_events(
    connection: Connection,
    user_id: UUID,
    class_id: UUID
) -> bool:

    query = """
        SELECT EXISTS (

            SELECT 1

            FROM study_plan.important_events AS e

            WHERE e.class_id = %s
              AND e.user_id = %s
        )
    """

    with connection.cursor() as cursor:

        cursor.execute(
            query,
            (class_id, user_id)
        )

        return cursor.fetchone()[0]


# ==========================================================
# 7. ЗБЕРЕЖЕННЯ ПОВ'ЯЗАНИХ ВАЖЛИВИХ ПОДІЙ
# ==========================================================

def detach_class_events(
    connection: Connection,
    user_id: UUID,
    class_id: UUID
) -> int:
    """
    Збереження часу та дисципліни подій
    перед видаленням навчального заняття.
    """

    query = """
        UPDATE study_plan.important_events AS e

        SET
            class_id = NULL,

            event_date = NULL,

            start_at = c.start_at,

            end_at = c.end_at,

            subject_id = CASE

                -- Якщо дисципліна успадковується
                -- від завдання, не дублюємо її
                WHEN EXISTS (

                    SELECT 1

                    FROM study_plan.study_tasks AS t

                    LEFT JOIN study_plan.study_modules AS m
                        ON m.id = t.module_id

                    WHERE t.id = e.task_id
                      AND t.user_id = e.user_id

                      AND COALESCE(
                            m.subject_id,
                            t.subject_id
                          ) IS NOT NULL

                ) THEN NULL

                -- Інакше зберігаємо дисципліну заняття
                ELSE c.subject_id

            END,

            updated_at = CURRENT_TIMESTAMP

        FROM study_plan.scheduled_classes AS c

        JOIN study_plan.subjects AS s
            ON s.id = c.subject_id

        WHERE e.class_id = c.id
          AND c.id = %s
          AND s.user_id = %s
          AND e.user_id = s.user_id
    """

    with connection.cursor() as cursor:

        cursor.execute(
            query,
            (class_id, user_id)
        )

        return cursor.rowcount


# ==========================================================
# 8. ВИДАЛЕННЯ НАВЧАЛЬНОГО ЗАНЯТТЯ
# ==========================================================

def delete_class(
    connection: Connection,
    user_id: UUID,
    class_id: UUID
) -> bool:

    query = """
        DELETE FROM study_plan.scheduled_classes AS c

        USING study_plan.subjects AS s

        WHERE c.subject_id = s.id
          AND c.id = %s
          AND s.user_id = %s

        RETURNING c.id
    """

    with connection.cursor() as cursor:

        cursor.execute(
            query,
            (class_id, user_id)
        )

        return cursor.fetchone() is not None
