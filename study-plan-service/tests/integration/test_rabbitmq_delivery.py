
"""
Інтеграційна перевірка реальної доставки
повідомлень через RabbitMQ.

Study Plan Service.
Практична робота № 4.
"""

import json
import time

from datetime import datetime, timezone
from uuid import uuid4

import pika
import pytest

from config import get_settings
from database import get_connection
from rabbitmq import get_rabbitmq_connection

from integration_events import (
    EVENTS_EXCHANGE,
    QUEUE_NAME,
    TASK_CREATED,
    USER_REGISTERED,
    TASK_STATUS_CHANGED,
    declare_exchange
)

from consumer import EventConsumer

from outbox_worker import process_next_event


# ==========================================================
# 1. ПІДГОТОВКА ТЕСТОВОГО RABBITMQ
# ==========================================================

@pytest.fixture
def broker(test_settings):

    settings = get_settings()

    if settings.rabbitmq_host != "study-plan-integration-rabbitmq":

        pytest.skip(
            "Isolated RabbitMQ is required"
        )

    assert settings.rabbitmq_workers_enabled is False

    connection = get_rabbitmq_connection()

    try:

        channel = connection.channel()

        declare_exchange(channel)

        yield channel

    finally:

        if connection.is_open:

            connection.close()


# ==========================================================
# 2. ДОПОМІЖНІ ФУНКЦІЇ
# ==========================================================

def create_task(client):

    response = client.post(
        "/tasks",
        json={
            "task_type": "practical_work",
            "title": "Перевірка RabbitMQ",
            "task_number": 4
        }
    )

    assert response.status_code == 201

    return response.json()


def get_outbox_state():

    with get_connection() as connection:

        return connection.execute("""
            SELECT
                event_id,
                published_at,
                attempts

            FROM study_plan.event_outbox

            ORDER BY sequence_id
        """).fetchall()


def get_processed_count(event_id):

    with get_connection() as connection:

        return connection.execute("""
            SELECT COUNT(*)

            FROM study_plan.processed_events

            WHERE event_id = %s
        """, (event_id,)).fetchone()[0]


def wait_until(condition, timeout=15):

    deadline = time.monotonic() + timeout

    while time.monotonic() < deadline:

        if condition():

            return

        time.sleep(0.2)

    raise AssertionError(
        "Expected RabbitMQ result was not received"
    )


def publish_message(channel, event):

    channel.basic_publish(
        exchange=EVENTS_EXCHANGE,
        routing_key=event["event_type"],

        body=json.dumps(event).encode("utf-8"),

        properties=pika.BasicProperties(
            content_type="application/json",
            delivery_mode=2,
            message_id=event["event_id"]
        ),

        mandatory=True
    )


def build_message(event_type, source, version, data):

    return {
        "event_id": str(uuid4()),
        "event_type": event_type,
        "event_version": version,

        "occurred_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "source": source,

        "data": data
    }


# ==========================================================
# 3. POSTGRESQL -> OUTBOX -> RABBITMQ
# ==========================================================

def test_outbox_delivery(
    broker,
    authenticated_client
):

    queue = broker.queue_declare(
        queue="",
        exclusive=True
    ).method.queue

    try:

        broker.queue_bind(
            exchange=EVENTS_EXCHANGE,
            queue=queue,
            routing_key=TASK_CREATED
        )

        task = create_task(
            authenticated_client
        )

        records = get_outbox_state()

        assert len(records) == 1

        assert records[0][1] is None

        result = process_next_event()

        assert result == "published"

        method, properties, body = broker.basic_get(
            queue=queue,
            auto_ack=False
        )

        assert method is not None

        event = json.loads(body)

        assert event["event_type"] == TASK_CREATED

        assert event["data"]["task_id"] == task["id"]

        assert event["data"]["title"] == task["title"]

        assert properties.delivery_mode == 2

        broker.basic_ack(
            method.delivery_tag
        )

        records = get_outbox_state()

        assert records[0][1] is not None

        print(
            "SUCCESS: PostgreSQL -> Outbox -> RabbitMQ"
        )

    finally:

        broker.queue_delete(queue=queue)


