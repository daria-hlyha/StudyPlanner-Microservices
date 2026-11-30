
"""
Інтеграційні тести навчальних модулів.

Перевірка реальних SQL-операцій, порядку модулів,
цілісності зв'язків та атомарності транзакцій.
"""

from uuid import UUID

import pytest

from psycopg.errors import ForeignKeyViolation
from psycopg.rows import dict_row

from database import get_connection

from services import modules as service


# ==========================================================
# 1. ДОПОМІЖНІ ФУНКЦІЇ
# ==========================================================

def create_plan(client, title="Навчальний план"):

    response = client.post(
        "/plans",
        json={
            "plan_type": "academic",
            "title": title
        }
    )

    assert response.status_code == 201, response.text

    return response.json()["id"]


def create_subject(client, name="Програмування"):

    response = client.post(
        "/subjects",
        json={"name": name}
    )

    assert response.status_code == 201, response.text

    return response.json()["id"]


def assign_subject(client, plan_id, subject_id):

    response = client.post(
        f"/plans/{plan_id}/subjects",
        json={"subject_id": subject_id}
    )

    assert response.status_code == 201, response.text


def create_module(
    client,
    plan_id,
    title="Навчальний модуль",
    subject_id=None,
    **fields
):

    response = client.post(
        "/modules",
        json={
            "plan_id": plan_id,
            "subject_id": subject_id,
            "title": title,
            **fields
        }
    )

    assert response.status_code == 201, response.text

    return response.json()


def fetch_one(query, parameters=()):

    with get_connection() as connection:

        with connection.cursor(
            row_factory=dict_row
        ) as cursor:

            cursor.execute(
                query,
                parameters
            )

            return cursor.fetchone()


def fetch_group(plan_id, subject_id=None):

    with get_connection() as connection:

        with connection.cursor(
            row_factory=dict_row
        ) as cursor:

            cursor.execute("""
                SELECT
                    id,
                    position,
                    title

                FROM study_plan.study_modules

                WHERE plan_id = %s

                  AND subject_id IS NOT DISTINCT FROM %s

                ORDER BY position ASC, id ASC
            """, (
                UUID(plan_id),
                UUID(subject_id) if subject_id else None
            ))

            return cursor.fetchall()


def assert_group_order(
    plan_id,
    subject_id,
    expected_ids
):

    records = fetch_group(
        plan_id,
        subject_id
    )

    assert [
        str(item["id"])
        for item in records
    ] == expected_ids

    assert [
        item["position"]
        for item in records
    ] == list(
        range(1, len(expected_ids) + 1)
    )


# ==========================================================
# 2. СПІЛЬНІ ТЕСТОВІ ДАНІ
# ==========================================================

@pytest.fixture
def plan_context(authenticated_client):

    plan_id = create_plan(
        authenticated_client
    )

    subject_id = create_subject(
        authenticated_client
    )

    assign_subject(
        authenticated_client,
        plan_id,
        subject_id
    )

    return plan_id, subject_id


# ==========================================================
# 3. ПОВНИЙ ЦИКЛ CRUD
# ==========================================================

