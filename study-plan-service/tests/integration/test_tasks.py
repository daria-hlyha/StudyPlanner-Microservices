
"""
Інтеграційні тести навчальних завдань.

Перевірка реальних операцій PostgreSQL,
успадкованих зв'язків та збереження залежних ресурсів.
"""

from uuid import UUID

import pytest

from psycopg.errors import ForeignKeyViolation
from psycopg.rows import dict_row

from database import get_connection

from services import tasks as service


# ==========================================================
# 1. ДОПОМІЖНІ ФУНКЦІЇ
# ==========================================================

def post_resource(client, path, data):

    response = client.post(path, json=data)

    assert response.status_code == 201, response.text

    return response.json()


def create_task(client, title="Навчальне завдання", **fields):

    return post_resource(
        client,
        "/tasks",
        {
            "task_type": "practical_work",
            "title": title,
            **fields
        }
    )


def fetch_one(query, parameters=()):

    with get_connection() as connection:

        with connection.cursor(
            row_factory=dict_row
        ) as cursor:

            cursor.execute(query, parameters)

            return cursor.fetchone()


def fetch_task(task_id):

    return fetch_one("""
        SELECT *
        FROM study_plan.study_tasks
        WHERE id = %s
    """, (UUID(task_id),))


# ==========================================================
# 2. СПІЛЬНІ ТЕСТОВІ ДАНІ
# ==========================================================

@pytest.fixture
def task_context(authenticated_client):

    client = authenticated_client

    plan = post_resource(
        client,
        "/plans",
        {
            "plan_type": "academic",
            "title": "Навчальний план"
        }
    )

    subject = post_resource(
        client,
        "/subjects",
        {"name": "Програмування"}
    )

    other_subject = post_resource(
        client,
        "/subjects",
        {"name": "Бази даних"}
    )

    for item in [subject, other_subject]:

        post_resource(
            client,
            f"/plans/{plan['id']}/subjects",
            {"subject_id": item["id"]}
        )

    module = post_resource(
        client,
        "/modules",
        {
            "plan_id": plan["id"],
            "subject_id": subject["id"],
            "title": "Предметний модуль"
        }
    )

    general_module = post_resource(
        client,
        "/modules",
        {
            "plan_id": plan["id"],
            "title": "Загальний модуль"
        }
    )

    return {
        "plan_id": plan["id"],
        "subject_id": subject["id"],
        "other_subject_id": other_subject["id"],
        "module_id": module["id"],
        "general_module_id": general_module["id"]
    }


# ==========================================================
# 3. ПОВНИЙ ЦИКЛ CRUD
# ==========================================================

def test_task_crud(authenticated_client, test_user_id):

    task = create_task(
        authenticated_client,
        "Практична робота №3",
        task_number=3,
        description="Початковий опис"
    )

    task_id = task["id"]

    path = f"/tasks/{task_id}"

    assert task["user_id"] == str(test_user_id)

    assert task["direct_links"] == {
        "subject_id": None,
        "plan_id": None,
        "module_id": None
    }

    record = fetch_task(task_id)

    assert record["title"] == "Практична робота №3"
    assert record["task_number"] == 3

    response = authenticated_client.get(path)

    assert response.status_code == 200
    assert response.json() == task

    response = authenticated_client.patch(
        path,
        json={
            "title": "Оновлене завдання",
            "description": None,
            "task_number": None,
            "task_type": "laboratory_work"
        }
    )

    assert response.status_code == 200

    updated = response.json()

    assert updated["title"] == "Оновлене завдання"
    assert updated["description"] is None
    assert updated["task_number"] is None
    assert updated["task_type"] == "laboratory_work"
    assert updated["created_at"] == task["created_at"]

    record = fetch_task(task_id)

    assert record["description"] is None
    assert record["task_number"] is None

    response = authenticated_client.delete(path)

    assert response.status_code == 204
    assert response.content == b""

    assert fetch_task(task_id) is None

    assert authenticated_client.get(
        path
    ).status_code == 404

    assert authenticated_client.delete(
        path
    ).status_code == 404


# ==========================================================
# 4. ПРЯМІ ТА УСПАДКОВАНІ ЗВ'ЯЗКИ
# ==========================================================

