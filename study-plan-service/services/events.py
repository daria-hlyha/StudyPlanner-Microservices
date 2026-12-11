
"""
Бізнес-логіка важливих подій Study Plan Service.

Перевірка власності, навчального контексту,
часових режимів, дедлайнів та цілісності зв'язків.
"""

from datetime import datetime
from typing import Any
from uuid import UUID

from psycopg.errors import ForeignKeyViolation

from database import get_connection
from dependencies import PaginationParams

from exceptions import (
    BadRequestError,
    ConflictError,
    NotFoundError
)

from repositories import plans as plans_repository
from repositories import subjects as subjects_repository
from repositories import tasks as tasks_repository
from repositories import modules as modules_repository
from repositories import classes as classes_repository
from repositories import plan_subjects as plan_subjects_repository
from repositories import events as repository

from schemas.events import (
    EventCreate,
    EventUpdate,
    EventResponse,
    EventListResponse,
    EventDirectLinks
)

from services.common import (
    require_resource,
    get_update_data,
    write_transaction,
    validate_datetime_range,
    to_utc
)

from services.plan_access import (
    resolve_read_context,
    require_resource_view
)


CONTEXT_FIELDS = (
    "subject_id",
    "plan_id",
    "task_id",
    "class_id"
)

TIME_FIELDS = (
    "event_date",
    "start_at",
    "end_at"
)


# ==========================================================
# 1. ПЕРЕВІРКА ТА НОРМАЛІЗАЦІЯ ЧАСУ ПОДІЇ
# ==========================================================

def validate_event_time(
    data: dict[str, Any]
) -> dict[str, Any]:

    normalized = dict(data)

    event_type = data["event_type"]
    event_date = data.get("event_date")
    start_at = data.get("start_at")
    end_at = data.get("end_at")
    class_id = data.get("class_id")

    # Дедлайн є датою або окремим моментом часу
    if event_type == "deadline":

        if class_id is not None or end_at is not None:

            raise BadRequestError(
                "Deadline cannot have a class link "
                "or an end time"
            )

    # Варіант 1: подія успадковує час заняття
    if class_id is not None:

        if any(
            value is not None
            for value in (event_date, start_at, end_at)
        ):

            raise BadRequestError(
                "Event linked to a class "
                "cannot have a direct date or time"
            )

        return normalized

    # Варіант 2: подія має тільки дату
    if event_date is not None:

        if start_at is not None or end_at is not None:

            raise BadRequestError(
                "Date-only event cannot have "
                "start_at or end_at"
            )

        return normalized

    # Варіант 3: подія має точний час
    if start_at is None:

        raise BadRequestError(
            "Event must have a date, "
            "a start time or a class link"
        )

    normalized["start_at"] = to_utc(start_at)

    if end_at is not None:

        normalized["end_at"] = to_utc(end_at)

        validate_datetime_range(
            normalized["start_at"],
            normalized["end_at"]
        )

    return normalized


# ==========================================================
# 2. ПЕРЕВІРКА НАВЧАЛЬНОГО КОНТЕКСТУ
# ==========================================================

