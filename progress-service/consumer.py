import json
import logging
import threading
import time
from uuid import UUID

from psycopg import errors as pg_errors

from database import get_connection
from events import EVENTS_EXCHANGE, declare_exchange
from rabbitmq import get_rabbitmq_connection


logger = logging.getLogger("progress-service")

# Отримання подій Study Plan Service через RabbitMQ (ПЗ № 4).
# Власна стійка черга Progress Service підключена до спільного обмінника
# studyplanner.events за ключами маршрутизації, що дорівнюють назвам подій.
QUEUE_NAME = "progress-service.events"

TASK_CREATED = "study_plan.task.created"
TASK_UPDATED = "study_plan.task.updated"
TASK_DELETED = "study_plan.task.deleted"
MODULE_DELETED = "study_plan.module.deleted"
PLAN_DELETED = "study_plan.plan.deleted"

ROUTING_KEYS = (TASK_CREATED, TASK_UPDATED, TASK_DELETED, MODULE_DELETED, PLAN_DELETED)

SUPPORTED_VERSION = 1
RECONNECT_DELAY = 5

# Стан споживача для службового маршруту /consumer-check
state = {"connected": False, "processed": 0, "duplicates": 0, "rejected": 0, "last_error": None}


class InvalidEvent(Exception):
    """Повідомлення має неправильний формат і не може бути оброблене."""


# ---------- Перевірка даних події ----------

def parse_uuid(value, field: str) -> UUID:
    try:
        return UUID(str(value))
    except (TypeError, ValueError):
        raise InvalidEvent(f"{field} must be UUID") from None


def required_uuid(data: dict, *names: str) -> UUID:
    for name in names:
        if data.get(name) is not None:
            return parse_uuid(data[name], name)
    raise InvalidEvent(f"{names[0]} is required")


def optional_uuid(data: dict, name: str) -> UUID | None:
    value = data.get(name)
    return None if value is None else parse_uuid(value, name)


def parse_envelope(body: bytes) -> dict:
    try:
        event = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise InvalidEvent("body is not JSON") from None

    if not isinstance(event, dict) or not isinstance(event.get("data"), dict):
        raise InvalidEvent("event must contain object data")
    if not isinstance(event.get("event_type"), str):
        raise InvalidEvent("event_type is required")

    event["event_id"] = required_uuid(event, "event_id")
    return event


def task_fields(data: dict) -> dict:
    title = data.get("title")
    if not isinstance(title, str) or not 1 <= len(title.strip()) <= 255:
        raise InvalidEvent("title must be a non-empty string up to 255 characters")

    task_type = data.get("task_type")
    if task_type is not None and (not isinstance(task_type, str) or len(task_type) > 50):
        raise InvalidEvent("task_type must be a string up to 50 characters")

    task_number = data.get("task_number")
    if task_number is not None and (type(task_number) is not int or task_number <= 0):
        raise InvalidEvent("task_number must be a positive integer")

    return {
        "task_id": required_uuid(data, "task_id", "id"),
        "user_id": required_uuid(data, "user_id"),
        "plan_id": optional_uuid(data, "plan_id"),
        "module_id": optional_uuid(data, "module_id"),
        "subject_id": optional_uuid(data, "subject_id"),
        "task_type": task_type,
        "task_number": task_number,
        "title": title.strip(),
    }


# ---------- Обробники подій ----------

# Створення або оновлення запису відстеження (upsert).
# Статус та історія змін під час оновлення не змінюються.
def handle_task_upsert(cursor, data: dict) -> None:
    task = task_fields(data)
    cursor.execute(
        """
        INSERT INTO progress.tasks
            (task_id, user_id, plan_id, module_id, subject_id, task_type, task_number, title)
        VALUES (%(task_id)s, %(user_id)s, %(plan_id)s, %(module_id)s, %(subject_id)s,
                %(task_type)s, %(task_number)s, %(title)s)
        ON CONFLICT (task_id) DO UPDATE SET
            plan_id = EXCLUDED.plan_id,
            module_id = EXCLUDED.module_id,
            subject_id = EXCLUDED.subject_id,
            task_type = EXCLUDED.task_type,
            task_number = EXCLUDED.task_number,
            title = EXCLUDED.title,
            updated_at = now()
        WHERE progress.tasks.user_id = EXCLUDED.user_id
        RETURNING (xmax = 0) AS inserted
        """,
        task,
    )
    row = cursor.fetchone()

    if row is None:
        logger.warning("Task %s belongs to another user, event ignored", task["task_id"])
        return

    if row[0]:
        cursor.execute(
            """
            INSERT INTO progress.status_history (task_id, old_status, new_status)
            VALUES (%s, NULL, 'not_started')
            """,
            (task["task_id"],),
        )