@pytest.mark.parametrize(
    "mode",
    [
        "standalone",
        "subject",
        "plan",
        "plan_subject",
        "general_module",
        "general_module_subject",
        "subject_module",
        "subject_module_matching_subject"
    ]
)
def test_task_context_variants(
    authenticated_client,
    task_context,
    mode
):

    ctx = task_context

    direct = {
        "subject_id": None,
        "plan_id": None,
        "module_id": None
    }

    if mode == "subject":

        direct["subject_id"] = ctx["subject_id"]

    elif mode == "plan":

        direct["plan_id"] = ctx["plan_id"]

    elif mode == "plan_subject":

        direct["plan_id"] = ctx["plan_id"]
        direct["subject_id"] = ctx["subject_id"]

    elif mode in [
        "general_module",
        "general_module_subject"
    ]:

        direct["module_id"] = ctx["general_module_id"]

        if mode == "general_module_subject":

            direct["subject_id"] = ctx["subject_id"]

    elif mode in [
        "subject_module",
        "subject_module_matching_subject"
    ]:

        direct["module_id"] = ctx["module_id"]

        if mode == "subject_module_matching_subject":

            direct["subject_id"] = ctx["subject_id"]

    task = create_task(
        authenticated_client,
        **direct
    )

    expected_direct = dict(direct)

    expected_plan = direct["plan_id"]
    expected_subject = direct["subject_id"]

    if direct["module_id"] is not None:

        expected_plan = ctx["plan_id"]

    if direct["module_id"] == ctx["module_id"]:

        expected_subject = ctx["subject_id"]
        expected_direct["subject_id"] = None

    assert task["plan_id"] == expected_plan

    assert task["subject_id"] == expected_subject

    assert task["direct_links"] == expected_direct

    # Перевірка фактичних значень PostgreSQL
    record = fetch_task(task["id"])

    for field, value in expected_direct.items():

        assert record[field] == (
            UUID(value) if value else None
        )

    # Перевірка структури навчального плану
    if expected_plan is not None:

        response = authenticated_client.get(
            f"/plans/{expected_plan}/structure"
        )

        assert response.status_code == 200

        item = next(
            value
            for value in response.json()["tasks"]
            if value["id"] == task["id"]
        )

        assert item["plan_id"] == expected_plan

        assert item["subject_id"] == expected_subject


# ==========================================================
# 5. НЕКОРЕКТНИЙ НАВЧАЛЬНИЙ КОНТЕКСТ
# ==========================================================

def test_invalid_task_context(
    authenticated_client,
    task_context
):

    ctx = task_context

    unassigned = post_resource(
        authenticated_client,
        "/subjects",
        {"name": "Незалежна дисципліна"}
    )

    cases = [
        (
            {
                "plan_id": ctx["plan_id"],
                "module_id": ctx["module_id"]
            },
            400
        ),
        (
            {
                "module_id": ctx["module_id"],
                "subject_id": ctx["other_subject_id"]
            },
            409
        ),
        (
            {
                "plan_id": ctx["plan_id"],
                "subject_id": unassigned["id"]
            },
            409
        ),
        (
            {
                "module_id": ctx["general_module_id"],
                "subject_id": unassigned["id"]
            },
            409
        )
    ]

    for fields, expected_status in cases:

        response = authenticated_client.post(
            "/tasks",
            json={
                "task_type": "homework",
                "title": "Invalid task",
                **fields
            }
        )

        assert response.status_code == expected_status

    response = authenticated_client.get("/tasks")

    assert response.status_code == 200

    assert response.json()["total"] == 0


# ==========================================================
# 6. ПОШУК ТА ФІЛЬТРАЦІЯ
# ==========================================================

def test_task_list_filters(
    authenticated_client,
    task_context
):

    ctx = task_context

    first = create_task(
        authenticated_client,
        "Python A",
        module_id=ctx["module_id"]
    )

    second = create_task(
        authenticated_client,
        "Python B",
        plan_id=ctx["plan_id"],
        subject_id=ctx["subject_id"]
    )

    create_task(
        authenticated_client,
        "Python C",
        task_type="homework",
        module_id=ctx["module_id"]
    )

    create_task(
        authenticated_client,
        "Python D"
    )

    params = {
        "plan_id": ctx["plan_id"],
        "subject_id": ctx["subject_id"],
        "task_type": "practical_work",
        "search": "pYtHoN",
        "limit": 1,
        "offset": 0
    }

    for offset, task in enumerate([first, second]):

        params["offset"] = offset

        response = authenticated_client.get(
            "/tasks",
            params=params
        )

        assert response.status_code == 200

        result = response.json()

        assert result["total"] == 2

        assert result["items"][0]["id"] == task["id"]

    params["offset"] = 2

    response = authenticated_client.get(
        "/tasks",
        params=params
    )

    assert response.status_code == 200
    assert response.json()["total"] == 2
    assert response.json()["items"] == []

    response = authenticated_client.get(
        "/tasks",
        params={
            "module_id": ctx["module_id"]
        }
    )

    assert response.status_code == 200

    assert response.json()["total"] == 2


