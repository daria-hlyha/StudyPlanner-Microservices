
"""
Репозиторій навчального календаря.

Отримання занять, сесій та подій з PostgreSQL
з урахуванням власності, часу та навчального контексту.
"""

from datetime import datetime
from typing import Any
from uuid import UUID

from psycopg import Connection
from psycopg.rows import dict_row


# ==========================================================
# 1. SQL-КОНСТРУКЦІЇ
# ==========================================================

MAX_CALENDAR_ITEMS = 10_000


CLASS_QUERY = """
    SELECT
        c.id,
        'class' AS item_type,
        c.class_type AS type_code,
        NULL::text AS title,
        c.description,

        c.subject_id,
        s.name AS subject_name,

        NULL::uuid AS plan_id,
        NULL::uuid AS module_id,
        NULL::uuid AS task_id,
        c.id AS class_id,

        NULL::date AS event_date,

        c.start_at,
        c.end_at,

        jsonb_build_object(
            'class_number', c.class_number,
            'education_format', c.education_format,
            'teacher', c.teacher,
            'classroom', c.classroom,
            'meeting_url', c.meeting_url
        ) AS details

    FROM study_plan.scheduled_classes AS c

    JOIN study_plan.subjects AS s
        ON s.id = c.subject_id

    WHERE s.user_id = %s
      AND c.end_at > %s
      AND c.start_at < %s
"""


SESSION_QUERY = """
    SELECT
        ss.id,
        'session' AS item_type,
        ss.session_type AS type_code,
        ss.title,
        ss.description,

        COALESCE(
            m.subject_id,
            t.subject_id,
            ss.subject_id
        ) AS subject_id,

        s.name AS subject_name,

        COALESCE(
            m.plan_id,
            t.plan_id,
            ss.plan_id
        ) AS plan_id,

        t.module_id,
        ss.task_id,

        NULL::uuid AS class_id,
        NULL::date AS event_date,

        ss.start_at,
        ss.end_at,

        jsonb_build_object(
            'task_title', t.title,
            'module_title', m.title
        ) AS details

    FROM study_plan.study_sessions AS ss

    LEFT JOIN study_plan.study_tasks AS t
        ON t.id = ss.task_id
        AND t.user_id = ss.user_id

    LEFT JOIN study_plan.study_modules AS m
        ON m.id = t.module_id

    LEFT JOIN study_plan.subjects AS s
        ON s.id = COALESCE(
            m.subject_id,
            t.subject_id,
            ss.subject_id
        )
        AND s.user_id = ss.user_id

    WHERE ss.user_id = %s
      AND ss.end_at > %s
      AND ss.start_at < %s
"""


EVENT_QUERY = """
    SELECT
        e.id,
        'event' AS item_type,
        e.event_type AS type_code,
        e.title,
        e.description,

        COALESCE(
            m.subject_id,
            t.subject_id,
            c.subject_id,
            e.subject_id
        ) AS subject_id,

        s.name AS subject_name,

        COALESCE(
            m.plan_id,
            t.plan_id,
            e.plan_id
        ) AS plan_id,

        t.module_id,
        e.task_id,
        e.class_id,
        e.event_date,

        COALESCE(
            c.start_at,
            e.start_at
        ) AS start_at,

        COALESCE(
            c.end_at,
            e.end_at
        ) AS end_at,

        jsonb_build_object(
            'event_url', e.event_url,
            'task_title', t.title,
            'module_title', m.title,
            'class_type', c.class_type,
            'education_format', c.education_format
        ) AS details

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
            FROM study_plan.subjects AS cs
            WHERE cs.id = c.subject_id
              AND cs.user_id = e.user_id
        )

    LEFT JOIN study_plan.subjects AS s
        ON s.id = COALESCE(
            m.subject_id,
            t.subject_id,
            c.subject_id,
            e.subject_id
        )
        AND s.user_id = e.user_id

    WHERE e.user_id = %s

      AND (
          (
              e.event_date IS NOT NULL

              AND (
                  (e.event_date + 1)::timestamp
                  AT TIME ZONE %s
              ) > %s

              AND (
                  e.event_date::timestamp
                  AT TIME ZONE %s
              ) < %s
          )

          OR (
              e.event_date IS NULL

              AND COALESCE(
                  c.end_at,
                  e.end_at
              ) IS NOT NULL

              AND COALESCE(
                  c.end_at,
                  e.end_at
              ) > %s

              AND COALESCE(
                  c.start_at,
                  e.start_at
              ) < %s
          )

          OR (
              e.event_date IS NULL

              AND COALESCE(
                  c.end_at,
                  e.end_at
              ) IS NULL

              AND COALESCE(
                  c.start_at,
                  e.start_at
              ) >= %s

              AND COALESCE(
                  c.start_at,
                  e.start_at
              ) < %s
          )
      )
"""


# ==========================================================
# 2. ВИКОНАННЯ SQL-ЗАПИТУ
# ==========================================================

