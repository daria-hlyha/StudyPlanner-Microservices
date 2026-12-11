
"""
Бізнес-логіка вихідних інтеграційних подій.

Забезпечує формування предметних повідомлень
та їх збереження в поточній транзакції.
"""

from uuid import UUID

from integration_events import (
    build_event,
    TASK_CREATED,
    TASK_UPDATED,
    TASK_DELETED,
    MODULE_DELETED,
    PLAN_DELETED
)

from repositories import event_outbox as repository

from schemas.tasks import TaskResponse


# ==========================================================
# 1. ЗБЕРЕЖЕННЯ ІНТЕГРАЦІЙНОЇ ПОДІЇ
# ==========================================================

def enqueue_event(
    connection,
    event_type: str,
    data: dict
) -> None:

    """Збереження події в Transactional Outbox."""

    event = build_event(
        event_type=event_type,
        data=data
    )

    repository.insert_event(
        connection=connection,
        event=event
    )


# ==========================================================
# 2. ФОРМУВАННЯ ДАНИХ НАВЧАЛЬНОГО ЗАВДАННЯ
# ==========================================================

def build_task_data(
    task: TaskResponse
) -> dict:

    """Формування фактичного контексту завдання."""

    return {
        "task_id": task.id,

        "user_id": task.user_id,

        "plan_id": task.plan_id,

        "module_id": task.module_id,

        "subject_id": task.subject_id,

        "task_type": task.task_type,

        "task_number": task.task_number,

        "title": task.title
    }


# ==========================================================
# 3. СТВОРЕННЯ НАВЧАЛЬНОГО ЗАВДАННЯ
# ==========================================================

def enqueue_task_created(
    connection,
    task: TaskResponse
) -> None:

    enqueue_event(
        connection=connection,

        event_type=TASK_CREATED,

        data=build_task_data(task)
    )


# ==========================================================
# 4. ОНОВЛЕННЯ НАВЧАЛЬНОГО ЗАВДАННЯ
# ==========================================================

def enqueue_task_updated(
    connection,
    task: TaskResponse
) -> None:

    enqueue_event(
        connection=connection,

        event_type=TASK_UPDATED,

        data=build_task_data(task)
    )


# ==========================================================
# 5. ВИДАЛЕННЯ НАВЧАЛЬНОГО ЗАВДАННЯ
# ==========================================================

def enqueue_task_deleted(
    connection,
    user_id: UUID,
    task_id: UUID
) -> None:

    enqueue_event(
        connection=connection,

        event_type=TASK_DELETED,

        data={
            "task_id": task_id,

            "user_id": user_id
        }
    )


# ==========================================================
# 6. ВИДАЛЕННЯ НАВЧАЛЬНОГО МОДУЛЯ
# ==========================================================

def enqueue_module_deleted(
    connection,
    user_id: UUID,
    plan_id: UUID,
    module_id: UUID
) -> None:

    enqueue_event(
        connection=connection,

        event_type=MODULE_DELETED,

        data={
            "module_id": module_id,

            "plan_id": plan_id,

            "user_id": user_id
        }
    )


# ==========================================================
# 7. ВИДАЛЕННЯ НАВЧАЛЬНОГО ПЛАНУ
# ==========================================================

def enqueue_plan_deleted(
    connection,
    user_id: UUID,
    plan_id: UUID
) -> None:

    enqueue_event(
        connection=connection,

        event_type=PLAN_DELETED,

        data={
            "plan_id": plan_id,

            "user_id": user_id,

            "resource_id": plan_id,

            "resource_type": "study_plan"
        }
    )
