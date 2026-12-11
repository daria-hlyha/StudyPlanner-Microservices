import json
import logging
from datetime import datetime, timezone
from uuid import uuid4

import pika

from rabbitmq import get_rabbitmq_connection


logger = logging.getLogger("progress-service")

# Спільний обмінник подій StudyPlanner (погоджено командою для ПЗ № 4):
# тип topic, durable, routing key дорівнює назві події (event_type).
EVENTS_EXCHANGE = "studyplanner.events"
EVENTS_EXCHANGE_TYPE = "topic"

EVENT_VERSION = 1
SOURCE = "progress-service"

# Подія, яку публікує Progress Service
TASK_STATUS_CHANGED = "progress.task.status_changed"


def to_json(value):
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    return str(value)


def declare_exchange(channel) -> None:
    channel.exchange_declare(
        exchange=EVENTS_EXCHANGE,
        exchange_type=EVENTS_EXCHANGE_TYPE,
        durable=True,
    )


# Спільна обгортка повідомлень StudyPlanner
def build_event(event_type: str, data: dict) -> dict:
    return {
        "event_id": str(uuid4()),
        "event_type": event_type,
        "event_version": EVENT_VERSION,
        "occurred_at": to_json(datetime.now(timezone.utc)),
        "source": SOURCE,
        "data": data,
    }


def publish_event(event: dict) -> bool:
    connection = None
    try:
        connection = get_rabbitmq_connection()
        channel = connection.channel()
        declare_exchange(channel)
        channel.basic_publish(
            exchange=EVENTS_EXCHANGE,
            routing_key=event["event_type"],
            body=json.dumps(event, ensure_ascii=False).encode("utf-8"),
            properties=pika.BasicProperties(
                content_type="application/json",
                delivery_mode=2,
                message_id=event["event_id"],
                type=event["event_type"],
            ),
        )
        return True
    except Exception as error:
        # Помилка брокера не скасовує зміну статусу, а лише записується в журнал
        logger.warning("Event %s was not published: %s", event["event_type"], error)
        return False
    finally:
        if connection is not None and connection.is_open:
            connection.close()


# Подія progress.task.status_changed після зміни статусу завдання
def publish_status_changed(task: dict, old_status: str | None,
                           module_progress: float | None, plan_progress: float | None) -> bool:
    return publish_event(build_event(TASK_STATUS_CHANGED, {
        "task_id": to_json(task["task_id"]),
        "user_id": to_json(task["user_id"]),
        "plan_id": to_json(task["plan_id"]),
        "module_id": to_json(task["module_id"]),
        "old_status": old_status,
        "new_status": task["status"],
        "completed_at": to_json(task["completed_at"]),
        "module_progress_percent": module_progress,
        "plan_progress_percent": plan_progress,
    }))
