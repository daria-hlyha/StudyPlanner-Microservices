
"""
Інтеграційні тести навчальних дисциплін.

Перевірка REST API, реальних SQL-операцій,
транзакцій, ізоляції користувачів та обмежень PostgreSQL.
"""

import re
from datetime import datetime
from uuid import UUID

import pytest

from database import get_connection
from dictionaries import DICTIONARIES

from services.common import (
    write_transaction,
    get_user_lock_key
)


# ==========================================================
# 1. ДОПОМІЖНІ ФУНКЦІЇ
# ==========================================================

def create_subject(client, name, **fields):
    """Створення дисципліни через REST API."""

    response = client.post(
        "/subjects",
        json={
            "name": name,
            **fields
        }
    )

    assert response.status_code == 201, response.text

    return response.json()


def get_database_subject(subject_id):
    """Отримання фактичного запису безпосередньо з БД."""

    with get_connection() as connection:

        with connection.cursor() as cursor:

            cursor.execute("""
                SELECT
                    user_id,
                    name,
                    short_name,
                    description,
                    academic_year,
                    semester,
                    assessment_type,
                    created_at,
                    updated_at
                FROM study_plan.subjects
                WHERE id = %s
            """, (UUID(subject_id),))

            return cursor.fetchone()


# ==========================================================
# 2. СТВОРЕННЯ ДИСЦИПЛІНИ
# ==========================================================

def test_create_minimal_subject(
    authenticated_client,
    test_user_id
):
    """Створення дисципліни з мінімальними даними."""

    subject = create_subject(
        authenticated_client,
        "Математика"
    )

    assert subject["user_id"] == str(test_user_id)

    assert subject["name"] == "Математика"

    assert subject["short_name"] is None
    assert subject["description"] is None
    assert subject["academic_year"] is None
    assert subject["semester"] is None
    assert subject["assessment_type"] is None

    # Перевірка збереження запису в реальній БД
    record = get_database_subject(subject["id"])

    assert record is not None
    assert record[0] == test_user_id
    assert record[1] == "Математика"

    assert record[2:7] == (
        None, None, None, None, None
    )

    assert record[7] is not None
    assert record[8] is not None


# ==========================================================
# 3. ПОВНИЙ ЖИТТЄВИЙ ЦИКЛ CRUD
# ==========================================================

def test_subject_crud(
    authenticated_client,
    test_user_id
):
    """Створення, читання, оновлення та видалення."""

    # CREATE
    subject = create_subject(
        authenticated_client,
        "Мікросервісна архітектура",
        short_name="МАтР",
        description="Початковий опис",
        academic_year="2026/2027",
        semester=7,
        assessment_type="exam"
    )

    subject_id = subject["id"]

    path = f"/subjects/{subject_id}"

    # Перевірка фактичного запису
    record = get_database_subject(subject_id)

    assert record[:7] == (
        test_user_id,
        "Мікросервісна архітектура",
        "МАтР",
        "Початковий опис",
        "2026/2027",
        7,
        "exam"
    )

    # READ
    response = authenticated_client.get(path)

    assert response.status_code == 200
    assert response.json() == subject

    # UPDATE
    response = authenticated_client.patch(
        path,
        json={
            "name": "Оновлена дисципліна",
            "description": None,
            "semester": 8
        }
    )

    assert response.status_code == 200

    updated = response.json()

    assert updated["id"] == subject_id

    assert updated["name"] == "Оновлена дисципліна"

    assert updated["description"] is None
    assert updated["semester"] == 8

    # Непередані поля залишаються незмінними
    assert updated["short_name"] == "МАтР"
    assert updated["academic_year"] == "2026/2027"
    assert updated["assessment_type"] == "exam"

    # Перевірка часових позначок
    assert updated["created_at"] == subject["created_at"]

    old_time = datetime.fromisoformat(
        subject["updated_at"]
    )

    new_time = datetime.fromisoformat(
        updated["updated_at"]
    )

    assert new_time >= old_time

    # Перевірка фактичного оновлення в БД
    record = get_database_subject(subject_id)

    assert record[1] == "Оновлена дисципліна"
    assert record[3] is None
    assert record[5] == 8

    # DELETE
    response = authenticated_client.delete(path)

    assert response.status_code == 204
    assert response.content == b""

    # Перевірка фактичного видалення
    assert get_database_subject(subject_id) is None

    # Повторне отримання видаленого ресурсу
    response = authenticated_client.get(path)

    assert response.status_code == 404

    # Повторне видалення
    response = authenticated_client.delete(path)

    assert response.status_code == 404


