
"""
Обробники вхідних інтеграційних подій.

Забезпечують перевірку повідомлень Auth Service
та Progress Service.
"""

import json
import logging

from datetime import datetime
from uuid import UUID

from database import get_connection

from integration_events import (
    USER_REGISTERED,
    TASK_STATUS_CHANGED,
    TASK_STATUSES
)

from repositories import processed_events as repository
from repositories import tasks as tasks_repository


logger = logging.getLogger(__name__)


# ==========================================================
# 1. НАЛАШТУВАННЯ
# ==========================================================

MAX_MESSAGE_SIZE = 64 * 1024

EVENT_SOURCES = {
    USER_REGISTERED: "auth-service",
    TASK_STATUS_CHANGED: "progress-service"
}


# ==========================================================
# 2. ПОМИЛКА НЕКОРЕКТНОГО ПОВІДОМЛЕННЯ
# ==========================================================

class InvalidEvent(Exception):

    """Некоректна інтеграційна подія."""


# ==========================================================
# 3. ПЕРЕВІРКА UUID
# ==========================================================

def parse_uuid(value, field: str) -> UUID:

    try:

        return UUID(str(value))

    except (TypeError, ValueError):

        raise InvalidEvent(
            f"{field} must be UUID"
        ) from None


# ==========================================================
# 4. ПЕРЕВІРКА ФОРМАТУ ПОВІДОМЛЕННЯ
# ==========================================================

def parse_event(
    body: bytes,
    routing_key: str
) -> dict:

    """Перевірка загальної структури повідомлення."""

    if len(body) > MAX_MESSAGE_SIZE:

        raise InvalidEvent(
            "Event message is too large"
        )

    try:

        event = json.loads(
            body.decode("utf-8")
        )

    except (UnicodeDecodeError, ValueError):

        raise InvalidEvent(
            "Event body must be valid JSON"
        ) from None

    if not isinstance(event, dict):

        raise InvalidEvent(
            "Event must be an object"
        )

    # Перевірка ідентифікатора
    event["event_id"] = parse_uuid(
        event.get("event_id"),
        "event_id"
    )

    event_type = event.get("event_type")

    if (
        not isinstance(event_type, str)
        or event_type not in EVENT_SOURCES
    ):

        raise InvalidEvent(
            "Unsupported event type"
        )

    # Назва події повинна відповідати routing key
    if event_type != routing_key:

        raise InvalidEvent(
            "Event type does not match routing key"
        )

    # Перевірка мікросервісу-відправника
    if event.get("source") != EVENT_SOURCES[event_type]:

        raise InvalidEvent(
            "Invalid event source"
        )

    # Сумісність версій Auth та Progress Service
    version = event.get("event_version")

    if event_type == USER_REGISTERED:

        valid_version = (
            (type(version) is int and version == 1)
            or version == "1.0"
        )

    else:

        valid_version = (
            type(version) is int and version == 1
        )

    if not valid_version:

        raise InvalidEvent(
            "Unsupported event version"
        )

    # Перевірка часу створення події
    try:

        occurred_at = datetime.fromisoformat(
            event["occurred_at"]
        )

        if (
            occurred_at.tzinfo is None
            or occurred_at.utcoffset() is None
        ):

            raise ValueError()

    except (KeyError, TypeError, ValueError):

        raise InvalidEvent(
            "Invalid event occurred_at"
        ) from None

    # Перевірка предметних даних
    if not isinstance(event.get("data"), dict):

        raise InvalidEvent(
            "Event data must be an object"
        )

    return event


# ==========================================================
# 5. ПЕРЕВІРКА ПРЕДМЕТНИХ ДАНИХ
# ==========================================================

def validate_event_data(
    event: dict
) -> None:

    """Перевірка обов'язкових полів вхідної події."""

    data = event["data"]

    parse_uuid(
        data.get("user_id"),
        "user_id"
    )

    if event["event_type"] == TASK_STATUS_CHANGED:

        parse_uuid(
            data.get("task_id"),
            "task_id"
        )

        if data.get("new_status") not in TASK_STATUSES:

            raise InvalidEvent(
                "Invalid task status"
            )

        old_status = data.get("old_status")

        if (
            old_status is not None
            and old_status not in TASK_STATUSES
        ):

            raise InvalidEvent(
                "Invalid previous task status"
            )


# ==========================================================
# 6. ОБРОБКА РЕЄСТРАЦІЇ КОРИСТУВАЧА
# ==========================================================

def handle_user_registered(
    connection,
    data: dict
) -> None:

    """Реєстрація факту створення користувача."""

    user_id = parse_uuid(
        data.get("user_id"),
        "user_id"
    )

    logger.info(
        "Auth user registered: %s",
        user_id
    )


# ==========================================================
# 7. ОБРОБКА ЗМІНИ СТАТУСУ ЗАВДАННЯ
# ==========================================================

def handle_task_status_changed(
    connection,
    data: dict
) -> None:

    """Перевірка відповідності події навчальному завданню."""

    task_id = parse_uuid(
        data.get("task_id"),
        "task_id"
    )

    user_id = parse_uuid(
        data.get("user_id"),
        "user_id"
    )

    task = tasks_repository.get_task(
        connection=connection,
        user_id=user_id,
        task_id=task_id
    )

    # Завдання могло бути видалене до отримання події
    if task is None:

        logger.info(
            "Status event ignored for missing task: %s",
            task_id
        )

        return

    logger.info(
        "Task %s status changed: %s -> %s",
        task_id,
        data.get("old_status"),
        data["new_status"]
    )


# ==========================================================
# 8. ВІДПОВІДНІСТЬ ПОДІЙ ТА ОБРОБНИКІВ
# ==========================================================

HANDLERS = {
    USER_REGISTERED: handle_user_registered,

    TASK_STATUS_CHANGED: handle_task_status_changed
}


# ==========================================================
# 9. ОБРОБКА ІНТЕГРАЦІЙНОГО ПОВІДОМЛЕННЯ
# ==========================================================

def process_message(
    body: bytes,
    routing_key: str
) -> str:

    """Обробка події в межах однієї транзакції."""

    event = parse_event(
        body=body,
        routing_key=routing_key
    )

    validate_event_data(event)

    with get_connection() as connection:

        registered = repository.register_event(
            connection=connection,
            event_id=event["event_id"],
            event_type=event["event_type"],
            source=event["source"]
        )

        # Повторна доставка вже обробленої події
        if not registered:

            return "duplicate"

        handler = HANDLERS[event["event_type"]]

        handler(
            connection,
            event["data"]
        )

    return "processed"
