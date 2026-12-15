
"""
Автоматизовані тести обробників вхідних
інтеграційних подій Study Plan Service.
"""

import json

from unittest.mock import MagicMock, patch
from uuid import UUID, uuid4

import pytest

from integration_events import (
    USER_REGISTERED,
    TASK_STATUS_CHANGED,
    TASK_STATUSES
)

from event_handlers import (
    InvalidEvent,
    MAX_MESSAGE_SIZE,
    parse_uuid,
    parse_event,
    validate_event_data,
    handle_user_registered,
    handle_task_status_changed,
    process_message
)


# ==========================================================
# 1. ПІДГОТОВКА ТЕСТОВИХ ПОВІДОМЛЕНЬ
# ==========================================================

@pytest.fixture
def auth_event():

    return {
        "event_id": str(uuid4()),
        "event_type": USER_REGISTERED,
        "event_version": "1.0",
        "occurred_at": "2026-12-11T12:00:00Z",
        "source": "auth-service",

        "data": {
            "user_id": str(uuid4()),
            "username": "test_user",
            "email": "test@example.com",
            "roles": ["owner"]
        }
    }


@pytest.fixture
def progress_event():

    return {
        "event_id": str(uuid4()),
        "event_type": TASK_STATUS_CHANGED,
        "event_version": 1,
        "occurred_at": "2026-12-11T12:00:00Z",
        "source": "progress-service",

        "data": {
            "task_id": str(uuid4()),
            "user_id": str(uuid4()),
            "plan_id": str(uuid4()),
            "module_id": None,
            "old_status": "in_progress",
            "new_status": "completed",
            "completed_at": "2026-12-11T12:00:00Z",
            "module_progress_percent": None,
            "plan_progress_percent": 100
        }
    }


def encode_event(event):

    return json.dumps(
        event,
        ensure_ascii=False
    ).encode("utf-8")


# ==========================================================
# 2. ПЕРЕВІРКА UUID
# ==========================================================

def test_parse_uuid():

    value = uuid4()

    assert parse_uuid(
        str(value),
        "user_id"
    ) == value


@pytest.mark.parametrize(
    "value",
    [None, "", "invalid-uuid", 123]
)
def test_invalid_uuid(value):

    with pytest.raises(InvalidEvent):

        parse_uuid(value, "user_id")


# ==========================================================
# 3. ПЕРЕВІРКА КОРЕКТНИХ ПОВІДОМЛЕНЬ
# ==========================================================

def test_parse_auth_event(auth_event):

    result = parse_event(
        encode_event(auth_event),
        USER_REGISTERED
    )

    assert result["event_id"] == UUID(
        auth_event["event_id"]
    )

    assert result["event_type"] == USER_REGISTERED

    assert result["source"] == "auth-service"

    assert result["event_version"] == "1.0"

    assert result["data"] == auth_event["data"]


def test_parse_auth_integer_version(auth_event):

    auth_event["event_version"] = 1

    result = parse_event(
        encode_event(auth_event),
        USER_REGISTERED
    )

    assert result["event_version"] == 1


def test_parse_progress_event(progress_event):

    result = parse_event(
        encode_event(progress_event),
        TASK_STATUS_CHANGED
    )

    assert result["event_type"] == TASK_STATUS_CHANGED

    assert result["source"] == "progress-service"

    assert result["event_version"] == 1

    assert result["data"] == progress_event["data"]


# ==========================================================
# 4. НЕКОРЕКТНА СТРУКТУРА ПОВІДОМЛЕННЯ
# ==========================================================

@pytest.mark.parametrize(
    "body",
    [
        b"",
        b"not json",
        b"[]",
        b"null",
        b"123",
        b"\xff"
    ]
)
def test_invalid_message_body(body):

    with pytest.raises(InvalidEvent):

        parse_event(
            body,
            USER_REGISTERED
        )


def test_message_size_limit():

    body = b"x" * (MAX_MESSAGE_SIZE + 1)

    with pytest.raises(InvalidEvent):

        parse_event(
            body,
            USER_REGISTERED
        )


