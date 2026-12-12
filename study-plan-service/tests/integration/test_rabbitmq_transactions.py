
"""
Інтеграційні тести RabbitMQ Study Plan Service.

Перевірка реальних транзакцій PostgreSQL,
Transactional Outbox та ідемпотентної
обробки інтеграційних повідомлень.
"""

import json

from uuid import uuid4, UUID

import pytest

from psycopg.rows import dict_row

from database import get_connection

from schemas.tasks import TaskCreate, TaskUpdate

from services import tasks as task_service

from services import plans as plans_service

from integration_events import (
    TASK_CREATED,
    TASK_UPDATED,
    TASK_DELETED,
    MODULE_DELETED,
    PLAN_DELETED,
    USER_REGISTERED
)

from event_handlers import process_message, HANDLERS


# ==========================================================
# 1. ДОПОМІЖНІ ФУНКЦІЇ
# ==========================================================

def fetch_all(query, parameters=()):

    with get_connection() as connection:

        with connection.cursor(
            row_factory=dict_row
        ) as cursor:

            cursor.execute(
                query,
                parameters
            )

            return cursor.fetchall()


def get_outbox_events():

    return fetch_all("""
        SELECT
            event_id,
            event_type,
            event_version,
            source,
            data,
            occurred_at,
            published_at,
            attempts

        FROM study_plan.event_outbox

        ORDER BY sequence_id
    """)


def get_processed_events():

    return fetch_all("""
        SELECT
            event_id,
            event_type,
            source

        FROM study_plan.processed_events

        ORDER BY event_id
    """)


def get_tasks():

    return fetch_all("""
        SELECT *

        FROM study_plan.study_tasks

        ORDER BY id
    """)


def post_resource(client, path, data):

    response = client.post(
        path,
        json=data
    )

    assert response.status_code == 201, response.text

    return response.json()


def create_task(client, **fields):

    return post_resource(
        client,
        "/tasks",
        {
            "task_type": "practical_work",
            "title": "Практична робота №4",
            **fields
        }
    )


def build_auth_message(user_id):

    event = {
        "event_id": str(uuid4()),
        "event_type": USER_REGISTERED,
        "event_version": "1.0",
        "occurred_at": "2026-12-11T12:00:00Z",
        "source": "auth-service",

        "data": {
            "user_id": str(user_id)
        }
    }

    return event, json.dumps(event).encode("utf-8")


def fail_after_insert(original):

    """Імітація помилки після реального SQL INSERT."""

    def fail(*args, **kwargs):

        original(*args, **kwargs)

        raise RuntimeError("Test transaction failure")

    return fail


# ==========================================================
# 2. ПІДГОТОВКА НАВЧАЛЬНОГО КОНТЕКСТУ
# ==========================================================

@pytest.fixture
def task_context(authenticated_client):

    client = authenticated_client

    plan = post_resource(
        client,
        "/plans",
        {
            "plan_type": "academic",
            "title": "Тестовий навчальний план"
        }
    )

    subject = post_resource(
        client,
        "/subjects",
        {
            "name": "Програмування"
        }
    )

    post_resource(
        client,
        f"/plans/{plan['id']}/subjects",
        {
            "subject_id": subject["id"]
        }
    )

    module = post_resource(
        client,
        "/modules",
        {
            "plan_id": plan["id"],
            "subject_id": subject["id"],
            "title": "Навчальний модуль"
        }
    )

    return {
        "plan_id": plan["id"],
        "subject_id": subject["id"],
        "module_id": module["id"]
    }


# ==========================================================
# 3. СТВОРЕННЯ ЗАВДАННЯ ТА ПОДІЇ
# ==========================================================

def test_task_created_transaction(
    authenticated_client,
    test_user_id
):

    task = create_task(
        authenticated_client,
        task_number=4
    )

    tasks = get_tasks()

    events = get_outbox_events()

    assert len(tasks) == 1

    assert len(events) == 1

    event = events[0]

    assert event["event_type"] == TASK_CREATED

    assert event["event_version"] == 1

    assert event["source"] == "study-plan-service"

    assert event["published_at"] is None

    assert event["attempts"] == 0

    assert event["data"] == {
        "task_id": task["id"],
        "user_id": str(test_user_id),
        "plan_id": None,
        "module_id": None,
        "subject_id": None,
        "task_type": "practical_work",
        "task_number": 4,
        "title": "Практична робота №4"
    }