def test_module_crud(
    authenticated_client,
    plan_context
):

    plan_id, subject_id = plan_context

    module = create_module(
        authenticated_client,
        plan_id,
        "Теоретичний модуль",
        subject_id,
        description="Початковий опис"
    )

    module_id = module["id"]

    path = f"/modules/{module_id}"

    assert module["position"] == 1

    assert module["plan_id"] == plan_id

    assert module["subject_id"] == subject_id

    record = fetch_one("""
        SELECT *
        FROM study_plan.study_modules
        WHERE id = %s
    """, (UUID(module_id),))

    assert record["title"] == "Теоретичний модуль"

    response = authenticated_client.get(path)

    assert response.status_code == 200

    assert response.json() == module

    response = authenticated_client.patch(
        path,
        json={
            "title": "Оновлений модуль",
            "description": None
        }
    )

    assert response.status_code == 200

    updated = response.json()

    assert updated["title"] == "Оновлений модуль"

    assert updated["description"] is None

    assert updated["position"] == 1

    assert updated["plan_id"] == plan_id

    assert updated["subject_id"] == subject_id

    assert updated["created_at"] == module["created_at"]

    # Перевірка відображення модуля у структурі плану
    response = authenticated_client.get(
        f"/plans/{plan_id}/structure"
    )

    assert response.status_code == 200

    assert response.json()["modules"][0]["id"] == module_id

    response = authenticated_client.delete(path)

    assert response.status_code == 204

    assert response.content == b""

    assert fetch_one("""
        SELECT id
        FROM study_plan.study_modules
        WHERE id = %s
    """, (UUID(module_id),)) is None

    assert authenticated_client.get(
        path
    ).status_code == 404

    assert authenticated_client.delete(
        path
    ).status_code == 404


# ==========================================================
# 4. НЕЗАЛЕЖНІСТЬ ГРУП МОДУЛІВ
# ==========================================================

def test_independent_module_groups(
    authenticated_client,
    plan_context
):

    plan_id, subject_id = plan_context

    another_subject_id = create_subject(
        authenticated_client,
        "Бази даних"
    )

    assign_subject(
        authenticated_client,
        plan_id,
        another_subject_id
    )

    general = [
        create_module(
            authenticated_client,
            plan_id,
            f"Загальний {i}"
        )
        for i in range(1, 4)
    ]

    first_group = [
        create_module(
            authenticated_client,
            plan_id,
            f"Предметний {i}",
            subject_id
        )
        for i in range(1, 3)
    ]

    second_group = create_module(
        authenticated_client,
        plan_id,
        "Інша дисципліна",
        another_subject_id
    )

    assert [
        item["position"]
        for item in general
    ] == [1, 2, 3]

    assert [
        item["position"]
        for item in first_group
    ] == [1, 2]

    assert second_group["position"] == 1

    assert_group_order(
        plan_id,
        None,
        [item["id"] for item in general]
    )

    assert_group_order(
        plan_id,
        subject_id,
        [item["id"] for item in first_group]
    )

    assert_group_order(
        plan_id,
        another_subject_id,
        [second_group["id"]]
    )

    # Інший навчальний план має незалежні позиції
    another_plan = create_plan(
        authenticated_client,
        "Другий план"
    )

    module = create_module(
        authenticated_client,
        another_plan,
        "Незалежний модуль"
    )

    assert module["position"] == 1


# ==========================================================
# 5. ПРЕДМЕТНІ ЗВ'ЯЗКИ
# ==========================================================

def test_subject_must_belong_to_plan(
    authenticated_client
):

    plan_id = create_plan(authenticated_client)

    subject_id = create_subject(authenticated_client)

    data = {
        "plan_id": plan_id,
        "subject_id": subject_id,
        "title": "Предметний модуль"
    }

    response = authenticated_client.post(
        "/modules",
        json=data
    )

    assert response.status_code == 409

    assert fetch_group(
        plan_id,
        subject_id
    ) == []

    # Після додавання дисципліни створення дозволено
    assign_subject(
        authenticated_client,
        plan_id,
        subject_id
    )

    response = authenticated_client.post(
        "/modules",
        json=data
    )

    assert response.status_code == 201

    assert response.json()["position"] == 1


# ==========================================================
# 6. ПОШУК, ФІЛЬТРАЦІЯ ТА ПАГІНАЦІЯ
# ==========================================================