@pytest.mark.parametrize(
    "field,value",
    [
        ("event_id", "invalid"),
        ("event_type", "unknown.event"),
        ("event_type", []),
        ("source", "unknown-service"),
        ("event_version", 2),
        ("event_version", True),
        ("event_version", "2.0"),
        ("occurred_at", "invalid-date"),
        ("occurred_at", "2026-12-11T12:00:00"),
        ("occurred_at", None),
        ("data", []),
        ("data", None)
    ]
)
def test_invalid_event_fields(
    auth_event,
    field,
    value
):

    auth_event[field] = value

    with pytest.raises(InvalidEvent):

        parse_event(
            encode_event(auth_event),
            USER_REGISTERED
        )


@pytest.mark.parametrize(
    "field",
    [
        "event_id",
        "event_type",
        "event_version",
        "occurred_at",
        "source",
        "data"
    ]
)
def test_missing_event_fields(
    auth_event,
    field
):

    del auth_event[field]

    with pytest.raises(InvalidEvent):

        parse_event(
            encode_event(auth_event),
            USER_REGISTERED
        )


def test_routing_key_mismatch(auth_event):

    with pytest.raises(InvalidEvent):

        parse_event(
            encode_event(auth_event),
            TASK_STATUS_CHANGED
        )


@pytest.mark.parametrize(
    "version",
    ["1.0", "1", 2, True, 1.0]
)
def test_unsupported_progress_version(
    progress_event,
    version
):

    progress_event["event_version"] = version

    with pytest.raises(InvalidEvent):

        parse_event(
            encode_event(progress_event),
            TASK_STATUS_CHANGED
        )


# ==========================================================
# 5. ПЕРЕВІРКА ПРЕДМЕТНИХ ДАНИХ
# ==========================================================

def test_valid_auth_data(auth_event):

    validate_event_data(auth_event)


def test_valid_progress_data(progress_event):

    validate_event_data(progress_event)


def test_invalid_user_id(auth_event):

    auth_event["data"]["user_id"] = "invalid"

    with pytest.raises(InvalidEvent):

        validate_event_data(auth_event)


def test_missing_user_id(auth_event):

    del auth_event["data"]["user_id"]

    with pytest.raises(InvalidEvent):

        validate_event_data(auth_event)


def test_invalid_task_id(progress_event):

    progress_event["data"]["task_id"] = "invalid"

    with pytest.raises(InvalidEvent):

        validate_event_data(progress_event)


@pytest.mark.parametrize(
    "status",
    TASK_STATUSES
)
def test_supported_task_status(
    progress_event,
    status
):

    progress_event["data"]["new_status"] = status

    validate_event_data(progress_event)


@pytest.mark.parametrize(
    "status",
    [None, "", "unknown", 123, []]
)
def test_invalid_new_status(
    progress_event,
    status
):

    progress_event["data"]["new_status"] = status

    with pytest.raises(InvalidEvent):

        validate_event_data(progress_event)


def test_invalid_old_status(progress_event):

    progress_event["data"]["old_status"] = "unknown"

    with pytest.raises(InvalidEvent):

        validate_event_data(progress_event)


def test_null_old_status(progress_event):

    progress_event["data"]["old_status"] = None

    validate_event_data(progress_event)


# ==========================================================
# 6. ОБРОБНИКИ ПОДІЙ
# ==========================================================

def test_handle_user_registered(auth_event, caplog):

    import logging

    connection = MagicMock()

    with caplog.at_level(logging.INFO):

        handle_user_registered(
            connection,
            auth_event["data"]
        )

    assert "Auth user registered" in caplog.text

    assert auth_event["data"]["user_id"] in caplog.text

    # Email та username не записуються в журнал
    assert auth_event["data"]["email"] not in caplog.text

    assert auth_event["data"]["username"] not in caplog.text


def test_handle_task_status_changed(progress_event):

    connection = MagicMock()

    data = progress_event["data"]

    with patch(
        "event_handlers.tasks_repository.get_task",
        return_value={"id": UUID(data["task_id"])}
    ) as get_task:

        handle_task_status_changed(
            connection,
            data
        )

    get_task.assert_called_once_with(
        connection=connection,
        user_id=UUID(data["user_id"]),
        task_id=UUID(data["task_id"])
    )