# ==========================================================
# 4. ПОШУК, ФІЛЬТРАЦІЯ ТА ПАГІНАЦІЯ
# ==========================================================

def test_subject_list_filters(authenticated_client):
    """Перевірка списку дисциплін із реальними SQL-фільтрами."""

    first = create_subject(
        authenticated_client,
        "Python A",
        short_name="PY",
        academic_year="2026/2027",
        semester=7,
        assessment_type="exam"
    )

    second = create_subject(
        authenticated_client,
        "Python B",
        academic_year="2026/2027",
        semester=7,
        assessment_type="exam"
    )

    third = create_subject(
        authenticated_client,
        "Python C",
        academic_year="2025/2026",
        semester=5,
        assessment_type="credit"
    )

    fourth = create_subject(
        authenticated_client,
        "Databases",
        short_name="DB",
        academic_year="2026/2027",
        semester=7,
        assessment_type="credit"
    )

    # Отримання повного списку
    response = authenticated_client.get("/subjects")

    assert response.status_code == 200

    result = response.json()

    assert result["total"] == 4

    assert [
        item["id"] for item in result["items"]
    ] == [
        fourth["id"],
        first["id"],
        second["id"],
        third["id"]
    ]

    # Окремі фільтри
    filter_cases = [
        (
            {"search": "pYtHoN"},
            {first["id"], second["id"], third["id"]}
        ),
        (
            {"search": "py"},
            {first["id"], second["id"], third["id"]}
        ),
        (
            {"search": "db"},
            {fourth["id"]}
        ),
        (
            {"academic_year": "2025/2026"},
            {third["id"]}
        ),
        (
            {"semester": 7},
            {first["id"], second["id"], fourth["id"]}
        ),
        (
            {"assessment_type": "credit"},
            {third["id"], fourth["id"]}
        )
    ]

    for params, expected_ids in filter_cases:

        response = authenticated_client.get(
            "/subjects",
            params=params
        )

        assert response.status_code == 200

        result = response.json()

        assert result["total"] == len(expected_ids)

        assert {
            item["id"]
            for item in result["items"]
        } == expected_ids

    # Комбіновані фільтри та пагінація
    params = {
        "search": "python",
        "academic_year": "2026/2027",
        "semester": 7,
        "assessment_type": "exam",
        "limit": 1,
        "offset": 0
    }

    response = authenticated_client.get(
        "/subjects",
        params=params
    )

    assert response.status_code == 200

    result = response.json()

    assert result["total"] == 2
    assert result["limit"] == 1
    assert result["offset"] == 0

    assert len(result["items"]) == 1

    assert result["items"][0]["id"] == first["id"]

    # Наступна сторінка
    params["offset"] = 1

    response = authenticated_client.get(
        "/subjects",
        params=params
    )

    assert response.status_code == 200

    result = response.json()

    assert result["total"] == 2

    assert result["items"][0]["id"] == second["id"]

    # Сторінка за межами списку
    params["offset"] = 2

    response = authenticated_client.get(
        "/subjects",
        params=params
    )

    assert response.status_code == 200

    result = response.json()

    assert result["total"] == 2

    assert result["items"] == []


def test_literal_search(authenticated_client):
    """Спеціальні символи пошуку обробляються як текст."""

    first = create_subject(
        authenticated_client,
        "Практика 100%"
    )

    second = create_subject(
        authenticated_client,
        "Модуль_1"
    )

    create_subject(
        authenticated_client,
        "Інша дисципліна"
    )

    for search, expected_id in [
        ("%", first["id"]),
        ("_", second["id"])
    ]:

        response = authenticated_client.get(
            "/subjects",
            params={"search": search}
        )

        assert response.status_code == 200

        result = response.json()

        assert result["total"] == 1

        assert result["items"][0]["id"] == expected_id