def test_task_created_effective_context(
    authenticated_client,
    task_context
):

    task = create_task(
        authenticated_client,
        module_id=task_context["module_id"]
    )

    events = get_outbox_events()

    assert len(events) == 1

    data = events[0]["data"]

    assert data["task_id"] == task["id"]

    assert data["plan_id"] == task_context["plan_id"]

    assert data["subject_id"] == task_context["subject_id"]

    assert data["module_id"] == task_context["module_id"]

    assert task["direct_links"]["plan_id"] is None

    assert task["direct_links"]["subject_id"] is None


# ==========================================================
# 4. ОНОВЛЕННЯ ЗАВДАННЯ
# ==========================================================

def test_task_updated_transaction(
    authenticated_client
):

    task = create_task(
        authenticated_client,
        task_number=4
    )

    response = authenticated_client.patch(
        f"/tasks/{task['id']}",
        json={
            "title": "Оновлене завдання",
            "task_number": 5
        }
    )

    assert response.status_code == 200

    events = get_outbox_events()

    assert len(events) == 2

    assert [
        event["event_type"]
        for event in events
    ] == [
        TASK_CREATED,
        TASK_UPDATED
    ]

    updated = events[1]["data"]

    assert updated["task_id"] == task["id"]

    assert updated["title"] == "Оновлене завдання"

    assert updated["task_number"] == 5

    assert get_tasks()[0]["title"] == "Оновлене завдання"


# ==========================================================
# 5. ВИДАЛЕННЯ ЗАВДАННЯ
# ==========================================================

def test_task_deleted_transaction(
    authenticated_client,
    test_user_id
):

    task = create_task(
        authenticated_client
    )

    response = authenticated_client.delete(
        f"/tasks/{task['id']}"
    )

    assert response.status_code == 204

    assert get_tasks() == []

    events = get_outbox_events()

    assert len(events) == 2

    assert events[1]["event_type"] == TASK_DELETED

    assert events[1]["data"] == {
        "task_id": task["id"],
        "user_id": str(test_user_id)
    }


# ==========================================================
# 6. ВИДАЛЕННЯ МОДУЛЯ
# ==========================================================

def test_module_deleted_transaction(
    authenticated_client,
    task_context,
    test_user_id
):

    create_task(
        authenticated_client,
        module_id=task_context["module_id"]
    )

    response = authenticated_client.delete(
        f"/modules/{task_context['module_id']}"
    )

    assert response.status_code == 204

    assert get_tasks() == []

    events = get_outbox_events()

    assert [
        event["event_type"]
        for event in events
    ] == [
        TASK_CREATED,
        MODULE_DELETED
    ]

    assert events[1]["data"] == {
        "module_id": task_context["module_id"],
        "plan_id": task_context["plan_id"],
        "user_id": str(test_user_id)
    }



# ==========================================================
# 7. ВИДАЛЕННЯ НАВЧАЛЬНОГО ПЛАНУ
# ==========================================================

def test_plan_deleted_transaction(
    authenticated_client,
    task_context,
    test_user_id
):

    # Завдання, безпосередньо пов'язане з планом
    create_task(
        authenticated_client,
        plan_id=task_context["plan_id"]
    )

    # Завдання, пов'язане з модулем
    create_task(
        authenticated_client,
        module_id=task_context["module_id"]
    )

    # Додатковий порожній модуль
    empty_module = post_resource(
        authenticated_client,
        "/modules",
        {
            "plan_id": task_context["plan_id"],
            "subject_id": task_context["subject_id"],
            "title": "Порожній навчальний модуль"
        }
    )

    # Видалення навчального плану
    response = authenticated_client.delete(
        f"/plans/{task_context['plan_id']}"
    )

    assert response.status_code == 204

    assert get_tasks() == []

    # Перевірка видалення обох модулів
    for module_id in (
        task_context["module_id"],
        empty_module["id"]
    ):

        response = authenticated_client.get(
            f"/modules/{module_id}"
        )

        assert response.status_code == 404

    # Перевірка послідовності інтеграційних подій
    events = get_outbox_events()

    assert [
        event["event_type"]
        for event in events
    ] == [
        TASK_CREATED,
        TASK_CREATED,
        MODULE_DELETED,
        MODULE_DELETED,
        PLAN_DELETED
    ]

    # Перевірка подій видалення всіх модулів
    module_events = events[2:4]

    assert {
        event["data"]["module_id"]
        for event in module_events
    } == {
        task_context["module_id"],
        empty_module["id"]
    }

    for event in module_events:

        assert event["data"]["plan_id"] == (
            task_context["plan_id"]
        )

        assert event["data"]["user_id"] == (
            str(test_user_id)
        )

    # Подія видалення плану повинна бути останньою
    assert events[-1]["data"] == {
        "plan_id": task_context["plan_id"],
        "user_id": str(test_user_id),
        "resource_id": task_context["plan_id"],
        "resource_type": "study_plan"
    }


