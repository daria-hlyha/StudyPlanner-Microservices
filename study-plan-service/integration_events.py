
"""
Інтеграційні події Study Plan Service.

Модуль визначає назви подій та спільний
формат повідомлень для RabbitMQ.
"""

from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4


# ==========================================================
# 1. НАЛАШТУВАННЯ ОБМІНУ ПОДІЯМИ
# ==========================================================

EVENTS_EXCHANGE = "studyplanner.events"

EVENTS_EXCHANGE_TYPE = "topic"

EVENT_VERSION = 1

SOURCE = "study-plan-service"

QUEUE_NAME = "study-plan-service.events"


# ==========================================================
# 2. ВИХІДНІ ПОДІЇ STUDY PLAN SERVICE
# ==========================================================

TASK_CREATED = "study_plan.task.created"

TASK_UPDATED = "study_plan.task.updated"

TASK_DELETED = "study_plan.task.deleted"

MODULE_DELETED = "study_plan.module.deleted"

PLAN_DELETED = "study_plan.plan.deleted"


OUTGOING_EVENT_TYPES = (
    TASK_CREATED,
    TASK_UPDATED,
    TASK_DELETED,
    MODULE_DELETED,
    PLAN_DELETED
)


# ==========================================================
# 3. ВХІДНІ ПОДІЇ
# ==========================================================

USER_REGISTERED = "auth.user.registered"

USER_DEACTIVATED = "auth.user.deactivated"

TASK_STATUS_CHANGED = "progress.task.status_changed"

INCOMING_EVENT_TYPES = (
    USER_REGISTERED,
    TASK_STATUS_CHANGED
)


TASK_STATUSES = (
    "not_started",
    "in_progress",
    "completed",
    "postponed"
)


# ==========================================================
# 4. ПЕРЕТВОРЕННЯ ДАНИХ У JSON-СУМІСНИЙ ФОРМАТ
# ==========================================================

def to_json(value: Any) -> Any:
    """Перетворення UUID та datetime у рядки."""

    if value is None:
        return None

    if isinstance(value, UUID):
        return str(value)

    if isinstance(value, datetime):

        if value.tzinfo is None:
            raise ValueError(
                "Event datetime must contain timezone"
            )

        return (
            value.astimezone(timezone.utc)
            .isoformat()
            .replace("+00:00", "Z")
        )

    if isinstance(value, dict):

        return {
            key: to_json(item)
            for key, item in value.items()
        }

    if isinstance(value, (list, tuple)):

        return [
            to_json(item)
            for item in value
        ]

    if isinstance(value, (str, int, float, bool)):
        return value

    raise TypeError(
        f"Unsupported event data type: "
        f"{type(value).__name__}"
    )


# ==========================================================
# 5. ФОРМУВАННЯ ІНТЕГРАЦІЙНОЇ ПОДІЇ
# ==========================================================

def build_event(
    event_type: str,
    data: dict[str, Any]
) -> dict[str, Any]:

    """Створення повідомлення у спільному форматі."""

    if event_type not in OUTGOING_EVENT_TYPES:

        raise ValueError(
            "Unsupported outgoing event type"
        )

    if not isinstance(data, dict):

        raise TypeError(
            "Event data must be an object"
        )

    return {
        "event_id": str(uuid4()),

        "event_type": event_type,

        "event_version": EVENT_VERSION,

        "occurred_at": to_json(
            datetime.now(timezone.utc)
        ),

        "source": SOURCE,

        "data": to_json(data)
    }


# ==========================================================
# 6. СТВОРЕННЯ СПІЛЬНОГО EXCHANGE
# ==========================================================

def declare_exchange(channel) -> None:

    """Створення спільного topic exchange."""

    channel.exchange_declare(
        exchange=EVENTS_EXCHANGE,
        exchange_type=EVENTS_EXCHANGE_TYPE,
        durable=True
    )
