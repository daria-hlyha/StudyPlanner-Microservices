import json
import logging
import os
import threading
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict

import pika
from database import SessionLocal
from models import ResourceAccess

logger = logging.getLogger("auth-service.rabbitmq")

EXCHANGE_NAME = os.getenv("RABBITMQ_EXCHANGE", "studyplanner.events")
QUEUE_NAME = os.getenv("RABBITMQ_AUTH_QUEUE", "auth_service.events")
BINDING_KEYS = ["study_plan.plan.deleted"]


def get_rabbitmq_connection():
    credentials = pika.PlainCredentials(
        os.environ["RABBITMQ_USER"],
        os.environ["RABBITMQ_PASSWORD"],
    )

    parameters = pika.ConnectionParameters(
        host=os.getenv("RABBITMQ_HOST", "rabbitmq"),
        port=int(os.getenv("RABBITMQ_PORT", "5672")),
        credentials=credentials,
        connection_attempts=3,
        retry_delay=2,
        socket_timeout=5,
        stack_timeout=10,
        blocked_connection_timeout=10,
        heartbeat=60,
    )

    return pika.BlockingConnection(parameters)


def build_event_envelope(event_type: str, data: Dict[str, Any], version: str = "1.0") -> Dict[str, Any]:
    return {
        "event_id": str(uuid.uuid4()),
        "event_type": event_type,
        "event_version": version,
        "occurred_at": datetime.now(timezone.utc).isoformat(),
        "source": "auth-service",
        "data": data,
    }


def publish_event(event_type: str, data: Dict[str, Any], version: str = "1.0") -> bool:
    """Публікує подію у спільний topic exchange studyplanner.events."""
    envelope = build_event_envelope(event_type=event_type, data=data, version=version)
    connection = None
    try:
        connection = get_rabbitmq_connection()
        channel = connection.channel()
        channel.exchange_declare(
            exchange=EXCHANGE_NAME,
            exchange_type="topic",
            durable=True,
        )
        channel.basic_publish(
            exchange=EXCHANGE_NAME,
            routing_key=event_type,
            body=json.dumps(envelope, default=str).encode("utf-8"),
            properties=pika.BasicProperties(
                delivery_mode=2,  # persistent message
                content_type="application/json",
                message_id=envelope["event_id"],
            ),
        )
        logger.info("Published event %s (event_id=%s)", event_type, envelope["event_id"])
        return True
    except Exception as exc:
        logger.warning("Failed to publish RabbitMQ event %s: %s", event_type, exc)
        return False
    finally:
        if connection is not None and connection.is_open:
            connection.close()


def _handle_plan_deleted(data: Dict[str, Any]) -> None:
    raw_resource_id = data.get("resource_id") or data.get("plan_id")
    if not raw_resource_id:
        logger.warning("Received study_plan.plan.deleted without resource_id/plan_id: %s", data)
        return

    try:
        resource_uuid = uuid.UUID(str(raw_resource_id))
    except ValueError:
        logger.warning("Invalid UUID in study_plan.plan.deleted: %s", raw_resource_id)
        return

    db = SessionLocal()
    try:
        deleted_count = (
            db.query(ResourceAccess)
            .filter(ResourceAccess.resource_id == resource_uuid)
            .delete(synchronize_session=False)
        )
        db.commit()
        logger.info(
            "Cleaned up %d ResourceAccess record(s) for deleted plan %s",
            deleted_count,
            resource_uuid,
        )
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def _on_message(channel, method, properties, body: bytes) -> None:
    try:
        payload = json.loads(body.decode("utf-8"))
        event_type = payload.get("event_type") or method.routing_key
        data = payload.get("data") or {}

        if event_type == "study_plan.plan.deleted":
            _handle_plan_deleted(data)
        else:
            logger.debug("Ignored unhandled event_type: %s", event_type)

        channel.basic_ack(delivery_tag=method.delivery_tag)
    except Exception as exc:
        logger.exception("Error processing RabbitMQ message: %s", exc)
        channel.basic_nack(delivery_tag=method.delivery_tag, requeue=False)


def _consume_loop(stop_event: threading.Event) -> None:
    while not stop_event.is_set():
        connection = None
        try:
            connection = get_rabbitmq_connection()
            channel = connection.channel()
            channel.exchange_declare(
                exchange=EXCHANGE_NAME,
                exchange_type="topic",
                durable=True,
            )
            channel.queue_declare(queue=QUEUE_NAME, durable=True)

            for key in BINDING_KEYS:
                channel.queue_bind(
                    exchange=EXCHANGE_NAME,
                    queue=QUEUE_NAME,
                    routing_key=key,
                )

            channel.basic_qos(prefetch_count=10)
            channel.basic_consume(
                queue=QUEUE_NAME,
                on_message_callback=_on_message,
                auto_ack=False,
            )

            logger.info("RabbitMQ consumer started on queue '%s'", QUEUE_NAME)
            while not stop_event.is_set() and connection.is_open:
                connection.process_data_events(time_limit=1.0)
        except Exception as exc:
            if not stop_event.is_set():
                logger.warning("RabbitMQ consumer disconnected (%s), retrying in 5s...", exc)
                stop_event.wait(5.0)
        finally:
            if connection is not None and connection.is_open:
                try:
                    connection.close()
                except Exception:
                    pass


def start_rabbitmq_consumer() -> tuple[threading.Event, threading.Thread]:
    stop_event = threading.Event()
    thread = threading.Thread(
        target=_consume_loop,
        args=(stop_event,),
        name="auth-rabbitmq-consumer",
        daemon=True,
    )
    thread.start()
    return stop_event, thread