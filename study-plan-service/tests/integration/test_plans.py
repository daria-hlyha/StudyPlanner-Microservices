
"""
Інтеграційні тести навчальних планів Study Plan Service.

Перевірка реальних CRUD-операцій, структури плану,
ізоляції користувачів та безпечного видалення.
"""

from uuid import UUID

import pytest

from psycopg.errors import ForeignKeyViolation
from psycopg.rows import dict_row

from database import get_connection

from services import plans as service


# ==========================================================
# 1. ДОПОМІЖНІ ФУНКЦІЇ
# ==========================================================

def create_plan(client, title="Навчальний план", **fields):

    response = client.post(
        "/plans",
        json={
            "plan_type": "academic",
            "title": title,
            **fields
        }
    )

    assert response.status_code == 201, response.text

    return response.json()


def insert_record(cursor, query, parameters):
    """Створення тестового запису та отримання UUID."""

    cursor.execute(
        query,
        parameters
    )

    return cursor.fetchone()[0]


def fetch_one(query, parameters=()):
    """Отримання одного фактичного запису PostgreSQL."""

    with get_connection() as connection:

        with connection.cursor(
            row_factory=dict_row
        ) as cursor:

            cursor.execute(
                query,
                parameters
            )

            return cursor.fetchone()


# ==========================================================
# 2. ПІДГОТОВКА ПОВ'ЯЗАНОЇ СТРУКТУРИ
# ==========================================================