def validate_event_context(
    connection,
    user_id: UUID,
    data: dict[str, Any]
) -> dict[str, Any]:

    normalized = dict(data)

    subject_id = data.get("subject_id")
    plan_id = data.get("plan_id")
    task_id = data.get("task_id")
    class_id = data.get("class_id")

    # Завдання визначає фактичний навчальний план
    if task_id is not None and plan_id is not None:

        raise BadRequestError(
            "Event linked to a task "
            "cannot have a direct study plan"
        )

    # Заняття визначає дисципліну події
    if class_id is not None and subject_id is not None:

        raise BadRequestError(
            "Event linked to a class "
            "cannot have a direct subject"
        )

    # Перевірка власної дисципліни
    if subject_id is not None:

        require_resource(
            subjects_repository.get_subject(
                connection=connection,
                user_id=user_id,
                subject_id=subject_id
            ),
            "Subject not found"
        )

    effective_plan_id = plan_id
    effective_subject_id = subject_id

    task_subject_id = None

    # Отримання фактичного контексту завдання
    if task_id is not None:

        task = tasks_repository.get_task(
            connection=connection,
            user_id=user_id,
            task_id=task_id
        )

        task = require_resource(
            task,
            "Study task not found"
        )

        effective_plan_id = task["plan_id"]
        task_subject_id = task["subject_id"]

        if task_subject_id is not None:

            if (
                subject_id is not None
                and subject_id != task_subject_id
            ):

                raise ConflictError(
                    "Event subject must match "
                    "the task subject"
                )

            effective_subject_id = task_subject_id

            # Не дублюємо успадковану дисципліну
            normalized["subject_id"] = None

    # Отримання контексту навчального заняття
    if class_id is not None:

        scheduled_class = classes_repository.get_class(
            connection=connection,
            user_id=user_id,
            class_id=class_id
        )

        scheduled_class = require_resource(
            scheduled_class,
            "Scheduled class not found"
        )

        class_subject_id = scheduled_class["subject_id"]

        # Узгодження дисциплін завдання та заняття
        if (
            task_subject_id is not None
            and task_subject_id != class_subject_id
        ):

            raise ConflictError(
                "Task and class must belong "
                "to the same subject"
            )

        effective_subject_id = class_subject_id

    # Перевірка фактичного навчального плану
    if effective_plan_id is not None:

        require_resource(
            plans_repository.get_plan(
                connection=connection,
                user_id=user_id,
                plan_id=effective_plan_id
            ),
            "Study plan not found"
        )

    # Перевірка фактичної дисципліни
    if effective_subject_id is not None:

        require_resource(
            subjects_repository.get_subject(
                connection=connection,
                user_id=user_id,
                subject_id=effective_subject_id
            ),
            "Subject not found"
        )

    # Дисципліна повинна належати фактичному плану
    if (
        effective_plan_id is not None
        and effective_subject_id is not None
    ):

        assigned = plan_subjects_repository.plan_subject_exists(
            connection=connection,
            user_id=user_id,
            plan_id=effective_plan_id,
            subject_id=effective_subject_id
        )

        if not assigned:

            raise ConflictError(
                "Subject is not assigned "
                "to this study plan"
            )

    return normalized


# ==========================================================
# 3. СТВОРЕННЯ ВАЖЛИВОЇ ПОДІЇ
# ==========================================================

def create_event(
    user_id: UUID,
    data: EventCreate
) -> EventResponse:

    values = validate_event_time(
        data.model_dump()
    )

    try:

        with write_transaction(user_id) as connection:

            normalized = validate_event_context(
                connection=connection,
                user_id=user_id,
                data=values
            )

            result = repository.create_event(
                connection=connection,
                user_id=user_id,
                data=normalized
            )

            response = EventResponse.model_validate(result)

    except ForeignKeyViolation:

        raise ConflictError(
            "Event cannot be created "
            "because of a resource conflict"
        ) from None

    return response


# ==========================================================
# 4. ОТРИМАННЯ СПИСКУ ВАЖЛИВИХ ПОДІЙ
# ==========================================================


def list_events(
    user_id: UUID,
    pagination: PaginationParams,
    plan_id: UUID | None = None,
    subject_id: UUID | None = None,
    task_id: UUID | None = None,
    class_id: UUID | None = None,
    module_id: UUID | None = None,
    event_type: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    search: str | None = None,
    timezone_name: str = "Europe/Kyiv",
    token: str | None = None
) -> EventListResponse:

    if date_from is not None:
        date_from = to_utc(date_from)

    if date_to is not None:
        date_to = to_utc(date_to)

    if date_from is not None and date_to is not None:

        validate_datetime_range(
            date_from,
            date_to
        )

    with get_connection() as connection:

        with connection.cursor() as cursor:

            cursor.execute("""
                SET TRANSACTION
                ISOLATION LEVEL REPEATABLE READ,
                READ ONLY
            """)

        # 1. Визначення дозволеного контексту
        owner_id, effective_plan_id = resolve_read_context(
            connection=connection,
            user_id=user_id,
            plan_id=plan_id,
            task_id=task_id,
            module_id=module_id,
            token=token
        )

        # 2. Перевірка навчальної дисципліни
        if subject_id is not None:

            if owner_id != user_id:

                assigned = (
                    plan_subjects_repository.plan_subject_exists(
                        connection=connection,
                        user_id=owner_id,
                        plan_id=effective_plan_id,
                        subject_id=subject_id
                    )
                )

                if not assigned:

                    raise NotFoundError(
                        "Subject not found"
                    )

            require_resource(
                subjects_repository.get_subject(
                    connection=connection,
                    user_id=owner_id,
                    subject_id=subject_id
                ),
                "Subject not found"
            )

        # 3. Перевірка навчального заняття
        if class_id is not None:

            scheduled_class = classes_repository.get_class(
                connection=connection,
                user_id=owner_id,
                class_id=class_id
            )

            scheduled_class = require_resource(
                scheduled_class,
                "Scheduled class not found"
            )

            # Заняття повинно належати дисципліні
            # дозволеного спільного плану
            if owner_id != user_id:

                assigned = (
                    plan_subjects_repository.plan_subject_exists(
                        connection=connection,
                        user_id=owner_id,
                        plan_id=effective_plan_id,
                        subject_id=scheduled_class["subject_id"]
                    )
                )

                if not assigned:

                    raise NotFoundError(
                        "Scheduled class not found"
                    )

        # 4. Отримання дозволених важливих подій
        items, total = repository.list_events(
            connection=connection,
            user_id=owner_id,
            limit=pagination.limit,
            offset=pagination.offset,
            plan_id=effective_plan_id,
            subject_id=subject_id,
            task_id=task_id,
            class_id=class_id,
            module_id=module_id,
            event_type=event_type,
            date_from=date_from,
            date_to=date_to,
            search=search,
            timezone_name=timezone_name
        )

        response = EventListResponse(
            items=items,
            total=total,
            limit=pagination.limit,
            offset=pagination.offset
        )

    return response


