
"""
Автоматизовані тести репозиторіїв вихідних
та оброблених інтеграційних подій.
"""

from unittest.mock import MagicMock
from uuid import UUID, uuid4

from psycopg.types.json import Jsonb

from integration_events import (
    build_event,
    TASK_CREATED,
    USER_REGISTERED
)

from repositories import event_outbox as repository

from repositories import processed_events


# ==========================================================
# 1. ПІДГОТОВКА ТЕСТОВОГО ПІДКЛЮЧЕННЯ
# ==========================================================

def create_connection():

    connection = MagicMock()

    cursor = (
        connection.cursor
        .return_value
        .__enter__
        .return_value
    )

    return connection, cursor


# ==========================================================
# 2. ЗБЕРЕЖЕННЯ ВИХІДНОЇ ПОДІЇ
# ==========================================================

def test_insert_event():

    connection, cursor = create_connection()

    event = build_event(
        TASK_CREATED,
        {
            "task_id": uuid4(),
            "user_id": uuid4(),
            "title": "Практична робота №4"
        }
    )

    repository.insert_event(
        connection,
        event
    )

    query, parameters = cursor.execute.call_args.args

    assert "INSERT INTO study_plan.event_outbox" in query

    assert parameters[0] == UUID(event["event_id"])

    assert parameters[1] == event["event_type"]

    assert parameters[2] == event["event_version"]

    assert parameters[3] == event["source"]

    assert isinstance(parameters[4], Jsonb)

    assert parameters[4].obj == event["data"]

    assert parameters[5] == event["occurred_at"]


def test_insert_event_does_not_commit():

    connection, _ = create_connection()

    event = build_event(TASK_CREATED, {})

    repository.insert_event(
        connection,
        event
    )

    connection.commit.assert_not_called()

    connection.rollback.assert_not_called()


# ==========================================================
# 3. ОТРИМАННЯ НЕОПУБЛІКОВАНОЇ ПОДІЇ
# ==========================================================

def test_get_next_pending_event():

    connection, cursor = create_connection()

    row = {
        "event_id": uuid4(),
        "event_type": TASK_CREATED,
        "ready_for_delivery": True
    }

    cursor.fetchone.return_value = row

    result = repository.get_next_pending_event(
        connection
    )

    assert result == row

    query = cursor.execute.call_args.args[0]

    assert "WHERE published_at IS NULL" in query

    assert "ORDER BY sequence_id" in query

    assert "LIMIT 1" in query

    assert "FOR UPDATE" in query


def test_get_next_pending_event_empty():

    connection, cursor = create_connection()

    cursor.fetchone.return_value = None

    assert repository.get_next_pending_event(
        connection
    ) is None


def test_get_next_pending_event_waiting():

    connection, cursor = create_connection()

    row = {
        "event_id": uuid4(),
        "ready_for_delivery": False
    }

    cursor.fetchone.return_value = row

    result = repository.get_next_pending_event(
        connection
    )

    assert result["ready_for_delivery"] is False


# ==========================================================
# 4. УСПІШНА ПУБЛІКАЦІЯ
# ==========================================================

def test_mark_published():

    connection, cursor = create_connection()

    event_id = uuid4()

    repository.mark_published(
        connection,
        event_id
    )

    query, parameters = cursor.execute.call_args.args

    assert "UPDATE study_plan.event_outbox" in query

    assert "published_at = CURRENT_TIMESTAMP" in query

    assert "last_error = NULL" in query

    assert parameters == (event_id,)

    connection.commit.assert_not_called()


# ==========================================================
# 5. НЕВДАЛА ПУБЛІКАЦІЯ
# ==========================================================

def test_mark_failed():

    connection, cursor = create_connection()

    event_id = uuid4()

    repository.mark_failed(
        connection,
        event_id,
        "ConnectionError",
        retry_delay=5
    )

    query, parameters = cursor.execute.call_args.args

    assert "attempts = attempts + 1" in query

    assert "next_attempt_at" in query

    assert parameters == (
        "ConnectionError",
        5,
        event_id
    )


def test_mark_failed_limits_error_length():

    connection, cursor = create_connection()

    repository.mark_failed(
        connection,
        uuid4(),
        "x" * 2000
    )

    parameters = cursor.execute.call_args.args[1]

    assert len(parameters[0]) == 1000


def test_mark_failed_default_retry_delay():

    connection, cursor = create_connection()

    repository.mark_failed(
        connection,
        uuid4(),
        "RuntimeError"
    )

    parameters = cursor.execute.call_args.args[1]

    assert parameters[1] == 5

    connection.commit.assert_not_called()


# ==========================================================
# 6. СТАТИСТИКА OUTBOX
# ==========================================================

def test_get_outbox_statistics():

    connection, cursor = create_connection()

    expected = {
        "total": 10,
        "pending": 2,
        "published": 8,
        "failed": 1,
        "failed_attempts": 3
    }

    cursor.fetchone.return_value = expected

    result = repository.get_outbox_statistics(
        connection
    )

    assert result == expected

    query = cursor.execute.call_args.args[0]

    assert "COUNT(*) AS total" in query

    assert "AS pending" in query

    assert "AS published" in query

    assert "AS failed" in query

    assert "AS failed_attempts" in query


# ==========================================================
# 7. РЕЄСТРАЦІЯ ВХІДНИХ ПОДІЙ
# ==========================================================

def test_register_new_event():

    connection, cursor = create_connection()

    event_id = uuid4()

    cursor.fetchone.return_value = (event_id,)

    result = processed_events.register_event(
        connection,
        event_id,
        USER_REGISTERED,
        "auth-service"
    )

    assert result is True

    query, parameters = cursor.execute.call_args.args

    assert "INSERT INTO study_plan.processed_events" in query

    assert "ON CONFLICT (event_id) DO NOTHING" in query

    assert "RETURNING event_id" in query

    assert parameters == (
        event_id,
        USER_REGISTERED,
        "auth-service"
    )


def test_register_duplicate_event():

    connection, cursor = create_connection()

    cursor.fetchone.return_value = None

    result = processed_events.register_event(
        connection,
        uuid4(),
        USER_REGISTERED,
        "auth-service"
    )

    assert result is False


def test_register_event_does_not_commit():

    connection, cursor = create_connection()

    cursor.fetchone.return_value = (uuid4(),)

    processed_events.register_event(
        connection,
        uuid4(),
        USER_REGISTERED,
        "auth-service"
    )

    connection.commit.assert_not_called()

    connection.rollback.assert_not_called()
