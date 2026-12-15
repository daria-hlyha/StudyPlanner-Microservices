
"""
Автоматизовані тести Publisher Study Plan Service.

Тести використовують імітацію RabbitMQ
без підключення до реального брокера.
"""

import json

from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest

from integration_events import (
    EVENTS_EXCHANGE,
    TASK_CREATED,
    TASK_UPDATED,
    TASK_DELETED,
    MODULE_DELETED,
    PLAN_DELETED,
    build_event
)

from publisher import publish_event


# ==========================================================
# 1. ПІДГОТОВКА ТЕСТОВИХ ДАНИХ
# ==========================================================

@pytest.fixture
def rabbitmq_mock():

    connection = MagicMock()

    connection.is_open = True

    channel = connection.channel.return_value

    with patch(
        "publisher.get_rabbitmq_connection",
        return_value=connection
    ) as connect:

        yield connection, channel, connect


@pytest.fixture
def event():

    return build_event(
        TASK_CREATED,
        {
            "task_id": uuid4(),
            "user_id": uuid4(),
            "plan_id": None,
            "module_id": None,
            "subject_id": None,
            "task_type": "practical_work",
            "task_number": 4,
            "title": "Практична робота №4"
        }
    )


# ==========================================================
# 2. УСПІШНА ПУБЛІКАЦІЯ
# ==========================================================

def test_publish_event(
    rabbitmq_mock,
    event
):

    connection, channel, connect = rabbitmq_mock

    publish_event(event)

    connect.assert_called_once()

    connection.channel.assert_called_once()

    channel.exchange_declare.assert_called_once_with(
        exchange=EVENTS_EXCHANGE,
        exchange_type="topic",
        durable=True
    )

    channel.confirm_delivery.assert_called_once()

    channel.basic_publish.assert_called_once()

    connection.close.assert_called_once()


def test_publish_event_body(
    rabbitmq_mock,
    event
):

    _, channel, _ = rabbitmq_mock

    publish_event(event)

    arguments = (
        channel.basic_publish.call_args.kwargs
    )

    body = json.loads(
        arguments["body"].decode("utf-8")
    )

    assert body == event

    assert body["data"]["title"] == (
        "Практична робота №4"
    )

    assert body["data"]["task_number"] == 4

    assert body["data"]["plan_id"] is None


def test_publish_event_properties(
    rabbitmq_mock,
    event
):

    _, channel, _ = rabbitmq_mock

    publish_event(event)

    arguments = (
        channel.basic_publish.call_args.kwargs
    )

    properties = arguments["properties"]

    assert arguments["exchange"] == EVENTS_EXCHANGE

    assert arguments["mandatory"] is True

    assert properties.delivery_mode == 2

    assert properties.content_type == "application/json"

    assert properties.content_encoding == "utf-8"

    assert properties.message_id == event["event_id"]

    assert properties.type == event["event_type"]


def test_confirmation_enabled_before_publish(
    rabbitmq_mock,
    event
):

    _, channel, _ = rabbitmq_mock

    publish_event(event)

    methods = [
        call[0]
        for call in channel.method_calls
    ]

    assert methods.index(
        "confirm_delivery"
    ) < methods.index(
        "basic_publish"
    )


# ==========================================================
# 3. ПЕРЕВІРКА КЛЮЧІВ МАРШРУТИЗАЦІЇ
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
def test_publish_routing_key(
    rabbitmq_mock,
    event_type
):

    _, channel, _ = rabbitmq_mock

    message = build_event(
        event_type,
        {}
    )

    publish_event(message)

    arguments = (
        channel.basic_publish.call_args.kwargs
    )

    assert arguments["routing_key"] == event_type


# ==========================================================
# 4. ПОВТОРНА ПУБЛІКАЦІЯ
# ==========================================================

def test_repeated_publish_preserves_event_id(
    rabbitmq_mock,
    event
):

    _, channel, _ = rabbitmq_mock

    publish_event(event)

    publish_event(event)

    calls = (
        channel.basic_publish.call_args_list
    )

    assert len(calls) == 2

    first = calls[0].kwargs

    second = calls[1].kwargs

    assert first["body"] == second["body"]

    assert (
        first["properties"].message_id
        == second["properties"].message_id
        == event["event_id"]
    )


# ==========================================================
# 5. ОБРОБКА ПОМИЛОК
# ==========================================================

def test_connection_failure(event):

    with patch(
        "publisher.get_rabbitmq_connection",
        side_effect=RuntimeError(
            "Connection unavailable"
        )
    ):

        with pytest.raises(RuntimeError):

            publish_event(event)


def test_channel_failure(
    rabbitmq_mock,
    event
):

    connection, _, _ = rabbitmq_mock

    connection.channel.side_effect = RuntimeError(
        "Channel unavailable"
    )

    with pytest.raises(RuntimeError):

        publish_event(event)

    connection.close.assert_called_once()


def test_exchange_declaration_failure(
    rabbitmq_mock,
    event
):

    connection, channel, _ = rabbitmq_mock

    channel.exchange_declare.side_effect = RuntimeError(
        "Exchange unavailable"
    )

    with pytest.raises(RuntimeError):

        publish_event(event)

    channel.basic_publish.assert_not_called()

    connection.close.assert_called_once()


def test_confirmation_failure(
    rabbitmq_mock,
    event
):

    connection, channel, _ = rabbitmq_mock

    channel.confirm_delivery.side_effect = RuntimeError(
        "Confirmation unavailable"
    )

    with pytest.raises(RuntimeError):

        publish_event(event)

    channel.basic_publish.assert_not_called()

    connection.close.assert_called_once()


def test_publication_failure(
    rabbitmq_mock,
    event
):

    connection, channel, _ = rabbitmq_mock

    channel.basic_publish.side_effect = RuntimeError(
        "Publication failed"
    )

    with pytest.raises(RuntimeError):

        publish_event(event)

    connection.close.assert_called_once()


def test_closed_connection(
    rabbitmq_mock,
    event
):

    connection, _, _ = rabbitmq_mock

    connection.is_open = False

    publish_event(event)

    connection.close.assert_not_called()


def test_connection_close_failure(
    rabbitmq_mock,
    event
):

    connection, channel, _ = rabbitmq_mock

    connection.close.side_effect = RuntimeError(
        "Close failed"
    )

    publish_event(event)

    channel.basic_publish.assert_called_once()

    connection.close.assert_called_once()


def test_invalid_json_number(
    rabbitmq_mock,
    event
):

    connection, channel, _ = rabbitmq_mock

    event["data"]["invalid_number"] = float("nan")

    with pytest.raises(ValueError):

        publish_event(event)

    channel.basic_publish.assert_not_called()

    connection.close.assert_called_once()