# ==========================================================
# 7. ЗМІНА НАВЧАЛЬНОГО КОНТЕКСТУ
# ==========================================================

def test_task_context_update(
    authenticated_client,
    task_context
):

    ctx = task_context

    task = create_task(
        authenticated_client,
        plan_id=ctx["plan_id"],
        subject_id=ctx["subject_id"]
    )

    path = f"/tasks/{task['id']}"

    # Перенесення завдання до предметного модуля
    response = authenticated_client.patch(
        path,
        json={
            "plan_id": None,
            "module_id": ctx["module_id"]
        }
    )

    assert response.status_code == 200

    result = response.json()

    assert result["direct_links"] == {
        "subject_id": None,
        "plan_id": None,
        "module_id": ctx["module_id"]
    }

    assert result["plan_id"] == ctx["plan_id"]
    assert result["subject_id"] == ctx["subject_id"]

    # Повернення до прямого контексту
    response = authenticated_client.patch(
        path,
        json={
            "module_id": None,
            "plan_id": ctx["plan_id"],
            "subject_id": ctx["subject_id"]
        }
    )

    assert response.status_code == 200

    assert response.json()["direct_links"] == {
        "module_id": None,
        "plan_id": ctx["plan_id"],
        "subject_id": ctx["subject_id"]
    }

    # Перетворення на самостійне завдання
    response = authenticated_client.patch(
        path,
        json={
            "plan_id": None,
            "subject_id": None
        }
    )

    assert response.status_code == 200

    result = response.json()

    assert result["plan_id"] is None
    assert result["subject_id"] is None
    assert result["module_id"] is None


# ==========================================================
# 8. ІЗОЛЯЦІЯ КОРИСТУВАЧІВ
# ==========================================================

def test_task_owner_isolation(
    client_factory,
    test_user_id,
    other_user_id
):

    first = client_factory(test_user_id)
    second = client_factory(other_user_id)

    plan = post_resource(
        first,
        "/plans",
        {
            "plan_type": "academic",
            "title": "План A"
        }
    )

    subject = post_resource(
        first,
        "/subjects",
        {"name": "Дисципліна A"}
    )

    module = post_resource(
        first,
        "/modules",
        {
            "plan_id": plan["id"],
            "title": "Модуль A"
        }
    )

    task = create_task(
        first,
        module_id=module["id"]
    )

    path = f"/tasks/{task['id']}"

    assert second.get(path).status_code == 404

    assert second.patch(
        path,
        json={"title": "Стороння зміна"}
    ).status_code == 404

    assert second.delete(path).status_code == 404

    assert second.get("/tasks").json()["total"] == 0

    for field, resource_id in [
        ("plan_id", plan["id"]),
        ("subject_id", subject["id"]),
        ("module_id", module["id"])
    ]:

        response = second.post(
            "/tasks",
            json={
                "task_type": "homework",
                "title": "Стороннє завдання",
                field: resource_id
            }
        )

        assert response.status_code == 404

        response = second.get(
            "/tasks",
            params={field: resource_id}
        )

        assert response.status_code == 404

    assert first.get(path).json() == task


# ==========================================================
# 9. ПІДГОТОВКА ЗАЛЕЖНИХ РЕСУРСІВ
# ==========================================================

