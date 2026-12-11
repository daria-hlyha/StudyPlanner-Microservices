
"""
Автоматизовані тести Consumer RabbitMQ
Study Plan Service.
"""

from unittest.mock import MagicMock, patch, call

import pytest

from consumer import (
    EventConsumer,
    setup_queue
)

from event_handlers import InvalidEvent

from integration_events import (
    EVENTS_EXCHANGE,
    QUEUE_NAME,
    USER_REGISTERED,
    TASK_STATUS_CHANGED
)


# ==========================================================
# 1. ПІДГОТОВКА ТЕСТОВИХ ДАНИХ
# ==========================================================

@pytest.fixture
def consumer():

    return EventConsumer()


@pytest.fixture
def channel():

    return MagicMock()


@pytest.fixture
def method():

    return MagicMock(
        routing_key=USER_REGISTERED,
        delivery_tag=1
    )


# ==========================================================
# 2. СТВОРЕННЯ ЧЕРГИ
# ==========================================================

def test_setup_queue(channel):

    setup_queue(channel)

    channel.exchange_declare.assert_called_once_with(
        exchange=EVENTS_EXCHANGE,
        exchange_type="topic",
        durable=True
    )

    channel.queue_declare.assert_called_once_with(
        queue=QUEUE_NAME,
        durable=True
    )


def test_queue_bindings(channel):

    setup_queue(channel)

    assert channel.queue_bind.call_args_list == [
        call(
            queue=QUEUE_NAME,
            exchange=EVENTS_EXCHANGE,
            routing_key=USER_REGISTERED
        ),

        call(
            queue=QUEUE_NAME,
            exchange=EVENTS_EXCHANGE,
            routing_key=TASK_STATUS_CHANGED
        )
    ]


# ==========================================================
# 3. ПОЧАТКОВИЙ СТАН
# ==========================================================

def test_initial_state(consumer):

    assert consumer.get_state() == {
        "connected": False,
        "processed": 0,
        "duplicates": 0,
        "rejected": 0,
        "last_error": None
    }


def test_get_state_returns_copy(consumer):

    state = consumer.get_state()

    state["processed"] = 100

    assert consumer.get_state()["processed"] == 0


def test_consumer_initially_not_running(consumer):

    assert consumer.is_running is False


# ==========================================================
# 4. УСПІШНА ОБРОБКА
# ==========================================================

def test_processed_message(
    consumer,
    channel,
    method
):

    with patch(
        "consumer.process_message",
        return_value="processed"
    ) as process:

        consumer.on_message(
            channel,
            method,
            None,
            b"test-message"
        )

    process.assert_called_once_with(
        body=b"test-message",
        routing_key=USER_REGISTERED
    )

    channel.basic_ack.assert_called_once_with(
        delivery_tag=1
    )

    channel.basic_nack.assert_not_called()

    assert consumer.get_state()["processed"] == 1


def test_duplicate_message(
    consumer,
    channel,
    method
):

    with patch(
        "consumer.process_message",
        return_value="duplicate"
    ):

        consumer.on_message(
            channel,
            method,
            None,
            b"duplicate-message"
        )

    channel.basic_ack.assert_called_once_with(
        delivery_tag=1
    )

    channel.basic_nack.assert_not_called()

    state = consumer.get_state()

    assert state["duplicates"] == 1

    assert state["processed"] == 0


# ==========================================================
# 5. НЕКОРЕКТНІ ПОВІДОМЛЕННЯ
# ==========================================================

def test_invalid_message(
    consumer,
    channel,
    method
):

    with patch(
        "consumer.process_message",
        side_effect=InvalidEvent(
            "Invalid event"
        )
    ):

        consumer.on_message(
            channel,
            method,
            None,
            b"invalid-message"
        )

    channel.basic_nack.assert_called_once_with(
        delivery_tag=1,
        requeue=False
    )

    channel.basic_ack.assert_not_called()

    assert consumer.get_state()["rejected"] == 1


def test_invalid_json(
    consumer,
    channel,
    method
):

    consumer.on_message(
        channel,
        method,
        None,
        b"not json"
    )

    channel.basic_nack.assert_called_once_with(
        delivery_tag=1,
        requeue=False
    )

    assert consumer.get_state()["rejected"] == 1


# ==========================================================
# 6. ТИМЧАСОВІ ПОМИЛКИ
# ==========================================================

def test_temporary_processing_failure(
    consumer,
    channel,
    method
):

    with patch(
        "consumer.process_message",
        side_effect=RuntimeError(
            "Database unavailable"
        )
    ):

        with pytest.raises(RuntimeError):

            consumer.on_message(
                channel,
                method,
                None,
                b"valid-message"
            )

    channel.basic_nack.assert_called_once_with(
        delivery_tag=1,
        requeue=True
    )

    channel.basic_ack.assert_not_called()

    state = consumer.get_state()

    assert state["last_error"] == "RuntimeError"

    assert state["processed"] == 0

    assert state["rejected"] == 0


def test_success_clears_previous_error(
    consumer,
    channel,
    method
):

    consumer._set_state(
        last_error="RuntimeError"
    )

    with patch(
        "consumer.process_message",
        return_value="processed"
    ):

        consumer.on_message(
            channel,
            method,
            None,
            b"valid-message"
        )

    assert consumer.get_state()["last_error"] is None


# ==========================================================
# 7. ПОРЯДОК ПІДТВЕРДЖЕННЯ
# ==========================================================

def test_ack_after_processing(
    consumer,
    channel,
    method
):

    order = []

    def process(**kwargs):

        order.append("processed")

        return "processed"

    channel.basic_ack.side_effect = (
        lambda **kwargs: order.append("ack")
    )

    with patch(
        "consumer.process_message",
        side_effect=process
    ):

        consumer.on_message(
            channel,
            method,
            None,
            b"valid-message"
        )

    assert order == ["processed", "ack"]


# ==========================================================
# 8. ЛІЧИЛЬНИКИ
# ==========================================================

def test_multiple_messages(
    consumer,
    channel,
    method
):

    with patch(
        "consumer.process_message",
        side_effect=[
            "processed",
            "processed",
            "duplicate",
            InvalidEvent("Invalid event")
        ]
    ):

        for _ in range(4):

            consumer.on_message(
                channel,
                method,
                None,
                b"message"
            )

    state = consumer.get_state()

    assert state["processed"] == 2

    assert state["duplicates"] == 1

    assert state["rejected"] == 1

    assert channel.basic_ack.call_count == 3

    assert channel.basic_nack.call_count == 1


# ==========================================================
# 9. ЖИТТЄВИЙ ЦИКЛ CONSUMER
# ==========================================================

def test_consumer_start(consumer):

    consumer._thread = MagicMock()

    consumer.start()

    consumer._thread.start.assert_called_once()


def test_consumer_stop(consumer):

    consumer._thread = MagicMock()

    consumer._thread.is_alive.return_value = False

    consumer.stop()

    assert consumer._stop.is_set()

    consumer._thread.join.assert_called_once()


def test_consumer_running(consumer):

    consumer._thread = MagicMock()

    consumer._thread.is_alive.return_value = True

    assert consumer.is_running is True


def test_consumer_stopping(consumer):

    consumer._thread = MagicMock()

    consumer._thread.is_alive.return_value = True

    consumer._stop.set()

    assert consumer.is_running is False