# ==========================================================
# 5. ОТРИМАННЯ ОКРЕМОЇ ВАЖЛИВОЇ ПОДІЇ
# ==========================================================


def get_event(
    user_id: UUID,
    event_id: UUID,
    token: str | None = None
) -> EventResponse:

    with get_connection() as connection:

        with connection.cursor() as cursor:

            cursor.execute("""
                SET TRANSACTION
                ISOLATION LEVEL REPEATABLE READ,
                READ ONLY
            """)

        # 1. Визначення фактичного контексту події
        context = repository.get_event_context(
            connection=connection,
            event_id=event_id
        )

        # 2. Перевірка права перегляду
        owner_id = require_resource_view(
            connection=connection,
            user_id=user_id,
            context=context,
            not_found_message="Important event not found",
            token=token
        )

        # 3. Отримання дозволеної події
        result = repository.get_event(
            connection=connection,
            user_id=owner_id,
            event_id=event_id
        )

        result = require_resource(
            result,
            "Important event not found"
        )

        response = EventResponse.model_validate(
            result
        )

    return response

# ==========================================================
# 6. ЧАСТКОВЕ ОНОВЛЕННЯ ВАЖЛИВОЇ ПОДІЇ
# ==========================================================

def update_event(
    user_id: UUID,
    event_id: UUID,
    data: EventUpdate
) -> EventResponse:

    update_data = get_update_data(data)

    try:

        with write_transaction(user_id) as connection:

            current = repository.get_event(
                connection=connection,
                user_id=user_id,
                event_id=event_id
            )

            current = require_resource(
                current,
                "Important event not found"
            )

            # Відновлення безпосередніх зв'язків
            direct_links = EventDirectLinks.model_validate(
                current["direct_links"]
            ).model_dump()

            # Отримання власного, а не успадкованого часу
            linked_to_class = (
                direct_links["class_id"] is not None
            )

            current_values = {
                **direct_links,

                "event_type": current["event_type"],

                "event_date": current["event_date"],

                "start_at": (
                    None
                    if linked_to_class
                    else current["start_at"]
                ),

                "end_at": (
                    None
                    if linked_to_class
                    else current["end_at"]
                )
            }

            # Об'єднання старих та нових значень
            merged = {
                **current_values,
                **update_data
            }

            # Перевірка повного часового режиму
            normalized_time = validate_event_time(merged)

            for field in TIME_FIELDS:

                if field in update_data:

                    update_data[field] = normalized_time[field]

            # Перевірка зміни навчального контексту
            if any(
                field in update_data
                for field in CONTEXT_FIELDS
            ):

                normalized_context = validate_event_context(
                    connection=connection,
                    user_id=user_id,
                    data=merged
                )

                for field in CONTEXT_FIELDS:

                    update_data[field] = (
                        normalized_context[field]
                    )

            result = repository.update_event(
                connection=connection,
                user_id=user_id,
                event_id=event_id,
                data=update_data
            )

            result = require_resource(
                result,
                "Important event not found"
            )

            response = EventResponse.model_validate(result)

    except ForeignKeyViolation:

        raise ConflictError(
            "Event cannot be updated "
            "because of a resource conflict"
        ) from None

    return response


# ==========================================================
# 7. ВИДАЛЕННЯ ВАЖЛИВОЇ ПОДІЇ
# ==========================================================

def delete_event(
    user_id: UUID,
    event_id: UUID
) -> None:

    try:

        with write_transaction(user_id) as connection:

            deleted = repository.delete_event(
                connection=connection,
                user_id=user_id,
                event_id=event_id
            )

            if not deleted:

                raise NotFoundError(
                    "Important event not found"
                )

    except ForeignKeyViolation:

        raise ConflictError(
            "Event cannot be deleted "
            "because of a resource conflict"
        ) from None