def insert_task_resources(
    user_id,
    task_id,
    subject_id=None,
    with_class=False
):

    result = {}

    with get_connection() as connection:

        with connection.cursor() as cursor:

            # Навчальна сесія завдання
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
                UUID(task_id),
                "assignment_work",
                "Підготовка завдання",
                "2026-12-01T10:00:00Z",
                "2026-12-01T11:00:00Z"
            ))

            result["session_id"] = cursor.fetchone()[0]

            # Дедлайн завдання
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
                UUID(task_id),
                "deadline",
                "Термін здачі",
                "2026-12-15"
            ))

            result["event_id"] = cursor.fetchone()[0]

            if with_class:

                # Налаштування типу заняття
                cursor.execute("""
                    INSERT INTO study_plan.subject_class_types (
                        subject_id,
                        class_type
                    )
                    VALUES (%s, %s)
                    ON CONFLICT DO NOTHING
                """, (
                    UUID(subject_id),
                    "practical"
                ))

                # Навчальне заняття
                cursor.execute("""
                    INSERT INTO study_plan.scheduled_classes (
                        subject_id,
                        class_type,
                        start_at,
                        end_at
                    )
                    VALUES (%s, %s, %s, %s)
                    RETURNING id
                """, (
                    UUID(subject_id),
                    "practical",
                    "2026-12-16T10:00:00Z",
                    "2026-12-16T11:30:00Z"
                ))

                class_id = cursor.fetchone()[0]

                result["class_id"] = class_id

                # Подія, пов'язана із завданням і заняттям
                cursor.execute("""
                    INSERT INTO study_plan.important_events (
                        user_id,
                        task_id,
                        class_id,
                        event_type,
                        title
                    )
                    VALUES (%s, %s, %s, %s, %s)
                    RETURNING id
                """, (
                    user_id,
                    UUID(task_id),
                    class_id,
                    "defense",
                    "Захист практичної роботи"
                ))

                result["class_event_id"] = (
                    cursor.fetchone()[0]
                )

    return result


# ==========================================================
# 10. ЗАХИСТ КОНТЕКСТУ ЗАЛЕЖНИХ РЕСУРСІВ
# ==========================================================

def test_context_update_with_dependencies(
    authenticated_client,
    task_context,
    test_user_id
):

    ctx = task_context

    task = create_task(
        authenticated_client,
        module_id=ctx["module_id"]
    )

    insert_task_resources(
        test_user_id,
        task["id"]
    )

    path = f"/tasks/{task['id']}"

    response = authenticated_client.patch(
        path,
        json={
            "module_id": None,
            "plan_id": ctx["plan_id"]
        }
    )

    assert response.status_code == 409

    assert authenticated_client.get(
        path
    ).json() == task

    # Редагування назви не змінює контекст
    response = authenticated_client.patch(
        path,
        json={"title": "Оновлена назва"}
    )

    assert response.status_code == 200

    assert response.json()["module_id"] == ctx["module_id"]

    # Повторне передавання того самого зв'язку дозволено
    response = authenticated_client.patch(
        path,
        json={"module_id": ctx["module_id"]}
    )

    assert response.status_code == 200


# ==========================================================
# 11. БЕЗПЕЧНЕ ВИДАЛЕННЯ ЗАВДАННЯ
# ==========================================================

@pytest.mark.parametrize(
    "mode",
    [
        "standalone",
        "direct",
        "subject_module",
        "general_module"
    ]
)
def test_safe_task_delete(
    authenticated_client,
    task_context,
    test_user_id,
    mode
):

    ctx = task_context

    fields = {}

    if mode == "direct":

        fields = {
            "plan_id": ctx["plan_id"],
            "subject_id": ctx["subject_id"]
        }

    elif mode == "subject_module":

        fields = {
            "module_id": ctx["module_id"]
        }

    elif mode == "general_module":

        fields = {
            "module_id": ctx["general_module_id"],
            "subject_id": ctx["subject_id"]
        }

    task = create_task(
        authenticated_client,
        **fields
    )

    resources = insert_task_resources(
        test_user_id,
        task["id"],
        subject_id=ctx["subject_id"],
        with_class=mode != "standalone"
    )

    response = authenticated_client.delete(
        f"/tasks/{task['id']}"
    )

    assert response.status_code == 204, response.text

    assert fetch_task(task["id"]) is None

    expected_plan = (
        UUID(task["plan_id"])
        if task["plan_id"]
        else None
    )

    expected_subject = (
        UUID(task["subject_id"])
        if task["subject_id"]
        else None
    )

    # Збереження навчальної сесії
    session = fetch_one("""
        SELECT *
        FROM study_plan.study_sessions
        WHERE id = %s
    """, (resources["session_id"],))

    assert session is not None
    assert session["task_id"] is None
    assert session["plan_id"] == expected_plan
    assert session["subject_id"] == expected_subject
    assert session["title"] == "Підготовка завдання"

    # Збереження дедлайну
    event = fetch_one("""
        SELECT *
        FROM study_plan.important_events
        WHERE id = %s
    """, (resources["event_id"],))

    assert event is not None
    assert event["task_id"] is None
    assert event["plan_id"] == expected_plan
    assert event["subject_id"] == expected_subject

    assert event["event_date"].isoformat() == (
        "2026-12-15"
    )

    if "class_event_id" in resources:

        # Збереження події, пов'язаної із заняттям
        class_event = fetch_one("""
            SELECT *
            FROM study_plan.important_events
            WHERE id = %s
        """, (resources["class_event_id"],))

        assert class_event["task_id"] is None

        assert class_event["plan_id"] == expected_plan

        assert class_event["class_id"] == (
            resources["class_id"]
        )

        assert class_event["subject_id"] is None

        # Заняття залишається в БД
        assert fetch_one("""
            SELECT id
            FROM study_plan.scheduled_classes
            WHERE id = %s
        """, (resources["class_id"],)) is not None

    # Узгодженість зі структурою плану
    if expected_plan is not None:

        response = authenticated_client.get(
            f"/plans/{expected_plan}/structure"
        )

        assert response.status_code == 200

        structure = response.json()

        assert not any(
            item["id"] == task["id"]
            for item in structure["tasks"]
        )

        assert any(
            item["id"] == str(resources["session_id"])
            and item["task_id"] is None
            and item["subject_id"] == task["subject_id"]
            for item in structure["sessions"]
        )

        assert any(
            item["id"] == str(resources["event_id"])
            and item["task_id"] is None
            and item["subject_id"] == task["subject_id"]
            for item in structure["events"]
        )


