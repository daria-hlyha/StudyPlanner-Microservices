
"""
Автоматизовані тести формування інтеграційних
повідомлень Study Plan Service.
"""

from datetime import datetime, timezone, timedelta
from uuid import UUID, uuid4
from unittest.mock import MagicMock

import pytest

from integration_events import (
    EVENTS_EXCHANGE,
    EVENTS_EXCHANGE_TYPE,
    EVENT_VERSION,
    SOURCE,
    TASK_CREATED,
    TASK_UPDATED,
    TASK_DELETED,
    MODULE_DELETED,
    PLAN_DELETED,
    OUTGOING_EVENT_TYPES,
    INCOMING_EVENT_TYPES,
    USER_REGISTERED,
    TASK_STATUS_CHANGED,
    to_json,
    build_event,
    declare_exchange
)


# ==========================================================
# 1. ПЕРЕВІРКА КОНСТАНТ
# ==========================================================

def test_event_exchange():

    assert EVENTS_EXCHANGE == "studyplanner.events"

    assert EVENTS_EXCHANGE_TYPE == "topic"


def test_event_version():

    assert EVENT_VERSION == 1

    assert type(EVENT_VERSION) is int


def test_event_source():

    assert SOURCE == "study-plan-service"


def test_outgoing_event_types():

    assert set(OUTGOING_EVENT_TYPES) == {
        "study_plan.task.created",
        "study_plan.task.updated",
        "study_plan.task.deleted",
        "study_plan.module.deleted",
        "study_plan.plan.deleted"
    }


def test_incoming_event_types():

    assert set(INCOMING_EVENT_TYPES) == {
        USER_REGISTERED,
        TASK_STATUS_CHANGED
    }


# ==========================================================
# 2. ПЕРЕТВОРЕННЯ ДАНИХ
# ==========================================================

def test_to_json_uuid():

    value = uuid4()

    assert to_json(value) == str(value)


def test_to_json_datetime_utc():

    value = datetime(
        2026, 12, 11,
        12, 0,
        tzinfo=timezone.utc
    )

    assert to_json(value) == (
        "2026-12-11T12:00:00Z"
    )


def test_to_json_datetime_conversion():

    value = datetime(
        2026, 12, 11,
        14, 0,
        tzinfo=timezone(timedelta(hours=2))
    )

    assert to_json(value) == (
        "2026-12-11T12:00:00Z"
    )


def test_to_json_naive_datetime():

    with pytest.raises(ValueError):

        to_json(
            datetime(2026, 12, 11)
        )


@pytest.mark.parametrize(
    "value",
    [
        None,
        True,
        False,
        10,
        12.5,
        "Навчальне завдання"
    ]
)
def test_to_json_simple_values(value):

    result = to_json(value)

    assert result == value

    assert type(result) is type(value)


def test_to_json_nested_data():

    task_id = uuid4()

    value = {
        "task_id": task_id,
        "items": [
            task_id,
            None,
            5
        ]
    }

    assert to_json(value) == {
        "task_id": str(task_id),
        "items": [
            str(task_id),
            None,
            5
        ]
    }


def test_to_json_tuple():

    value = uuid4()

    assert to_json((value, None)) == [
        str(value),
        None
    ]


def test_to_json_unsupported_type():

    with pytest.raises(TypeError):

        to_json(object())


# ==========================================================
# 3. ФОРМУВАННЯ ПОВІДОМЛЕНЬ
# ==========================================================

@pytest.mark.parametrize(
    "event_type",
    [
        TASK_CREATED,
        TASK_UPDATED,
        TASK_DELETED,
        MODULE_DELETED,
        PLAN_DELETED
    ]
)
def test_build_event(event_type):

    user_id = uuid4()

    event = build_event(
        event_type,
        {
            "user_id": user_id,
            "title": "Практична робота №4"
        }
    )

    assert set(event) == {
        "event_id",
        "event_type",
        "event_version",
        "occurred_at",
        "source",
        "data"
    }

    # Перевірка UUID
    assert UUID(event["event_id"]).version == 4

    assert event["event_type"] == event_type

    assert event["event_version"] == 1

    assert event["source"] == SOURCE

    assert event["data"] == {
        "user_id": str(user_id),
        "title": "Практична робота №4"
    }

    # Перевірка часу UTC
    assert event["occurred_at"].endswith("Z")

    occurred_at = datetime.fromisoformat(
        event["occurred_at"]
    )

    assert occurred_at.utcoffset() == timedelta(0)


def test_event_ids_are_unique():

    first = build_event(
        TASK_CREATED,
        {}
    )

    second = build_event(
        TASK_CREATED,
        {}
    )

    assert first["event_id"] != second["event_id"]


def test_build_event_unknown_type():

    with pytest.raises(ValueError):

        build_event(
            "unknown.event",
            {}
        )


def test_build_event_incoming_type():

    with pytest.raises(ValueError):

        build_event(
            USER_REGISTERED,
            {}
        )


def test_build_event_invalid_data():

    with pytest.raises(TypeError):

        build_event(
            TASK_CREATED,
            []
        )


def test_build_event_preserves_input_data():

    user_id = uuid4()

    data = {
        "user_id": user_id,
        "plan_id": None
    }

    event = build_event(
        TASK_CREATED,
        data
    )

    assert data["user_id"] == user_id

    assert event["data"]["user_id"] == str(user_id)

    assert event["data"]["plan_id"] is None


# ==========================================================
# 4. СТВОРЕННЯ EXCHANGE
# ==========================================================

def test_declare_exchange():

    channel = MagicMock()

    declare_exchange(channel)

    channel.exchange_declare.assert_called_once_with(
        exchange="studyplanner.events",
        exchange_type="topic",
        durable=True
    )
