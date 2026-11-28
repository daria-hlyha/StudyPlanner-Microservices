
"""
Репозиторій типів навчальних занять дисципліни.

Забезпечує параметризовані SQL-запити,
перевірку залежностей та управління налаштуваннями.
"""

from typing import Any
from uuid import UUID

from psycopg import Connection
from psycopg.rows import dict_row


# ==========================================================
# 1. СТВОРЕННЯ ТИПУ НАВЧАЛЬНОГО ЗАНЯТТЯ
# ==========================================================

def create_subject_class_type(
    connection: Connection,
    user_id: UUID,
    subject_id: UUID,
    class_type: str,
    total_classes: int | None
) -> dict[str, Any] | None:
    """Створення налаштування типу заняття."""

    query = """
        INSERT INTO study_plan.subject_class_types (
            subject_id,
            class_type,
            total_classes
        )

        SELECT
            s.id,
            %s,
            %s

        FROM study_plan.subjects AS s

        WHERE s.id = %s
          AND s.user_id = %s

        ON CONFLICT (subject_id, class_type)
        DO NOTHING

        RETURNING
            subject_id,
            class_type,
            total_classes
    """

    with connection.cursor(
        row_factory=dict_row
    ) as cursor:

        cursor.execute(
            query,
            (
                class_type,
                total_classes,
                subject_id,
                user_id
            )
        )

        return cursor.fetchone()


# ==========================================================
# 2. ОТРИМАННЯ СПИСКУ ТИПІВ ЗАНЯТЬ
# ==========================================================

def list_subject_class_types(
    connection: Connection,
    user_id: UUID,
    subject_id: UUID,
    limit: int,
    offset: int
) -> tuple[list[dict[str, Any]], int]:
    """Отримання типів занять із пагінацією."""

    from_clause = """
        FROM study_plan.subject_class_types AS ct

        JOIN study_plan.subjects AS s
            ON s.id = ct.subject_id

        WHERE ct.subject_id = %s
          AND s.user_id = %s
    """

    count_query = f"""
        SELECT COUNT(*) AS total
        {from_clause}
    """

    items_query = f"""
        SELECT
            ct.subject_id,
            ct.class_type,
            ct.total_classes

        {from_clause}

        ORDER BY ct.class_type ASC

        LIMIT %s
        OFFSET %s
    """

    with connection.cursor(
        row_factory=dict_row
    ) as cursor:

        cursor.execute(
            count_query,
            (subject_id, user_id)
        )

        total = cursor.fetchone()["total"]

        cursor.execute(
            items_query,
            (
                subject_id,
                user_id,
                limit,
                offset
            )
        )

        items = cursor.fetchall()

    return items, total


# ==========================================================
# 3. ОТРИМАННЯ ОКРЕМОГО ТИПУ ЗАНЯТТЯ
# ==========================================================

def get_subject_class_type(
    connection: Connection,
    user_id: UUID,
    subject_id: UUID,
    class_type: str
) -> dict[str, Any] | None:
    """Отримання налаштування власної дисципліни."""

    query = """
        SELECT
            ct.subject_id,
            ct.class_type,
            ct.total_classes

        FROM study_plan.subject_class_types AS ct

        JOIN study_plan.subjects AS s
            ON s.id = ct.subject_id

        WHERE ct.subject_id = %s
          AND ct.class_type = %s
          AND s.user_id = %s
    """

    with connection.cursor(
        row_factory=dict_row
    ) as cursor:

        cursor.execute(
            query,
            (subject_id, class_type, user_id)
        )

        return cursor.fetchone()


# ==========================================================
# 4. ОТРИМАННЯ НАЙБІЛЬШОГО НОМЕРА ЗАНЯТТЯ
# ==========================================================

def get_max_class_number(
    connection: Connection,
    user_id: UUID,
    subject_id: UUID,
    class_type: str
) -> int | None:
    """Визначення найбільшого номера запланованого заняття."""

    query = """
        SELECT MAX(c.class_number)

        FROM study_plan.scheduled_classes AS c

        JOIN study_plan.subjects AS s
            ON s.id = c.subject_id

        WHERE c.subject_id = %s
          AND c.class_type = %s
          AND s.user_id = %s
    """

    with connection.cursor() as cursor:

        cursor.execute(
            query,
            (subject_id, class_type, user_id)
        )

        return cursor.fetchone()[0]


# ==========================================================
# 5. ОНОВЛЕННЯ КІЛЬКОСТІ ЗАНЯТЬ
# ==========================================================

def update_subject_class_type(
    connection: Connection,
    user_id: UUID,
    subject_id: UUID,
    class_type: str,
    total_classes: int | None
) -> dict[str, Any] | None:
    """Оновлення загальної кількості навчальних занять."""

    query = """
        UPDATE study_plan.subject_class_types AS ct

        SET total_classes = %s

        FROM study_plan.subjects AS s

        WHERE ct.subject_id = s.id
          AND ct.subject_id = %s
          AND ct.class_type = %s
          AND s.user_id = %s

        RETURNING
            ct.subject_id,
            ct.class_type,
            ct.total_classes
    """

    with connection.cursor(
        row_factory=dict_row
    ) as cursor:

        cursor.execute(
            query,
            (
                total_classes,
                subject_id,
                class_type,
                user_id
            )
        )

        return cursor.fetchone()


# ==========================================================
# 6. ПЕРЕВІРКА ЗАЛЕЖНИХ ЗАНЯТЬ
# ==========================================================

def has_scheduled_classes(
    connection: Connection,
    user_id: UUID,
    subject_id: UUID,
    class_type: str
) -> bool:
    """Перевірка наявності запланованих занять."""

    query = """
        SELECT EXISTS (

            SELECT 1

            FROM study_plan.scheduled_classes AS c

            JOIN study_plan.subjects AS s
                ON s.id = c.subject_id

            WHERE c.subject_id = %s
              AND c.class_type = %s
              AND s.user_id = %s
        )
    """

    with connection.cursor() as cursor:

        cursor.execute(
            query,
            (subject_id, class_type, user_id)
        )

        return cursor.fetchone()[0]


# ==========================================================
# 7. ВИДАЛЕННЯ ТИПУ ЗАНЯТТЯ
# ==========================================================

def delete_subject_class_type(
    connection: Connection,
    user_id: UUID,
    subject_id: UUID,
    class_type: str
) -> bool:
    """Видалення налаштування типу заняття."""

    query = """
        DELETE FROM study_plan.subject_class_types AS ct

        USING study_plan.subjects AS s

        WHERE ct.subject_id = s.id
          AND ct.subject_id = %s
          AND ct.class_type = %s
          AND s.user_id = %s

        RETURNING ct.class_type
    """

    with connection.cursor() as cursor:

        cursor.execute(
            query,
            (subject_id, class_type, user_id)
        )

        return cursor.fetchone() is not None