def test_module_list_filters(
    authenticated_client,
    plan_context
):

    plan_id, subject_id = plan_context

    first = create_module(
        authenticated_client,
        plan_id,
        "Python Theory",
        subject_id
    )

    second = create_module(
        authenticated_client,
        plan_id,
        "Python Practice",
        subject_id
    )

    create_module(
        authenticated_client,
        plan_id,
        "Databases",
        subject_id
    )

    create_module(
        authenticated_client,
        plan_id,
        "Python General"
    )

    params = {
        "plan_id": plan_id,
        "subject_id": subject_id,
        "search": "pYtHoN",
        "limit": 1,
        "offset": 0
    }

    response = authenticated_client.get(
        "/modules",
        params=params
    )

    assert response.status_code == 200

    assert response.json()["total"] == 2

    assert response.json()["items"][0]["id"] == first["id"]

    params["offset"] = 1

    response = authenticated_client.get(
        "/modules",
        params=params
    )

    assert response.status_code == 200

    assert response.json()["items"][0]["id"] == second["id"]

    params["offset"] = 2

    response = authenticated_client.get(
        "/modules",
        params=params
    )

    assert response.status_code == 200

    assert response.json()["total"] == 2

    assert response.json()["items"] == []


# ==========================================================
# 7. ЗМІНА ПОРЯДКУ МОДУЛІВ
# ==========================================================

@pytest.mark.parametrize(
    "subject_group",
    [False, True]
)
def test_reorder_modules(
    authenticated_client,
    plan_context,
    subject_group
):

    plan_id, subject_id = plan_context

    group_subject = (
        subject_id if subject_group else None
    )

    modules = [
        create_module(
            authenticated_client,
            plan_id,
            f"Модуль {i}",
            group_subject
        )
        for i in range(1, 4)
    ]

    expected_ids = [
        modules[2]["id"],
        modules[0]["id"],
        modules[1]["id"]
    ]

    # Створення незалежної групи
    independent_subject = (
        None if subject_group else subject_id
    )

    independent = create_module(
        authenticated_client,
        plan_id,
        "Незалежний модуль",
        independent_subject
    )

    response = authenticated_client.patch(
        "/modules/reorder",
        json={
            "plan_id": plan_id,
            "subject_id": group_subject,
            "module_ids": expected_ids
        }
    )

    assert response.status_code == 200, response.text

    result = response.json()

    assert [
        item["id"]
        for item in result
    ] == expected_ids

    assert [
        item["position"]
        for item in result
    ] == [1, 2, 3]

    # Перевірка зафіксованих даних PostgreSQL
    assert_group_order(
        plan_id,
        group_subject,
        expected_ids
    )

    # Незалежна група не повинна змінитися
    assert_group_order(
        plan_id,
        independent_subject,
        [independent["id"]]
    )


def test_invalid_reorder_preserves_positions(
    authenticated_client,
    plan_context
):

    plan_id, subject_id = plan_context

    first = create_module(
        authenticated_client,
        plan_id,
        "Перший",
        subject_id
    )

    second = create_module(
        authenticated_client,
        plan_id,
        "Другий",
        subject_id
    )

    general = create_module(
        authenticated_client,
        plan_id,
        "Загальний"
    )

    before = [
        first["id"],
        second["id"]
    ]

    cases = [
        ([first["id"]], 400),
        ([first["id"], general["id"]], 400),
        ([first["id"], first["id"]], 422)
    ]

    for module_ids, expected_status in cases:

        response = authenticated_client.patch(
            "/modules/reorder",
            json={
                "plan_id": plan_id,
                "subject_id": subject_id,
                "module_ids": module_ids
            }
        )

        assert response.status_code == expected_status

        assert_group_order(
            plan_id,
            subject_id,
            before
        )


# ==========================================================
# 8. ВІДНОВЛЕННЯ ПОЗИЦІЙ ПІСЛЯ ВИДАЛЕННЯ
# ==========================================================

def test_delete_module_compacts_positions(
    authenticated_client,
    plan_context
):

    plan_id, subject_id = plan_context

    modules = [
        create_module(
            authenticated_client,
            plan_id,
            f"Модуль {i}",
            subject_id
        )
        for i in range(1, 5)
    ]

    response = authenticated_client.delete(
        f"/modules/{modules[1]['id']}"
    )

    assert response.status_code == 204

    remaining = [
        modules[0]["id"],
        modules[2]["id"],
        modules[3]["id"]
    ]

    assert_group_order(
        plan_id,
        subject_id,
        remaining
    )

    new_module = create_module(
        authenticated_client,
        plan_id,
        "Новий модуль",
        subject_id
    )

    assert new_module["position"] == 4

    assert_group_order(
        plan_id,
        subject_id,
        remaining + [new_module["id"]]
    )