def test_empty_subject_list(authenticated_client):
    """Отримання списку за відсутності дисциплін."""

    response = authenticated_client.get(
        "/subjects"
    )

    assert response.status_code == 200

    assert response.json() == {
        "items": [],
        "total": 0,
        "limit": 50,
        "offset": 0
    }


# ==========================================================
# 5. ІЗОЛЯЦІЯ ДАНИХ КОРИСТУВАЧІВ
# ==========================================================

def test_subject_owner_isolation(
    client_factory,
    test_user_id,
    other_user_id
):
    """Перевірка реальної ізоляції ресурсів двох користувачів."""

    first_client = client_factory(test_user_id)

    second_client = client_factory(other_user_id)

    first = create_subject(
        first_client,
        "Дисципліна користувача A"
    )

    second = create_subject(
        second_client,
        "Дисципліна користувача B"
    )

    # Кожен користувач отримує лише власні записи
    for client, subject in [
        (first_client, first),
        (second_client, second)
    ]:

        response = client.get("/subjects")

        assert response.status_code == 200

        result = response.json()

        assert result["total"] == 1

        assert result["items"][0]["id"] == subject["id"]

    first_path = f"/subjects/{first['id']}"

    # Користувач B не може читати дисципліну A
    response = second_client.get(first_path)

    assert response.status_code == 404

    # Користувач B не може змінювати дисципліну A
    response = second_client.patch(
        first_path,
        json={
            "name": "Стороння зміна"
        }
    )

    assert response.status_code == 404

    # Користувач B не може видаляти дисципліну A
    response = second_client.delete(first_path)

    assert response.status_code == 404

    # Власник продовжує мати доступ до ресурсу
    response = first_client.get(first_path)

    assert response.status_code == 200
    assert response.json() == first

    # Перевірка фактичного стану запису в БД
    record = get_database_subject(first["id"])

    assert record[0] == test_user_id

    assert record[1] == "Дисципліна користувача A"

    # Перевірка відсутності чужих записів у пошуку
    response = second_client.get(
        "/subjects",
        params={
            "search": "користувача A"
        }
    )

    assert response.status_code == 200

    assert response.json()["total"] == 0

    assert response.json()["items"] == []


# ==========================================================
# 6. ОБМЕЖЕННЯ ЗОВНІШНІХ КЛЮЧІВ
# ==========================================================

def test_delete_subject_with_related_task(
    authenticated_client,
    test_user_id
):
    """Заборона видалення дисципліни з пов'язаним завданням."""

    subject = create_subject(
        authenticated_client,
        "Програмування"
    )

    subject_id = UUID(subject["id"])

    # Створення залежного предметного запису
    with get_connection() as connection:

        with connection.cursor() as cursor:

            cursor.execute("""
                INSERT INTO study_plan.study_tasks (
                    user_id,
                    subject_id,
                    task_type,
                    title
                )
                VALUES (%s, %s, %s, %s)
                RETURNING id
            """, (
                test_user_id,
                subject_id,
                "practical_work",
                "Практична робота №1"
            ))

            task_id = cursor.fetchone()[0]

    path = f"/subjects/{subject_id}"

    # Реальний конфлікт зовнішнього ключа
    response = authenticated_client.delete(path)

    assert response.status_code == 409

    assert response.json() == {
        "detail":
            "Subject cannot be deleted because "
            "it is associated with other resources"
    }

    # Дисципліна не повинна бути видалена
    assert get_database_subject(str(subject_id)) is not None

    # Пов'язане завдання також має залишитися
    with get_connection() as connection:

        with connection.cursor() as cursor:

            cursor.execute("""
                DELETE FROM study_plan.study_tasks
                WHERE id = %s
                RETURNING id
            """, (task_id,))

            assert cursor.fetchone()[0] == task_id

    # Після видалення залежності операція дозволена
    response = authenticated_client.delete(path)

    assert response.status_code == 204

    assert get_database_subject(str(subject_id)) is None


# ==========================================================
# 7. ТРАНЗАКЦІЇ ТА ROLLBACK
# ==========================================================