def test_status_event_for_missing_task(
    progress_event,
    caplog
):

    import logging

    connection = MagicMock()

    with (
        caplog.at_level(logging.INFO),

        patch(
            "event_handlers.tasks_repository.get_task",
            return_value=None
        )
    ):

        handle_task_status_changed(
            connection,
            progress_event["data"]
        )

    assert "Status event ignored" in caplog.text


# ==========================================================
# 7. ОБРОБКА ПОВІДОМЛЕНЬ У ТРАНЗАКЦІЇ
# ==========================================================

def test_process_auth_message(auth_event):

    connection = MagicMock()

    with (
        patch(
            "event_handlers.get_connection"
        ) as database,

        patch(
            "event_handlers.repository.register_event",
            return_value=True
        ) as register,

        patch.dict(
            "event_handlers.HANDLERS",
            {USER_REGISTERED: MagicMock()}
        ) as handlers
    ):

        database.return_value.__enter__.return_value = (
            connection
        )

        result = process_message(
            encode_event(auth_event),
            USER_REGISTERED
        )

        assert result == "processed"

        register.assert_called_once_with(
            connection=connection,
            event_id=UUID(auth_event["event_id"]),
            event_type=USER_REGISTERED,
            source="auth-service"
        )

        handlers[USER_REGISTERED].assert_called_once_with(
            connection,
            auth_event["data"]
        )


def test_process_progress_message(progress_event):

    connection = MagicMock()

    handler = MagicMock()

    with (
        patch(
            "event_handlers.get_connection"
        ) as database,

        patch(
            "event_handlers.repository.register_event",
            return_value=True
        ),

        patch.dict(
            "event_handlers.HANDLERS",
            {TASK_STATUS_CHANGED: handler}
        )
    ):

        database.return_value.__enter__.return_value = (
            connection
        )

        result = process_message(
            encode_event(progress_event),
            TASK_STATUS_CHANGED
        )

    assert result == "processed"

    handler.assert_called_once_with(
        connection,
        progress_event["data"]
    )


def test_process_duplicate_message(auth_event):

    handler = MagicMock()

    with (
        patch("event_handlers.get_connection"),

        patch(
            "event_handlers.repository.register_event",
            return_value=False
        ),

        patch.dict(
            "event_handlers.HANDLERS",
            {USER_REGISTERED: handler}
        )
    ):

        result = process_message(
            encode_event(auth_event),
            USER_REGISTERED
        )

    assert result == "duplicate"

    handler.assert_not_called()


def test_invalid_message_does_not_connect_database():

    with patch(
        "event_handlers.get_connection"
    ) as database:

        with pytest.raises(InvalidEvent):

            process_message(
                b"not json",
                USER_REGISTERED
            )

    database.assert_not_called()


def test_invalid_data_does_not_connect_database(
    auth_event
):

    auth_event["data"]["user_id"] = "invalid"

    with patch(
        "event_handlers.get_connection"
    ) as database:

        with pytest.raises(InvalidEvent):

            process_message(
                encode_event(auth_event),
                USER_REGISTERED
            )

    database.assert_not_called()


def test_registration_failure(auth_event):

    handler = MagicMock()

    with (
        patch("event_handlers.get_connection"),

        patch(
            "event_handlers.repository.register_event",
            side_effect=RuntimeError("Database unavailable")
        ),

        patch.dict(
            "event_handlers.HANDLERS",
            {USER_REGISTERED: handler}
        )
    ):

        with pytest.raises(RuntimeError):

            process_message(
                encode_event(auth_event),
                USER_REGISTERED
            )

    handler.assert_not_called()


def test_handler_failure(auth_event):

    handler = MagicMock(
        side_effect=RuntimeError("Handler failed")
    )

    with (
        patch(
            "event_handlers.get_connection"
        ) as database,

        patch(
            "event_handlers.repository.register_event",
            return_value=True
        ),

        patch.dict(
            "event_handlers.HANDLERS",
            {USER_REGISTERED: handler}
        )
    ):

        with pytest.raises(RuntimeError):

            process_message(
                encode_event(auth_event),
                USER_REGISTERED
            )

        exit_arguments = (
            database.return_value.__exit__.call_args.args
        )

        assert exit_arguments[0] is RuntimeError
