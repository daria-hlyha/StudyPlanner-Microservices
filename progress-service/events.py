import json
import logging
from datetime import datetime, timezone
from uuid import uuid4

import pika

from rabbitmq import get_rabbitmq_connection


logger = logging.getLogger("progress-service")

# Обмінник (exchange) подій сервісу відстеження прогресу.
# Тип fanout: кожен сервіс, якому потрібні ці події, підключає до нього власну чергу.
# Без підключених черг повідомлення не накопичуються.
PROGRESS_EVENTS_EXCHANGE = "progress_events"
EVENT_VERSION = 1
SOURCE = "progress-service"


def to_json(value):
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    return str(value)


# Подія task_status_changed у погодженому форматі повідомлень StudyPlanner.
# Помилка брокера не скасовує зміну статусу, а лише записується в журнал.
# Повноцінна міжсервісна взаємодія через RabbitMQ належить до ПЗ № 4.
def publish_status_changed(task: dict, old_status: str | None,
                           module_progress: float | None, plan_progress: float | None) -> bool:
    event = {
        "event_id": str(uuid4()),
        "event_type": "task_status_changed",
        "event_version": EVENT_VERSION,
        "occurred_at": to_json(datetime.now(timezone.utc)),
        "source": SOURCE,
        "data": {
            "task_id": to_json(task["task_id"]),
            "user_id": to_json(task["user_id"]),
            "plan_id": to_json(task["plan_id"]),
            "module_id": to_json(task["module_id"]),
            "old_status": old_status,
            "new_status": task["status"],
            "completed_at": to_json(task["completed_at"]),
            "module_progress_percent": module_progress,
            "plan_progress_percent": plan_progress,
        },
    }

    connection = None
    try:
        connection = get_rabbitmq_connection()
        channel = connection.channel()
        channel.exchange_declare(
            exchange=PROGRESS_EVENTS_EXCHANGE,
            exchange_type="fanout",
            durable=True,
        )
        channel.basic_publish(
            exchange=PROGRESS_EVENTS_EXCHANGE,
            routing_key="",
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
        logger.warning("Event was not published: %s", error)
        return False
    finally:
        if connection is not None and connection.is_open:
            connection.close()