# ==========================================================
# 9. ІЗОЛЯЦІЯ КОРИСТУВАЧІВ
# ==========================================================

def test_module_owner_isolation(
    client_factory,
    test_user_id,
    other_user_id
):

    first_client = client_factory(test_user_id)

    second_client = client_factory(other_user_id)

    first_plan = create_plan(
        first_client,
        "План A"
    )

    second_plan = create_plan(
        second_client,
        "План B"
    )

    second_subject = create_subject(
        second_client,
        "Дисципліна B"
    )

    module = create_module(
        first_client,
        first_plan
    )

    path = f"/modules/{module['id']}"

    assert second_client.get(
        path
    ).status_code == 404

    assert second_client.patch(
        path,
        json={"title": "Стороння зміна"}
    ).status_code == 404

    assert second_client.delete(
        path
    ).status_code == 404

    assert second_client.get(
        "/modules"
    ).json()["total"] == 0

    assert second_client.get(
        "/modules",
        params={"plan_id": first_plan}
    ).status_code == 404

    response = second_client.post(
        "/modules",
        json={
            "plan_id": first_plan,
            "title": "Чужий модуль"
        }
    )

    assert response.status_code == 404

    response = first_client.post(
        "/modules",
        json={
            "plan_id": first_plan,
            "subject_id": second_subject,
            "title": "Чужа дисципліна"
        }
    )

    assert response.status_code == 404

    response = second_client.patch(
        "/modules/reorder",
        json={
            "plan_id": first_plan,
            "subject_id": None,
            "module_ids": [module["id"]]
        }
    )

    assert response.status_code == 404

    # Власний модуль іншого користувача
    own_module = create_module(
        second_client,
        second_plan
    )

    assert own_module["position"] == 1

    assert first_client.get(path).json() == module


# ==========================================================
# 10. ПІДГОТОВКА ЗАЛЕЖНИХ РЕСУРСІВ
# ==========================================================

def insert_module_task(
    user_id,
    module_id,
    subject_id=None
):

    with get_connection() as connection:

        with connection.cursor() as cursor:

            cursor.execute("""
                INSERT INTO study_plan.study_tasks (
                    user_id,
                    module_id,
                    subject_id,
                    task_type,
                    title
                )

                VALUES (%s, %s, %s, %s, %s)

                RETURNING id
            """, (
                user_id,
                UUID(module_id),
                UUID(subject_id) if subject_id else None,
                "practical_work",
                "Залежне завдання"
            ))

            return cursor.fetchone()[0]


def insert_task_resources(
    user_id,
    task_id
):

    with get_connection() as connection:

        with connection.cursor() as cursor:

            cursor.execute("""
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
            """, (
                user_id,
                task_id,
                "assignment_work",
                "Підготовка завдання",
                "2026-12-01T10:00:00Z",
                "2026-12-01T11:00:00Z"
            ))

            session_id = cursor.fetchone()[0]

            cursor.execute("""
                INSERT INTO study_plan.important_events (
                    user_id,
                    task_id,
                    event_type,
                    title,
                    event_date
                )

                VALUES (%s, %s, %s, %s, %s)

                RETURNING id
            """, (
                user_id,
                task_id,
                "deadline",
                "Термін здачі",
                "2026-12-15"
            ))

            event_id = cursor.fetchone()[0]

    return session_id, event_id


# ==========================================================
# 11. БЕЗПЕЧНЕ ВИДАЛЕННЯ МОДУЛІВ
# ==========================================================