def handle_task_deleted(cursor, data: dict) -> None:
    cursor.execute(
        "DELETE FROM progress.tasks WHERE task_id = %s AND user_id = %s",
        (required_uuid(data, "task_id", "id"), required_uuid(data, "user_id")),
    )


# Видалення модуля або плану: завдання та пов'язані цілі.
# Історія статусів видаляється каскадно разом із завданнями.
def handle_container_deleted(cursor, data: dict, column: str, *names: str) -> None:
    container_id = required_uuid(data, *names)
    user_id = required_uuid(data, "user_id")
    cursor.execute(
        f"DELETE FROM progress.tasks WHERE {column} = %s AND user_id = %s",
        (container_id, user_id),
    )
    cursor.execute(
        f"DELETE FROM progress.goals WHERE {column} = %s AND user_id = %s",
        (container_id, user_id),
    )


HANDLERS = {
    TASK_CREATED: handle_task_upsert,
    TASK_UPDATED: handle_task_upsert,
    TASK_DELETED: handle_task_deleted,
    MODULE_DELETED: lambda cursor, data: handle_container_deleted(cursor, data, "module_id", "module_id"),
    PLAN_DELETED: lambda cursor, data: handle_container_deleted(
        cursor, data, "plan_id", "plan_id", "resource_id"),
}


# Обробка одного повідомлення в одній транзакції разом із записом
# у журнал оброблених подій: повторне повідомлення не змінить даних.
def process_message(body: bytes) -> str:
    event = parse_envelope(body)
    handler = HANDLERS.get(event["event_type"])

    if handler is None:
        return "ignored"
    if event.get("event_version", SUPPORTED_VERSION) != SUPPORTED_VERSION:
        logger.warning("Unsupported version of %s, event ignored", event["event_type"])
        return "ignored"

    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO progress.processed_events (event_id, event_type, source)
                VALUES (%s, %s, %s)
                ON CONFLICT (event_id) DO NOTHING
                RETURNING event_id
                """,
                (event["event_id"], event["event_type"],
                 str(event["source"])[:100] if event.get("source") else None),
            )
            if cursor.fetchone() is None:
                return "duplicate"

            try:
                handler(cursor, event["data"])
            except (pg_errors.DataError, pg_errors.IntegrityError) as error:
                raise InvalidEvent(str(error)) from None

    return "processed"


# ---------- Споживач RabbitMQ ----------

def on_message(channel, method, properties, body) -> None:
    try:
        result = process_message(body)
    except InvalidEvent as error:
        # Повідомлення неможливо обробити: видаляється з черги із записом у журнал
        state["rejected"] += 1
        logger.error("Rejected event %s: %s", method.routing_key, error)
        channel.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
        return
    except Exception as error:
        # Тимчасова помилка (наприклад, база даних недоступна): повторна доставка
        state["last_error"] = str(error)
        logger.warning("Event %s will be redelivered: %s", method.routing_key, error)
        time.sleep(RECONNECT_DELAY)
        channel.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
        return

    if result == "duplicate":
        state["duplicates"] += 1
    elif result == "processed":
        state["processed"] += 1
    logger.info("Event %s: %s", method.routing_key, result)
    channel.basic_ack(delivery_tag=method.delivery_tag)


def setup_queue(channel) -> None:
    declare_exchange(channel)
    channel.queue_declare(queue=QUEUE_NAME, durable=True)
    for routing_key in ROUTING_KEYS:
        channel.queue_bind(queue=QUEUE_NAME, exchange=EVENTS_EXCHANGE, routing_key=routing_key)


class EventConsumer:
    def __init__(self):
        self._stop = threading.Event()
        self._connection = None
        self._thread = threading.Thread(target=self._run, name="rabbitmq-consumer", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        connection = self._connection
        if connection is not None and connection.is_open:
            try:
                connection.add_callback_threadsafe(connection.close)
            except Exception:
                pass
        self._thread.join(timeout=5)

    # Автоматичне повторне підключення, якщо RabbitMQ тимчасово недоступний
    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                self._connection = get_rabbitmq_connection()
                channel = self._connection.channel()
                channel.basic_qos(prefetch_count=10)
                setup_queue(channel)
                channel.basic_consume(queue=QUEUE_NAME, on_message_callback=on_message)
                state["connected"] = True
                state["last_error"] = None
                logger.info("Consuming %s from %s", QUEUE_NAME, EVENTS_EXCHANGE)
                channel.start_consuming()
            except Exception as error:
                if not self._stop.is_set():
                    state["last_error"] = str(error)
                    logger.warning("RabbitMQ consumer stopped: %s", error)
            finally:
                state["connected"] = False
                if self._connection is not None and self._connection.is_open:
                    try:
                        self._connection.close()
                    except Exception:
                        pass
            self._stop.wait(RECONNECT_DELAY)