def test_write_transaction_rollback(test_user_id):
    """Перевірка фактичного відкату транзакції."""

    with pytest.raises(
        RuntimeError,
        match="Test rollback"
    ):

        with write_transaction(test_user_id) as connection:

            with connection.cursor() as cursor:

                cursor.execute("""
                    INSERT INTO study_plan.subjects (
                        user_id,
                        name
                    )
                    VALUES (%s, %s)
                """, (
                    test_user_id,
                    "Rollback subject"
                ))

            # Імітація помилки після запису
            raise RuntimeError(
                "Test rollback"
            )

    # Після помилки запис не повинен існувати
    with get_connection() as connection:

        with connection.cursor() as cursor:

            cursor.execute("""
                SELECT COUNT(*)
                FROM study_plan.subjects
                WHERE user_id = %s
            """, (test_user_id,))

            assert cursor.fetchone()[0] == 0


# ==========================================================
# 8. РЕАЛЬНЕ ТРАНЗАКЦІЙНЕ БЛОКУВАННЯ
# ==========================================================

def test_user_transaction_lock(test_user_id):
    """Перевірка отримання та звільнення Advisory Lock."""

    lock_key = get_user_lock_key(test_user_id)

    # Незалежне друге підключення
    with get_connection() as second_connection:

        # Перша транзакція отримує блокування
        with write_transaction(test_user_id):

            with second_connection.cursor() as cursor:

                cursor.execute("""
                    SELECT pg_try_advisory_xact_lock(%s)
                """, (lock_key,))

                # Друге підключення не може отримати
                # зайняте блокування
                assert cursor.fetchone()[0] is False

        # Перша транзакція завершилася
        with second_connection.cursor() as cursor:

            cursor.execute("""
                SELECT pg_try_advisory_xact_lock(%s)
            """, (lock_key,))

            # Блокування знову доступне
            assert cursor.fetchone()[0] is True


# ==========================================================
# 9. ВІДПОВІДНІСТЬ ДОВІДНИКІВ SQL-ОБМЕЖЕННЯМ
# ==========================================================

@pytest.mark.parametrize(
    "category,table_name,column_name",
    [
        (
            "plan_type",
            "study_plans",
            "plan_type"
        ),
        (
            "assessment_type",
            "subjects",
            "assessment_type"
        ),
        (
            "class_type",
            "subject_class_types",
            "class_type"
        ),
        (
            "class_type",
            "scheduled_classes",
            "class_type"
        ),
        (
            "education_format",
            "scheduled_classes",
            "education_format"
        ),
        (
            "task_type",
            "study_tasks",
            "task_type"
        ),
        (
            "session_type",
            "study_sessions",
            "session_type"
        ),
        (
            "event_type",
            "important_events",
            "event_type"
        )
    ]
)
def test_dictionary_matches_database(
    category,
    table_name,
    column_name
):
    """Порівняння кодів довідника з CHECK-обмеженням БД."""

    expected_codes = set(
        DICTIONARIES[category]
    )

    with get_connection() as connection:

        with connection.cursor() as cursor:

            cursor.execute("""
                SELECT
                    pg_get_constraintdef(c.oid)
                FROM pg_constraint AS c

                JOIN pg_class AS t
                    ON t.oid = c.conrelid

                JOIN pg_namespace AS n
                    ON n.oid = t.relnamespace

                JOIN pg_attribute AS a
                    ON a.attrelid = t.oid
                    AND a.attnum = ANY(c.conkey)

                WHERE n.nspname = %s
                  AND t.relname = %s
                  AND a.attname = %s
                  AND c.contype = 'c'
            """, (
                "study_plan",
                table_name,
                column_name
            ))

            constraints = cursor.fetchall()

    assert constraints, (
        f"No CHECK constraint found: "
        f"{table_name}.{column_name}"
    )

    # Отримання текстових значень із визначень обмежень
    database_codes = set()

    for (definition,) in constraints:

        values = re.findall(
            r"'([a-z][a-z0-9_]*)'",
            definition
        )

        database_codes.update(values)

    assert database_codes == expected_codes, (
        f"Dictionary mismatch: {category}; "
        f"API codes: {expected_codes}; "
        f"database codes: {database_codes}"
    )