# ==========================================================
# 4. ПОВТОРНА СПРОБА ПУБЛІКАЦІЇ
# ==========================================================

def test_outbox_retry(
    broker,
    authenticated_client
):

    # Перед перевіркою у тестовому exchange
    # не повинно бути інших підписок на TASK_CREATED.

    task = create_task(
        authenticated_client
    )

    # Повідомлення не має доступного отримувача.

    result = process_next_event()

    assert result == "failed"

    records = get_outbox_state()

    assert records[0][1] is None

    assert records[0][2] == 1

    event_id = records[0][0]

    queue = broker.queue_declare(
        queue="",
        exclusive=True
    ).method.queue

    try:

        broker.queue_bind(
            exchange=EVENTS_EXCHANGE,
            queue=queue,
            routing_key=TASK_CREATED
        )

        # Робимо подію доступною для повторної спроби.

        with get_connection() as connection:

            connection.execute("""
                UPDATE study_plan.event_outbox

                SET next_attempt_at = CURRENT_TIMESTAMP

                WHERE event_id = %s
            """, (event_id,))

        result = process_next_event()

        assert result == "published"

        method, properties, body = broker.basic_get(
            queue=queue,
            auto_ack=False
        )

        assert method is not None

        event = json.loads(body)

        assert event["event_id"] == str(event_id)

        assert event["data"]["task_id"] == task["id"]

        broker.basic_ack(
            method.delivery_tag
        )

        records = get_outbox_state()

        assert records[0][1] is not None

        assert records[0][2] == 1

        print(
            "SUCCESS: Failed publication recovered"
        )

    finally:

        broker.queue_delete(queue=queue)


# ==========================================================
# 5. ПРИЙМАННЯ ПОВІДОМЛЕНЬ CONSUMER
# ==========================================================

def test_consumer_delivery(
    broker,
    authenticated_client,
    test_user_id
):

    worker = EventConsumer()

    worker.start()

    try:

        wait_until(
            lambda: worker.get_state()["connected"]
        )

        broker.confirm_delivery()

        # Подія реєстрації користувача Auth Service.

        auth_event = build_message(
            event_type=USER_REGISTERED,
            source="auth-service",
            version="1.0",
            data={
                "user_id": str(test_user_id)
            }
        )

        publish_message(
            broker,
            auth_event
        )

        wait_until(
            lambda: worker.get_state()["processed"] >= 1
        )

        assert get_processed_count(
            auth_event["event_id"]
        ) == 1

        # Повторна доставка того самого повідомлення.

        publish_message(
            broker,
            auth_event
        )

        wait_until(
            lambda: worker.get_state()["duplicates"] >= 1
        )

        assert get_processed_count(
            auth_event["event_id"]
        ) == 1

        # Подія зміни статусу Progress Service.

        task = create_task(
            authenticated_client
        )

        progress_event = build_message(
            event_type=TASK_STATUS_CHANGED,
            source="progress-service",
            version=1,
            data={
                "task_id": task["id"],
                "user_id": str(test_user_id),
                "old_status": "not_started",
                "new_status": "completed"
            }
        )

        publish_message(
            broker,
            progress_event
        )

        wait_until(
            lambda: worker.get_state()["processed"] >= 2
        )

        assert get_processed_count(
            progress_event["event_id"]
        ) == 1

        # Некоректне повідомлення.

        broker.basic_publish(
            exchange=EVENTS_EXCHANGE,
            routing_key=USER_REGISTERED,
            body=b"invalid-json",
            mandatory=True
        )

        wait_until(
            lambda: worker.get_state()["rejected"] >= 1
        )

        state = worker.get_state()

        assert state["processed"] == 2

        assert state["duplicates"] == 1

        assert state["rejected"] == 1

        print(
            "SUCCESS: Consumer delivery verified"
        )

        print(
            json.dumps(state, indent=2)
        )

    finally:

        worker.stop()

        broker.queue_delete(
            queue=QUEUE_NAME
        )