# ==========================================================
# 7.1. ВИДАЛЕННЯ ПЛАНУ БЕЗ МОДУЛІВ
# ==========================================================

def test_plan_deleted_without_modules(
    authenticated_client,
    test_user_id
):

    plan = post_resource(
        authenticated_client,
        "/plans",
        {
            "plan_type": "academic",
            "title": "Навчальний план без модулів"
        }
    )

    response = authenticated_client.delete(
        f"/plans/{plan['id']}"
    )

    assert response.status_code == 204

    events = get_outbox_events()

    assert len(events) == 1

    assert events[0]["event_type"] == PLAN_DELETED

    assert events[0]["data"] == {
        "plan_id": plan["id"],
        "user_id": str(test_user_id),
        "resource_id": plan["id"],
        "resource_type": "study_plan"
    }


# ==========================================================
# 7.2. ROLLBACK ПРИ ВИДАЛЕННІ НАВЧАЛЬНОГО ПЛАНУ
# ==========================================================

@pytest.mark.parametrize(
    "event_function",
    [
        "enqueue_module_deleted",
        "enqueue_plan_deleted"
    ]
)
def test_plan_deleted_outbox_rollback(
    authenticated_client,
    task_context,
    test_user_id,
    monkeypatch,
    event_function
):

    task = create_task(
        authenticated_client,
        module_id=task_context["module_id"]
    )

    # Збереження початкового стану
    tasks_before = get_tasks()

    events_before = get_outbox_events()

    structure_before = authenticated_client.get(
        f"/plans/{task_context['plan_id']}/structure"
    )

    assert structure_before.status_code == 200

    # Імітація помилки після запису події в Outbox
    original = getattr(
        plans_service,
        event_function
    )

    monkeypatch.setattr(
        plans_service,
        event_function,
        fail_after_insert(original)
    )

    with pytest.raises(RuntimeError):

        plans_service.delete_plan(
            user_id=test_user_id,
            plan_id=UUID(task_context["plan_id"])
        )

    # План повинен залишитися в базі даних
    response = authenticated_client.get(
        f"/plans/{task_context['plan_id']}/structure"
    )

    assert response.status_code == 200

    assert response.json() == structure_before.json()

    # Модуль повинен залишитися в базі даних
    response = authenticated_client.get(
        f"/modules/{task_context['module_id']}"
    )

    assert response.status_code == 200

    # Завдання повинно залишитися в базі даних
    response = authenticated_client.get(
        f"/tasks/{task['id']}"
    )

    assert response.status_code == 200

    # Видалення ресурсів та запис подій відкочено
    assert get_tasks() == tasks_before

    assert get_outbox_events() == events_before


# ==========================================================
# 8. ВИДАЛЕННЯ ДИСЦИПЛІНИ
# ==========================================================

def test_subject_deleted_transaction(
    authenticated_client,
    task_context
):

    direct_task = create_task(
        authenticated_client,
        subject_id=task_context["subject_id"]
    )

    module_task = create_task(
        authenticated_client,
        module_id=task_context["module_id"]
    )

    unrelated_task = create_task(
        authenticated_client
    )

    response = authenticated_client.delete(
        f"/subjects/{task_context['subject_id']}"
    )

    assert response.status_code == 204

    remaining_tasks = get_tasks()

    assert len(remaining_tasks) == 1

    assert str(remaining_tasks[0]["id"]) == (
        unrelated_task["id"]
    )

    events = get_outbox_events()

    deleted_task_ids = {
        event["data"]["task_id"]

        for event in events

        if event["event_type"] == TASK_DELETED
    }

    assert deleted_task_ids == {
        direct_task["id"],
        module_task["id"]
    }

    module_events = [
        event

        for event in events

        if event["event_type"] == MODULE_DELETED
    ]

    assert len(module_events) == 1

    assert module_events[0]["data"]["module_id"] == (
        task_context["module_id"]
    )


# ==========================================================
# 9. ROLLBACK ПРИ СТВОРЕННІ ЗАВДАННЯ
# ==========================================================

