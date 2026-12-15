
"""
Автоматизовані тести формування предметних
інтеграційних повідомлень Study Plan Service.
"""

from datetime import datetime, timezone

from unittest.mock import MagicMock, patch

from uuid import uuid4

import pytest

from schemas.tasks import TaskResponse

from integration_events import (
    TASK_CREATED,
    TASK_UPDATED,
    TASK_DELETED,
    MODULE_DELETED,
    PLAN_DELETED
)

from services.integration_events import (
    build_task_data,
    enqueue_event,
    enqueue_task_created,
    enqueue_task_updated,
    enqueue_task_deleted,
    enqueue_module_deleted,
    enqueue_plan_deleted
)


# ==========================================================
# 1. ПІДГОТОВКА НАВЧАЛЬНОГО ЗАВДАННЯ
# ==========================================================

@pytest.fixture
def task():

    now = datetime.now(timezone.utc)

    return TaskResponse(
        id=uuid4(),

        user_id=uuid4(),

        plan_id=uuid4(),

        module_id=uuid4(),

        subject_id=uuid4(),

        task_type="practical_work",

        task_number=4,

        title="Практична робота №4",

        description="Реалізація RabbitMQ",

        created_at=now,

        updated_at=now,

        direct_links={
            "plan_id": None,
            "subject_id": None,
            "module_id": None
        }
    )


# ==========================================================
# 2. ФОРМУВАННЯ ПРЕДМЕТНИХ ДАНИХ
# ==========================================================

def test_build_task_data(task):

    result = build_task_data(task)

    assert result == {
        "task_id": task.id,
        "user_id": task.user_id,
        "plan_id": task.plan_id,
        "module_id": task.module_id,
        "subject_id": task.subject_id,
        "task_type": task.task_type,
        "task_number": task.task_number,
        "title": task.title
    }


def test_task_data_uses_effective_context(task):

    result = build_task_data(task)

    assert task.direct_links.plan_id is None

    assert task.direct_links.subject_id is None

    assert result["plan_id"] == task.plan_id

    assert result["subject_id"] == task.subject_id


def test_task_data_nullable_context(task):

    task = task.model_copy(
        update={
            "plan_id": None,
            "module_id": None,
            "subject_id": None,
            "task_number": None
        }
    )

    result = build_task_data(task)

    assert result["plan_id"] is None

    assert result["module_id"] is None

    assert result["subject_id"] is None

    assert result["task_number"] is None


def test_task_data_excludes_unneeded_fields(task):

    result = build_task_data(task)

    assert "description" not in result

    assert "direct_links" not in result

    assert "created_at" not in result

    assert "updated_at" not in result


# ==========================================================
# 3. ЗБЕРЕЖЕННЯ ІНТЕГРАЦІЙНОЇ ПОДІЇ
# ==========================================================

def test_enqueue_event():

    connection = MagicMock()

    user_id = uuid4()

    with patch(
        "services.integration_events.repository.insert_event"
    ) as insert:

        enqueue_event(
            connection,
            TASK_CREATED,
            {"user_id": user_id}
        )

    insert.assert_called_once()

    arguments = insert.call_args.kwargs

    assert arguments["connection"] is connection

    event = arguments["event"]

    assert event["event_type"] == TASK_CREATED

    assert event["data"]["user_id"] == str(user_id)

    connection.commit.assert_not_called()


def test_enqueue_event_propagates_failure():

    connection = MagicMock()

    with patch(
        "services.integration_events.repository.insert_event",
        side_effect=RuntimeError("Database unavailable")
    ):

        with pytest.raises(RuntimeError):

            enqueue_event(
                connection,
                TASK_CREATED,
                {}
            )


# ==========================================================
# 4. ПОДІЇ СТВОРЕННЯ ТА ОНОВЛЕННЯ ЗАВДАННЯ
# ==========================================================

@pytest.mark.parametrize(
    "function,event_type",
    [
        (enqueue_task_created, TASK_CREATED),

        (enqueue_task_updated, TASK_UPDATED)
    ]
)
def test_enqueue_task_events(
    task,
    function,
    event_type
):

    connection = MagicMock()

    with patch(
        "services.integration_events.repository.insert_event"
    ) as insert:

        function(
            connection,
            task
        )

    arguments = insert.call_args.kwargs

    assert arguments["connection"] is connection

    event = arguments["event"]

    assert event["event_type"] == event_type

    assert event["data"] == {
        "task_id": str(task.id),

        "user_id": str(task.user_id),

        "plan_id": str(task.plan_id),

        "module_id": str(task.module_id),

        "subject_id": str(task.subject_id),

        "task_type": task.task_type,

        "task_number": task.task_number,

        "title": task.title
    }


def test_task_update_contains_full_context(task):

    connection = MagicMock()

    updated = task.model_copy(
        update={
            "title": "Оновлена назва завдання"
        }
    )

    with patch(
        "services.integration_events.repository.insert_event"
    ) as insert:

        enqueue_task_updated(
            connection,
            updated
        )

    data = insert.call_args.kwargs["event"]["data"]

    assert data["title"] == updated.title

    assert data["plan_id"] == str(task.plan_id)

    assert data["module_id"] == str(task.module_id)

    assert data["subject_id"] == str(task.subject_id)


# ==========================================================
# 5. ПОДІЯ ВИДАЛЕННЯ ЗАВДАННЯ
# ==========================================================

def test_enqueue_task_deleted():

    connection = MagicMock()

    user_id = uuid4()

    task_id = uuid4()

    with patch(
        "services.integration_events.repository.insert_event"
    ) as insert:

        enqueue_task_deleted(
            connection,
            user_id,
            task_id
        )

    event = insert.call_args.kwargs["event"]

    assert event["event_type"] == TASK_DELETED

    assert event["data"] == {
        "task_id": str(task_id),
        "user_id": str(user_id)
    }


# ==========================================================
# 6. ПОДІЯ ВИДАЛЕННЯ МОДУЛЯ
# ==========================================================

def test_enqueue_module_deleted():

    connection = MagicMock()

    user_id = uuid4()

    plan_id = uuid4()

    module_id = uuid4()

    with patch(
        "services.integration_events.repository.insert_event"
    ) as insert:

        enqueue_module_deleted(
            connection,
            user_id,
            plan_id,
            module_id
        )

    event = insert.call_args.kwargs["event"]

    assert event["event_type"] == MODULE_DELETED

    assert event["data"] == {
        "module_id": str(module_id),
        "plan_id": str(plan_id),
        "user_id": str(user_id)
    }


# ==========================================================
# 7. ПОДІЯ ВИДАЛЕННЯ НАВЧАЛЬНОГО ПЛАНУ
# ==========================================================

def test_enqueue_plan_deleted():

    connection = MagicMock()

    user_id = uuid4()

    plan_id = uuid4()

    with patch(
        "services.integration_events.repository.insert_event"
    ) as insert:

        enqueue_plan_deleted(
            connection,
            user_id,
            plan_id
        )

    event = insert.call_args.kwargs["event"]

    assert event["event_type"] == PLAN_DELETED

    assert event["data"] == {
        "plan_id": str(plan_id),

        "user_id": str(user_id),

        "resource_id": str(plan_id),

        "resource_type": "study_plan"
    }