# ==========================================================
# 12. ПОДІЯ З ВЛАСНОЮ ДИСЦИПЛІНОЮ
# ==========================================================

def test_delete_task_preserves_event_subject(
    authenticated_client,
    task_context,
    test_user_id
):

    ctx = task_context

    # Завдання має план, але не має дисципліни
    task = create_task(
        authenticated_client,
        plan_id=ctx["plan_id"]
    )

    with get_connection() as connection:

        with connection.cursor() as cursor:

            cursor.execute("""
                INSERT INTO study_plan.important_events (
                    user_id,
                    task_id,
                    subject_id,
                    event_type,
                    title,
                    event_date
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING id
            """, (
                test_user_id,
                UUID(task["id"]),
                UUID(ctx["subject_id"]),
                "deadline",
                "Предметний дедлайн",
                "2026-12-15"
            ))

            event_id = cursor.fetchone()[0]

    response = authenticated_client.delete(
        f"/tasks/{task['id']}"
    )

    assert response.status_code == 204

    event = fetch_one("""
        SELECT task_id, plan_id, subject_id

        FROM study_plan.important_events

        WHERE id = %s
    """, (event_id,))

    assert event["task_id"] is None

    assert event["plan_id"] == UUID(ctx["plan_id"])

    assert event["subject_id"] == UUID(ctx["subject_id"])


# ==========================================================
# 13. АТОМАРНІСТЬ ВИДАЛЕННЯ
# ==========================================================

def test_task_delete_rollback(
    authenticated_client,
    task_context,
    test_user_id,
    monkeypatch
):

    ctx = task_context

    task = create_task(
        authenticated_client,
        module_id=ctx["module_id"]
    )

    resources = insert_task_resources(
        test_user_id,
        task["id"]
    )

    def fail_delete(*args, **kwargs):

        raise ForeignKeyViolation(
            "Test deletion conflict"
        )

    monkeypatch.setattr(
        service.repository,
        "delete_task",
        fail_delete
    )

    response = authenticated_client.delete(
        f"/tasks/{task['id']}"
    )

    assert response.status_code == 409

    # Завдання не видалено
    assert fetch_task(task["id"]) is not None

    # Відокремлення сесії повинно бути відкочене
    session = fetch_one("""
        SELECT task_id, plan_id, subject_id
        FROM study_plan.study_sessions
        WHERE id = %s
    """, (resources["session_id"],))

    assert session["task_id"] == UUID(task["id"])
    assert session["plan_id"] is None
    assert session["subject_id"] is None

    # Відокремлення події також відкочене
    event = fetch_one("""
        SELECT task_id, plan_id, subject_id
        FROM study_plan.important_events
        WHERE id = %s
    """, (resources["event_id"],))

    assert event["task_id"] == UUID(task["id"])
    assert event["plan_id"] is None
    assert event["subject_id"] is None