@pytest.mark.parametrize(
    "subject_group,task_has_subject",
    [
        (True, False),
        (False, True),
        (False, False)
    ]
)
def test_safe_module_delete(
    authenticated_client,
    plan_context,
    test_user_id,
    subject_group,
    task_has_subject
):

    plan_id, subject_id = plan_context

    module_subject = (
        subject_id if subject_group else None
    )

    task_subject = (
        subject_id if task_has_subject else None
    )

    module = create_module(
        authenticated_client,
        plan_id,
        "Модуль із завданням",
        module_subject
    )

    task_id = insert_module_task(
        test_user_id,
        module["id"],
        task_subject
    )

    session_id, event_id = insert_task_resources(
        test_user_id,
        task_id
    )

    response = authenticated_client.delete(
        f"/modules/{module['id']}"
    )

    assert response.status_code == 204, response.text

    # Модуль видалено
    assert fetch_one("""
        SELECT id
        FROM study_plan.study_modules
        WHERE id = %s
    """, (UUID(module["id"]),)) is None

    # Завдання збережено
    task = fetch_one("""
        SELECT
            id,
            plan_id,
            subject_id,
            module_id

        FROM study_plan.study_tasks

        WHERE id = %s
    """, (task_id,))

    expected_subject = (
        UUID(subject_id)
        if subject_group or task_has_subject
        else None
    )

    assert task is not None

    assert task["module_id"] is None

    assert task["plan_id"] == UUID(plan_id)

    assert task["subject_id"] == expected_subject

    # Сесія та подія залишаються пов'язаними із завданням
    session = fetch_one("""
        SELECT task_id
        FROM study_plan.study_sessions
        WHERE id = %s
    """, (session_id,))

    event = fetch_one("""
        SELECT task_id
        FROM study_plan.important_events
        WHERE id = %s
    """, (event_id,))

    assert session["task_id"] == task_id

    assert event["task_id"] == task_id

    # Перевірка фактичного контексту у структурі плану
    response = authenticated_client.get(
        f"/plans/{plan_id}/structure"
    )

    assert response.status_code == 200

    structure = response.json()

    assert structure["modules"] == []

    expected_subject_string = (
        str(expected_subject)
        if expected_subject is not None
        else None
    )

    for collection, resource_id in [
        ("tasks", task_id),
        ("sessions", session_id),
        ("events", event_id)
    ]:

        resource = next(
            item
            for item in structure[collection]
            if item["id"] == str(resource_id)
        )

        assert resource["plan_id"] == plan_id

        assert resource["subject_id"] == (
            expected_subject_string
        )


# ==========================================================
# 12. АТОМАРНІСТЬ ВИДАЛЕННЯ
# ==========================================================

def test_module_delete_rollback(
    authenticated_client,
    plan_context,
    test_user_id,
    monkeypatch
):

    plan_id, subject_id = plan_context

    module = create_module(
        authenticated_client,
        plan_id,
        "Модуль",
        subject_id
    )

    second = create_module(
        authenticated_client,
        plan_id,
        "Другий модуль",
        subject_id
    )

    task_id = insert_module_task(
        test_user_id,
        module["id"]
    )

    # Помилка після відокремлення завдання
    def fail_delete(*args, **kwargs):

        raise ForeignKeyViolation(
            "Test deletion conflict"
        )

    monkeypatch.setattr(
        service.repository,
        "delete_module",
        fail_delete
    )

    response = authenticated_client.delete(
        f"/modules/{module['id']}"
    )

    assert response.status_code == 409

    # Обидва модулі та їхні позиції збереглися
    assert_group_order(
        plan_id,
        subject_id,
        [
            module["id"],
            second["id"]
        ]
    )

    # Попередні зміни завдання повинні бути відкочені
    task = fetch_one("""
        SELECT
            module_id,
            plan_id,
            subject_id

        FROM study_plan.study_tasks

        WHERE id = %s
    """, (task_id,))

    assert task["module_id"] == UUID(module["id"])

    assert task["plan_id"] is None

    assert task["subject_id"] is None
