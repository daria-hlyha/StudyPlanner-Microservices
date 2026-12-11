
"""
Автоматизовані тести фонового обробника
Transactional Outbox.
"""

from datetime import datetime, timezone

from unittest.mock import MagicMock, patch

from uuid import uuid4

import pytest

from integration_events import TASK_CREATED

from outbox_worker import (
    build_outbox_message,
    process_next_event,
    OutboxWorker,
    RETRY_DELAY,
    POLL_INTERVAL
)


# ==========================================================
# 1. ПІДГОТОВКА ТЕСТОВИХ ДАНИХ
# ==========================================================

@pytest.fixture
def row():

    return {
        "event_id": uuid4(),

        "event_type": TASK_CREATED,

        "event_version": 1,

        "occurred_at": datetime(
            2026, 12, 11,
            12, 0,
            tzinfo=timezone.utc
        ),

        "source": "study-plan-service",

        "data": {
            "task_id": str(uuid4()),
            "user_id": str(uuid4()),
            "title": "Практична робота №4"
        },

        "attempts": 0,

        "ready_for_delivery": True
    }


@pytest.fixture
def worker_mock():

    connection = MagicMock()

    with (
        patch(
            "outbox_worker.get_connection"
        ) as database,

        patch(
            "outbox_worker.repository"
        ) as repository,

        patch(
            "outbox_worker.publish_event"
        ) as publisher
    ):

        database.return_value.__enter__.return_value = (
            connection
        )

        yield connection, repository, publisher


# ==========================================================
# 2. ВІДНОВЛЕННЯ ПОВІДОМЛЕННЯ
# ==========================================================

def test_build_outbox_message(row):

    message = build_outbox_message(row)

    assert message == {
        "event_id": str(row["event_id"]),

        "event_type": row["event_type"],

        "event_version": 1,

        "occurred_at": "2026-12-11T12:00:00Z",

        "source": row["source"],

        "data": row["data"]
    }


def test_build_message_preserves_event_id(row):

    first = build_outbox_message(row)

    second = build_outbox_message(row)

    assert first == second

    assert first["event_id"] == str(row["event_id"])


def test_message_excludes_internal_fields(row):

    message = build_outbox_message(row)

    assert "attempts" not in message

    assert "ready_for_delivery" not in message


# ==========================================================
# 3. ОБРОБКА OUTBOX
# ==========================================================

def test_process_empty_outbox(worker_mock):

    _, repository, publisher = worker_mock

    repository.get_next_pending_event.return_value = None

    result = process_next_event()

    assert result == "empty"

    publisher.assert_not_called()

    repository.mark_published.assert_not_called()

    repository.mark_failed.assert_not_called()


def test_process_waiting_event(worker_mock, row):

    _, repository, publisher = worker_mock

    row["ready_for_delivery"] = False

    repository.get_next_pending_event.return_value = row

    result = process_next_event()

    assert result == "waiting"

    publisher.assert_not_called()

    repository.mark_published.assert_not_called()

    repository.mark_failed.assert_not_called()


def test_process_successful_event(worker_mock, row):

    connection, repository, publisher = worker_mock

    repository.get_next_pending_event.return_value = row

    result = process_next_event()

    assert result == "published"

    publisher.assert_called_once_with(
        build_outbox_message(row)
    )

    repository.mark_published.assert_called_once_with(
        connection=connection,
        event_id=row["event_id"]
    )

    repository.mark_failed.assert_not_called()


def test_publication_before_mark_published(worker_mock, row):

    _, repository, publisher = worker_mock

    repository.get_next_pending_event.return_value = row

    order = []

    publisher.side_effect = lambda event: (
        order.append("publish")
    )

    repository.mark_published.side_effect = (
        lambda **kwargs: order.append("mark")
    )

    process_next_event()

    assert order == ["publish", "mark"]


# ==========================================================
# 4. ОБРОБКА ПОМИЛОК
# ==========================================================

def test_publication_failure(worker_mock, row):

    connection, repository, publisher = worker_mock

    repository.get_next_pending_event.return_value = row

    publisher.side_effect = RuntimeError(
        "Private connection information"
    )

    result = process_next_event()

    assert result == "failed"

    repository.mark_failed.assert_called_once_with(
        connection=connection,

        event_id=row["event_id"],

        error="RuntimeError",

        retry_delay=RETRY_DELAY
    )

    repository.mark_published.assert_not_called()


def test_repository_failure(worker_mock):

    _, repository, publisher = worker_mock

    repository.get_next_pending_event.side_effect = (
        RuntimeError("Database unavailable")
    )

    with pytest.raises(RuntimeError):

        process_next_event()

    publisher.assert_not_called()


def test_mark_published_failure(worker_mock, row):

    _, repository, publisher = worker_mock

    repository.get_next_pending_event.return_value = row

    repository.mark_published.side_effect = (
        RuntimeError("Database unavailable")
    )

    with pytest.raises(RuntimeError):

        process_next_event()

    publisher.assert_called_once()

    repository.mark_failed.assert_not_called()


def test_retry_preserves_message(worker_mock, row):

    _, repository, publisher = worker_mock

    repository.get_next_pending_event.return_value = row

    publisher.side_effect = [
        RuntimeError("RabbitMQ unavailable"),
        None
    ]

    first = process_next_event()

    second = process_next_event()

    assert first == "failed"

    assert second == "published"

    calls = publisher.call_args_list

    assert calls[0].args[0] == calls[1].args[0]

    repository.mark_failed.assert_called_once()

    repository.mark_published.assert_called_once()


# ==========================================================
# 5. ЖИТТЄВИЙ ЦИКЛ WORKER
# ==========================================================

def test_worker_initial_state():

    worker = OutboxWorker()

    assert worker.is_running is False


def test_worker_start():

    worker = OutboxWorker()

    worker._thread = MagicMock()

    worker.start()

    worker._thread.start.assert_called_once()


def test_worker_stop():

    worker = OutboxWorker()

    worker._thread = MagicMock()

    worker._thread.is_alive.return_value = False

    worker.stop()

    assert worker._stop.is_set()

    worker._thread.join.assert_called_once()


@pytest.mark.parametrize(
    "result, delay",
    [
        ("empty", POLL_INTERVAL),
        ("waiting", POLL_INTERVAL),
        ("failed", RETRY_DELAY)
    ]
)
def test_worker_wait_interval(result, delay):

    worker = OutboxWorker()

    worker._stop = MagicMock()

    worker._stop.is_set.side_effect = [
        False,
        True
    ]

    with patch(
        "outbox_worker.process_next_event",
        return_value=result
    ):

        worker._run()

    worker._stop.wait.assert_called_once_with(
        delay
    )


def test_worker_processes_next_without_waiting():

    worker = OutboxWorker()

    worker._stop = MagicMock()

    worker._stop.is_set.side_effect = [
        False,
        True
    ]

    with patch(
        "outbox_worker.process_next_event",
        return_value="published"
    ):

        worker._run()

    worker._stop.wait.assert_not_called()


def test_worker_recovers_from_error():

    worker = OutboxWorker()

    worker._stop = MagicMock()

    worker._stop.is_set.side_effect = [
        False,
        True
    ]

    with patch(
        "outbox_worker.process_next_event",
        side_effect=RuntimeError(
            "Database unavailable"
        )
    ):

        worker._run()

    worker._stop.wait.assert_called_once_with(
        RETRY_DELAY
    )