def fetch_items(
    connection: Connection,
    query: str,
    parameters: list,
    conditions: list[str],
    limit: int
) -> list[dict[str, Any]]:

    if conditions:
        query += " AND " + " AND ".join(conditions)

    query += " LIMIT %s"

    with connection.cursor(row_factory=dict_row) as cursor:

        cursor.execute(
            query,
            tuple(parameters) + (limit,)
        )

        return cursor.fetchall()


# ==========================================================
# 3. ОТРИМАННЯ НАВЧАЛЬНИХ ЗАНЯТЬ
# ==========================================================

def get_calendar_classes(
    connection: Connection,
    user_id: UUID,
    date_from: datetime,
    date_to: datetime,
    filters: dict[str, Any],
    limit: int
) -> list[dict[str, Any]]:

    conditions = []
    parameters = [user_id, date_from, date_to]

    # Заняття не має прямого зв'язку
    # з модулем або завданням
    if (
        filters.get("module_id") is not None
        or filters.get("task_id") is not None
    ):
        return []

    field_map = {
        "subject_id": "c.subject_id",
        "class_id": "c.id",
        "class_type": "c.class_type",
        "education_format": "c.education_format"
    }

    for field, column in field_map.items():

        if filters.get(field) is not None:
            conditions.append(f"{column} = %s")
            parameters.append(filters[field])

    # Заняття належить вибірці плану,
    # якщо його дисципліна додана до цього плану
    if filters.get("plan_id") is not None:

        conditions.append("""
            EXISTS (
                SELECT 1
                FROM study_plan.study_plan_subjects AS ps

                JOIN study_plan.study_plans AS p
                    ON p.id = ps.plan_id

                WHERE ps.subject_id = c.subject_id
                  AND ps.plan_id = %s
                  AND p.user_id = s.user_id
            )
        """)

        parameters.append(filters["plan_id"])

    if filters.get("search") is not None:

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

        parameters.extend([filters["search"]] * 5)

    return fetch_items(
        connection,
        CLASS_QUERY,
        parameters,
        conditions,
        limit
    )


# ==========================================================
# 4. ОТРИМАННЯ НАВЧАЛЬНИХ СЕСІЙ
# ==========================================================

def get_calendar_sessions(
    connection: Connection,
    user_id: UUID,
    date_from: datetime,
    date_to: datetime,
    filters: dict[str, Any],
    limit: int
) -> list[dict[str, Any]]:

    conditions = []
    parameters = [user_id, date_from, date_to]

    # Сесія не має зв'язку з навчальним заняттям
    if filters.get("class_id") is not None:
        return []

    field_map = {
        "plan_id": "COALESCE(m.plan_id, t.plan_id, ss.plan_id)",
        "subject_id": "COALESCE(m.subject_id, t.subject_id, ss.subject_id)",
        "module_id": "t.module_id",
        "task_id": "ss.task_id",
        "session_type": "ss.session_type"
    }

    for field, column in field_map.items():

        if filters.get(field) is not None:
            conditions.append(f"{column} = %s")
            parameters.append(filters[field])

    if filters.get("search") is not None:

        conditions.append("""
            (
                STRPOS(LOWER(ss.title), LOWER(%s)) > 0

                OR STRPOS(
                    LOWER(COALESCE(ss.description, '')),
                    LOWER(%s)
                ) > 0

                OR STRPOS(
                    LOWER(COALESCE(s.name, '')),
                    LOWER(%s)
                ) > 0
            )
        """)

        parameters.extend([filters["search"]] * 3)

    return fetch_items(
        connection,
        SESSION_QUERY,
        parameters,
        conditions,
        limit
    )


# ==========================================================
# 5. ОТРИМАННЯ ВАЖЛИВИХ ПОДІЙ
# ==========================================================

def get_calendar_events(
    connection: Connection,
    user_id: UUID,
    date_from: datetime,
    date_to: datetime,
    timezone_name: str,
    filters: dict[str, Any],
    limit: int
) -> list[dict[str, Any]]:

    conditions = []

    parameters = [
        user_id,

        timezone_name,
        date_from,

        timezone_name,
        date_to,

        date_from,
        date_to,

        date_from,
        date_to
    ]

    field_map = {
        "plan_id": "COALESCE(m.plan_id, t.plan_id, e.plan_id)",
        "subject_id": "COALESCE(m.subject_id, t.subject_id, c.subject_id, e.subject_id)",
        "module_id": "t.module_id",
        "task_id": "e.task_id",
        "class_id": "e.class_id",
        "event_type": "e.event_type"
    }

    for field, column in field_map.items():

        if filters.get(field) is not None:
            conditions.append(f"{column} = %s")
            parameters.append(filters[field])

    if filters.get("search") is not None:

        conditions.append("""
            (
                STRPOS(LOWER(e.title), LOWER(%s)) > 0

                OR STRPOS(
                    LOWER(COALESCE(e.description, '')),
                    LOWER(%s)
                ) > 0

                OR STRPOS(
                    LOWER(COALESCE(s.name, '')),
                    LOWER(%s)
                ) > 0
            )
        """)

        parameters.extend([filters["search"]] * 3)

    return fetch_items(
        connection,
        EVENT_QUERY,
        parameters,
        conditions,
        limit
    )