def test_create_task_outbox_rollback(
    test_user_id,
    monkeypatch
):

    original = task_service.enqueue_task_created

    monkeypatch.setattr(
        task_service,
        "enqueue_task_created",
        fail_after_insert(original)
    )

    with pytest.raises(RuntimeError):

        task_service.create_task(
            user_id=test_user_id,
            data=TaskCreate(
                task_type="practical_work",
                title="Завдання для ROLLBACK"
            )
        )

    # Завдання та запис Outbox відкочено
    assert get_tasks() == []

    assert get_outbox_events() == []


# ==========================================================
# 10. ROLLBACK ПРИ ОНОВЛЕННІ ЗАВДАННЯ
# ==========================================================

def test_update_task_outbox_rollback(
    authenticated_client,
    test_user_id,
    monkeypatch
):

    task = create_task(
        authenticated_client
    )

    original = task_service.enqueue_task_updated

    monkeypatch.setattr(
        task_service,
        "enqueue_task_updated",
        fail_after_insert(original)
    )

    with pytest.raises(RuntimeError):

        task_service.update_task(
            user_id=test_user_id,
            task_id=UUID(task["id"]),
            data=TaskUpdate(
                title="Назва після помилки"
            )
        )

    tasks = get_tasks()

    assert len(tasks) == 1

    assert tasks[0]["title"] == task["title"]

    events = get_outbox_events()

    assert len(events) == 1

    assert events[0]["event_type"] == TASK_CREATED


# ==========================================================
# 11. ROLLBACK ПРИ ВИДАЛЕННІ ЗАВДАННЯ
# ==========================================================

def test_delete_task_outbox_rollback(
    authenticated_client,
    test_user_id,
    monkeypatch
):

    task = create_task(
        authenticated_client
    )

    original = task_service.enqueue_task_deleted

    monkeypatch.setattr(
        task_service,
        "enqueue_task_deleted",
        fail_after_insert(original)
    )

    with pytest.raises(RuntimeError):

        task_service.delete_task(
            user_id=test_user_id,
            task_id=UUID(task["id"])
        )

    tasks = get_tasks()

    assert len(tasks) == 1

    assert str(tasks[0]["id"]) == task["id"]

    events = get_outbox_events()

    assert len(events) == 1

    assert events[0]["event_type"] == TASK_CREATED


# ==========================================================
# 12. НЕКОРЕКТНА CRUD-ОПЕРАЦІЯ
# ==========================================================

def test_failed_task_creation_has_no_event(
    authenticated_client
):

    response = authenticated_client.post(
        "/tasks",
        json={
            "task_type": "practical_work",
            "title": "Некоректне завдання",
            "plan_id": str(uuid4())
        }
    )

    assert response.status_code == 404

    assert get_tasks() == []

    assert get_outbox_events() == []


def test_missing_task_deletion_has_no_event(
    authenticated_client
):

    response = authenticated_client.delete(
        f"/tasks/{uuid4()}"
    )

    assert response.status_code == 404

    assert get_outbox_events() == []


# ==========================================================
# 13. ЗАХИСТ ВІД ПОВТОРНОЇ ОБРОБКИ
# ==========================================================

def test_duplicate_event_transaction(
    test_user_id
):

    event, body = build_auth_message(
        test_user_id
    )

    first = process_message(
        body,
        USER_REGISTERED
    )

    second = process_message(
        body,
        USER_REGISTERED
    )

    assert first == "processed"

    assert second == "duplicate"

    records = get_processed_events()

    assert len(records) == 1

    assert records[0]["event_id"] == (
        UUID(event["event_id"])
    )

    assert records[0]["event_type"] == USER_REGISTERED

    assert records[0]["source"] == "auth-service"


# ==========================================================
# 14. ROLLBACK ПРИ ОБРОБЦІ ВХІДНОЇ ПОДІЇ
# ==========================================================

def test_incoming_event_rollback(
    test_user_id,
    monkeypatch
):

    _, body = build_auth_message(
        test_user_id
    )

    original = HANDLERS[USER_REGISTERED]

    def failed_handler(connection, data):

        raise RuntimeError(
            "Test handler failure"
        )

    monkeypatch.setitem(
        HANDLERS,
        USER_REGISTERED,
        failed_handler
    )

    with pytest.raises(RuntimeError):

        process_message(
            body,
            USER_REGISTERED
        )

    # Реєстрацію повідомлення відкочено
    assert get_processed_events() == []

    # Відновлення нормального обробника
    monkeypatch.setitem(
        HANDLERS,
        USER_REGISTERED,
        original
    )

    result = process_message(
        body,
        USER_REGISTERED
    )

    assert result == "processed"

    assert len(get_processed_events()) == 1