@pytest.fixture
def populated_plan(
    authenticated_client,
    test_user_id
):
    """Створення плану з прямими та успадкованими ресурсами."""

    plan = create_plan(
        authenticated_client,
        "Підготовка до сесії"
    )

    plan_id = UUID(plan["id"])

    with get_connection() as connection:

        with connection.cursor() as cursor:

            # 1. Створення навчальної дисципліни
            subject_id = insert_record(
                cursor,
                """
                INSERT INTO study_plan.subjects (
                    user_id,
                    name
                )
                VALUES (%s, %s)
                RETURNING id
                """,
                (
                    test_user_id,
                    "Програмування"
                )
            )

            # 2. Додавання дисципліни до плану
            cursor.execute("""
                INSERT INTO study_plan.study_plan_subjects (
                    plan_id,
                    subject_id
                )
                VALUES (%s, %s)
            """, (
                plan_id,
                subject_id
            ))

            # 3. Предметний навчальний модуль
            module_id = insert_record(
                cursor,
                """
                INSERT INTO study_plan.study_modules (
                    plan_id,
                    subject_id,
                    title,
                    position
                )
                VALUES (%s, %s, %s, %s)
                RETURNING id
                """,
                (
                    plan_id,
                    subject_id,
                    "Предметний модуль",
                    1
                )
            )

            # 4. Загальний модуль без власної дисципліни
            general_module_id = insert_record(
                cursor,
                """
                INSERT INTO study_plan.study_modules (
                    plan_id,
                    title,
                    position
                )
                VALUES (%s, %s, %s)
                RETURNING id
                """,
                (
                    plan_id,
                    "Загальний модуль",
                    1
                )
            )

            # 5. Завдання з успадкованою дисципліною
            module_task_id = insert_record(
                cursor,
                """
                INSERT INTO study_plan.study_tasks (
                    user_id,
                    module_id,
                    task_type,
                    title
                )
                VALUES (%s, %s, %s, %s)
                RETURNING id
                """,
                (
                    test_user_id,
                    module_id,
                    "practical_work",
                    "Завдання предметного модуля"
                )
            )

            # 6. Завдання загального модуля
            # з власною дисципліною
            general_task_id = insert_record(
                cursor,
                """
                INSERT INTO study_plan.study_tasks (
                    user_id,
                    module_id,
                    subject_id,
                    task_type,
                    title
                )
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    test_user_id,
                    general_module_id,
                    subject_id,
                    "homework",
                    "Завдання загального модуля"
                )
            )

            # 7. Завдання з прямим зв'язком із планом
            direct_task_id = insert_record(
                cursor,
                """
                INSERT INTO study_plan.study_tasks (
                    user_id,
                    plan_id,
                    subject_id,
                    task_type,
                    title
                )
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    test_user_id,
                    plan_id,
                    subject_id,
                    "laboratory_work",
                    "Пряме завдання"
                )
            )

            # 8. Сесія, пов'язана із завданням
            inherited_session_id = insert_record(
                cursor,
                """
                INSERT INTO study_plan.study_sessions (
                    user_id,
                    task_id,
                    session_type,
                    title,
                    start_at,
                    end_at
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    test_user_id,
                    module_task_id,
                    "assignment_work",
                    "Підготовка завдання",
                    "2026-12-01T10:00:00Z",
                    "2026-12-01T11:00:00Z"
                )
            )

            # 9. Сесія з прямим зв'язком із планом
            direct_session_id = insert_record(
                cursor,
                """
                INSERT INTO study_plan.study_sessions (
                    user_id,
                    plan_id,
                    subject_id,
                    session_type,
                    title,
                    start_at,
                    end_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    test_user_id,
                    plan_id,
                    subject_id,
                    "self_study",
                    "Самостійна підготовка",
                    "2026-12-02T10:00:00Z",
                    "2026-12-02T11:00:00Z"
                )
            )

            # 10. Подія, пов'язана із завданням
            inherited_event_id = insert_record(
                cursor,
                """
                INSERT INTO study_plan.important_events (
                    user_id,
                    task_id,
                    event_type,
                    title,
                    event_date
                )
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    test_user_id,
                    module_task_id,
                    "deadline",
                    "Термін здачі завдання",
                    "2026-12-15"
                )
            )

            # 11. Подія з прямим зв'язком із планом
            direct_event_id = insert_record(
                cursor,
                """
                INSERT INTO study_plan.important_events (
                    user_id,
                    plan_id,
                    subject_id,
                    event_type,
                    title,
                    event_date
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    test_user_id,
                    plan_id,
                    subject_id,
                    "exam",
                    "Іспит",
                    "2026-12-23"
                )
            )

            # 12. Тип навчального заняття
            cursor.execute("""
                INSERT INTO study_plan.subject_class_types (
                    subject_id,
                    class_type
                )
                VALUES (%s, %s)
            """, (
                subject_id,
                "practical"
            ))

            # 13. Заплановане навчальне заняття
            class_id = insert_record(
                cursor,
                """
                INSERT INTO study_plan.scheduled_classes (
                    subject_id,
                    class_type,
                    start_at,
                    end_at
                )
                VALUES (%s, %s, %s, %s)
                RETURNING id
                """,
                (
                    subject_id,
                    "practical",
                    "2026-12-16T10:00:00Z",
                    "2026-12-16T11:30:00Z"
                )
            )

            # 14. Подія, час якої успадковується
            # від навчального заняття
            class_event_id = insert_record(
                cursor,
                """
                INSERT INTO study_plan.important_events (
                    user_id,
                    plan_id,
                    class_id,
                    event_type,
                    title
                )
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    test_user_id,
                    plan_id,
                    class_id,
                    "defense",
                    "Захист практичної роботи"
                )
            )

    return {
        "plan_id": plan_id,
        "subject_id": subject_id,
        "module_id": module_id,
        "general_module_id": general_module_id,
        "module_task_id": module_task_id,
        "general_task_id": general_task_id,
        "direct_task_id": direct_task_id,
        "inherited_session_id": inherited_session_id,
        "direct_session_id": direct_session_id,
        "inherited_event_id": inherited_event_id,
        "direct_event_id": direct_event_id,
        "class_id": class_id,
        "class_event_id": class_event_id
    }


# ==========================================================
# 3. ПОВНИЙ ЦИКЛ CRUD
# ==========================================================

def test_plan_crud(
    authenticated_client,
    test_user_id
):

    plan = create_plan(
        authenticated_client,
        "Зимова сесія",
        plan_type="exam_preparation",
        description="Початковий опис",
        start_date="2026-12-01",
        end_date="2026-12-23"
    )

    plan_id = UUID(plan["id"])

    path = f"/plans/{plan_id}"

    assert plan["user_id"] == str(test_user_id)

    record = fetch_one("""
        SELECT *
        FROM study_plan.study_plans
        WHERE id = %s
    """, (plan_id,))

    assert record["title"] == "Зимова сесія"

    assert record["user_id"] == test_user_id

    # READ
    response = authenticated_client.get(path)

    assert response.status_code == 200
    assert response.json() == plan

    # UPDATE
    response = authenticated_client.patch(
        path,
        json={
            "title": "Оновлений план",
            "description": None,
            "end_date": "2026-12-25"
        }
    )

    assert response.status_code == 200

    updated = response.json()

    assert updated["title"] == "Оновлений план"
    assert updated["description"] is None
    assert updated["start_date"] == "2026-12-01"
    assert updated["end_date"] == "2026-12-25"
    assert updated["plan_type"] == "exam_preparation"

    assert updated["created_at"] == plan["created_at"]

    record = fetch_one("""
        SELECT title, description, end_date
        FROM study_plan.study_plans
        WHERE id = %s
    """, (plan_id,))

    assert record["title"] == "Оновлений план"
    assert record["description"] is None

    assert record["end_date"].isoformat() == (
        "2026-12-25"
    )

    # DELETE
    response = authenticated_client.delete(path)

    assert response.status_code == 204
    assert response.content == b""

    assert fetch_one("""
        SELECT id
        FROM study_plan.study_plans
        WHERE id = %s
    """, (plan_id,)) is None

    assert authenticated_client.get(path).status_code == 404

    assert authenticated_client.delete(path).status_code == 404


# ==========================================================
# 4. ДАТИ НАВЧАЛЬНОГО ПЛАНУ
# ==========================================================

def test_plan_date_validation(authenticated_client):

    # Некоректний діапазон при створенні
    response = authenticated_client.post(
        "/plans",
        json={
            "plan_type": "academic",
            "title": "Invalid plan",
            "start_date": "2026-12-25",
            "end_date": "2026-12-23"
        }
    )

    assert response.status_code == 400

    assert authenticated_client.get(
        "/plans"
    ).json()["total"] == 0

    plan = create_plan(
        authenticated_client,
        start_date="2026-12-01",
        end_date="2026-12-23"
    )

    path = f"/plans/{plan['id']}"

    # Некоректне часткове оновлення
    for data in [
        {"start_date": "2026-12-25"},
        {"end_date": "2026-11-30"}
    ]:

        response = authenticated_client.patch(
            path,
            json=data
        )

        assert response.status_code == 400

        # Початковий стан не повинен змінитися
        assert authenticated_client.get(
            path
        ).json() == plan

    # Очищення кінцевої дати
    response = authenticated_client.patch(
        path,
        json={
            "end_date": None
        }
    )

    assert response.status_code == 200

    assert response.json()["end_date"] is None

    # Зміна початкової дати без кінцевої
    response = authenticated_client.patch(
        path,
        json={
            "start_date": "2026-12-25"
        }
    )

    assert response.status_code == 200

    assert response.json()["start_date"] == (
        "2026-12-25"
    )


# ==========================================================
# 5. ПОШУК, ФІЛЬТРАЦІЯ ТА ПАГІНАЦІЯ
# ==========================================================

def test_plan_list_filters(authenticated_client):

    first = create_plan(
        authenticated_client,
        "Python A"
    )

    second = create_plan(
        authenticated_client,
        "Python B"
    )

    create_plan(
        authenticated_client,
        "Python C",
        plan_type="personal"
    )

    create_plan(
        authenticated_client,
        "Databases"
    )

    response = authenticated_client.get("/plans")

    assert response.status_code == 200
    assert response.json()["total"] == 4

    params = {
        "search": "pYtHoN",
        "plan_type": "academic",
        "limit": 1,
        "offset": 0
    }

    response = authenticated_client.get(
        "/plans",
        params=params
    )

    result = response.json()

    assert response.status_code == 200
    assert result["total"] == 2
    assert result["limit"] == 1
    assert result["offset"] == 0
    assert result["items"][0]["id"] == first["id"]

    params["offset"] = 1

    response = authenticated_client.get(
        "/plans",
        params=params
    )

    assert response.status_code == 200
    assert response.json()["total"] == 2

    assert response.json()["items"][0]["id"] == (
        second["id"]
    )

    params["offset"] = 2

    response = authenticated_client.get(
        "/plans",
        params=params
    )

    assert response.status_code == 200
    assert response.json()["total"] == 2
    assert response.json()["items"] == []


# ==========================================================
# 6. ІЗОЛЯЦІЯ КОРИСТУВАЧІВ
# ==========================================================

def test_plan_owner_isolation(
    client_factory,
    test_user_id,
    other_user_id
):

    first_client = client_factory(test_user_id)

    second_client = client_factory(other_user_id)

    first = create_plan(
        first_client,
        "План користувача A"
    )

    second = create_plan(
        second_client,
        "План користувача B"
    )

    for client, plan in [
        (first_client, first),
        (second_client, second)
    ]:

        response = client.get("/plans")

        assert response.status_code == 200

        assert response.json()["total"] == 1

        assert response.json()["items"][0]["id"] == (
            plan["id"]
        )

    path = f"/plans/{first['id']}"

    assert second_client.get(path).status_code == 404

    assert second_client.patch(
        path,
        json={"title": "Стороння зміна"}
    ).status_code == 404

    assert second_client.delete(
        path
    ).status_code == 404

    assert second_client.get(
        f"{path}/structure"
    ).status_code == 404

    assert first_client.get(path).json() == first


# ==========================================================
# 7. СТРУКТУРА НАВЧАЛЬНОГО ПЛАНУ
# ==========================================================

def test_empty_plan_structure(authenticated_client):

    plan = create_plan(authenticated_client)

    response = authenticated_client.get(
        f"/plans/{plan['id']}/structure"
    )

    assert response.status_code == 200

    assert response.json() == {
        "plan": plan,
        "subjects": [],
        "modules": [],
        "tasks": [],
        "sessions": [],
        "events": []
    }


def test_populated_plan_structure(
    authenticated_client,
    populated_plan
):

    ids = populated_plan

    response = authenticated_client.get(
        f"/plans/{ids['plan_id']}/structure"
    )

    assert response.status_code == 200

    result = response.json()

    assert result["plan"]["id"] == str(ids["plan_id"])

    assert len(result["subjects"]) == 1
    assert len(result["modules"]) == 2
    assert len(result["tasks"]) == 3
    assert len(result["sessions"]) == 2
    assert len(result["events"]) == 3

    assert result["subjects"][0]["id"] == (
        str(ids["subject_id"])
    )

    # Перевірка фактичного контексту завдань
    tasks = {
        item["id"]: item
        for item in result["tasks"]
    }

    for key in [
        "module_task_id",
        "general_task_id",
        "direct_task_id"
    ]:

        item = tasks[str(ids[key])]

        assert item["plan_id"] == str(ids["plan_id"])

        assert item["subject_id"] == str(ids["subject_id"])

    # Перевірка успадкованого контексту сесії
    sessions = {
        item["id"]: item
        for item in result["sessions"]
    }

    session = sessions[
        str(ids["inherited_session_id"])
    ]

    assert session["plan_id"] == str(ids["plan_id"])

    assert session["subject_id"] == str(ids["subject_id"])

    assert session["task_id"] == str(ids["module_task_id"])

    # Перевірка успадкованого контексту подій
    events = {
        item["id"]: item
        for item in result["events"]
    }

    inherited_event = events[
        str(ids["inherited_event_id"])
    ]

    assert inherited_event["plan_id"] == str(ids["plan_id"])

    assert inherited_event["subject_id"] == (
        str(ids["subject_id"])
    )

    class_event = events[
        str(ids["class_event_id"])
    ]

    assert class_event["class_id"] == str(ids["class_id"])

    assert class_event["subject_id"] == (
        str(ids["subject_id"])
    )

    assert class_event["start_at"] is not None
    assert class_event["end_at"] is not None

    # Порівняння успадкованого часу з часом заняття
    from datetime import datetime

    scheduled_class = fetch_one("""
        SELECT start_at, end_at
        FROM study_plan.scheduled_classes
        WHERE id = %s
    """, (ids["class_id"],))

    assert datetime.fromisoformat(
        class_event["start_at"]
    ) == scheduled_class["start_at"]

    assert datetime.fromisoformat(
        class_event["end_at"]
    ) == scheduled_class["end_at"]


# ==========================================================
# 8. БЕЗПЕЧНЕ ВИДАЛЕННЯ
# ==========================================================

def test_safe_plan_delete(
    authenticated_client,
    populated_plan
):

    ids = populated_plan

    # Інший план користувача не повинен постраждати
    unrelated = create_plan(
        authenticated_client,
        "Незалежний план"
    )

    response = authenticated_client.delete(
        f"/plans/{ids['plan_id']}"
    )

    assert response.status_code == 204

    # Видалення плану
    assert fetch_one("""
        SELECT id
        FROM study_plan.study_plans
        WHERE id = %s
    """, (ids["plan_id"],)) is None

    # Видалення модулів
    assert fetch_one("""
        SELECT COUNT(*) AS total
        FROM study_plan.study_modules
        WHERE plan_id = %s
    """, (ids["plan_id"],))["total"] == 0

    # Видалення зв'язків із дисциплінами
    assert fetch_one("""
        SELECT COUNT(*) AS total
        FROM study_plan.study_plan_subjects
        WHERE plan_id = %s
    """, (ids["plan_id"],))["total"] == 0

    # Збереження навчальної дисципліни
    assert fetch_one("""
        SELECT id
        FROM study_plan.subjects
        WHERE id = %s
    """, (ids["subject_id"],)) is not None

    # Збереження всіх завдань та їхньої дисципліни
    for key in [
        "module_task_id",
        "general_task_id",
        "direct_task_id"
    ]:

        record = fetch_one("""
            SELECT
                id,
                plan_id,
                module_id,
                subject_id
            FROM study_plan.study_tasks
            WHERE id = %s
        """, (ids[key],))

        assert record is not None
        assert record["plan_id"] is None
        assert record["module_id"] is None
        assert record["subject_id"] == ids["subject_id"]

    # Збереження сесії, пов'язаної із завданням
    record = fetch_one("""
        SELECT task_id, plan_id
        FROM study_plan.study_sessions
        WHERE id = %s
    """, (ids["inherited_session_id"],))

    assert record["task_id"] == ids["module_task_id"]
    assert record["plan_id"] is None

    # Збереження сесії з прямим зв'язком
    record = fetch_one("""
        SELECT plan_id, subject_id
        FROM study_plan.study_sessions
        WHERE id = %s
    """, (ids["direct_session_id"],))

    assert record["plan_id"] is None
    assert record["subject_id"] == ids["subject_id"]

    # Збереження події, пов'язаної із завданням
    record = fetch_one("""
        SELECT task_id, plan_id
        FROM study_plan.important_events
        WHERE id = %s
    """, (ids["inherited_event_id"],))

    assert record["task_id"] == ids["module_task_id"]
    assert record["plan_id"] is None

    # Збереження прямої події
    record = fetch_one("""
        SELECT plan_id, subject_id
        FROM study_plan.important_events
        WHERE id = %s
    """, (ids["direct_event_id"],))

    assert record["plan_id"] is None
    assert record["subject_id"] == ids["subject_id"]

    # Збереження події, пов'язаної із заняттям
    record = fetch_one("""
        SELECT plan_id, class_id
        FROM study_plan.important_events
        WHERE id = %s
    """, (ids["class_event_id"],))

    assert record["plan_id"] is None
    assert record["class_id"] == ids["class_id"]

    # Збереження навчального заняття
    assert fetch_one("""
        SELECT id
        FROM study_plan.scheduled_classes
        WHERE id = %s
    """, (ids["class_id"],)) is not None

    # Збереження незалежного навчального плану
    assert authenticated_client.get(
        f"/plans/{unrelated['id']}"
    ).json() == unrelated


# ==========================================================
# 9. АТОМАРНІСТЬ ВИДАЛЕННЯ
# ==========================================================

def test_plan_delete_rollback(
    authenticated_client,
    populated_plan,
    monkeypatch
):

    ids = populated_plan

    path = f"/plans/{ids['plan_id']}"

    response = authenticated_client.get(
        f"{path}/structure"
    )

    assert response.status_code == 200

    before = response.json()

    def fail_delete(*args, **kwargs):

        # Імітація конфлікту після виконання
        # попередніх реальних SQL-операцій
        raise ForeignKeyViolation(
            "Test deletion conflict"
        )

    monkeypatch.setattr(
        service.repository,
        "delete_plan",
        fail_delete
    )

    response = authenticated_client.delete(path)

    assert response.status_code == 409

    # Перевірка повного відкату попередніх змін
    response = authenticated_client.get(
        f"{path}/structure"
    )

    assert response.status_code == 200

    assert response.json() == before

    # Перевірка фактичного зв'язку завдання з модулем
    record = fetch_one("""
        SELECT module_id, subject_id, plan_id
        FROM study_plan.study_tasks
        WHERE id = %s
    """, (ids["module_task_id"],))

    assert record["module_id"] == ids["module_id"]
    assert record["subject_id"] is None
    assert record["plan_id"] is None

    # Перевірка відновлення прямого зв'язку з планом
    record = fetch_one("""
        SELECT plan_id
        FROM study_plan.study_sessions
        WHERE id = %s
    """, (ids["direct_session_id"],))

    assert record["plan_id"] == ids["plan_id"]
