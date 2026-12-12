
"""
Бізнес-логіка навчальних сесій Study Plan Service.

Перевірка власності, навчального контексту,
часових інтервалів та цілісності зв'язків.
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
from repositories import plan_subjects as plan_subjects_repository
from repositories import sessions as repository

from schemas.sessions import (
    SessionCreate,
    SessionUpdate,
    SessionResponse,
    SessionListResponse,
    SessionDirectLinks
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
    "task_id"
)


# ==========================================================
# 1. ПЕРЕВІРКА НАВЧАЛЬНОГО КОНТЕКСТУ
# ==========================================================

def validate_session_context(
    connection,
    user_id: UUID,
    data: dict[str, Any]
) -> None:

    subject_id = data.get("subject_id")
    plan_id = data.get("plan_id")
    task_id = data.get("task_id")

    # Сесія завдання успадковує його контекст
    if task_id is not None:

        if subject_id is not None or plan_id is not None:

            raise BadRequestError(
                "Session linked to a task cannot have "
                "a direct subject or study plan"
            )

        task = tasks_repository.get_task(
            connection=connection,
            user_id=user_id,
            task_id=task_id
        )

        require_resource(
            task,
            "Study task not found"
        )

        return

    # Перевірка безпосереднього навчального плану
    if plan_id is not None:

        plan = plans_repository.get_plan(
            connection=connection,
            user_id=user_id,
            plan_id=plan_id
        )

        require_resource(
            plan,
            "Study plan not found"
        )

    # Перевірка безпосередньої навчальної дисципліни
    if subject_id is not None:

        subject = subjects_repository.get_subject(
            connection=connection,
            user_id=user_id,
            subject_id=subject_id
        )

        require_resource(
            subject,
            "Subject not found"
        )

    # Дисципліна повинна належати вибраному плану
    if plan_id is not None and subject_id is not None:

        assigned = plan_subjects_repository.plan_subject_exists(
            connection=connection,
            user_id=user_id,
            plan_id=plan_id,
            subject_id=subject_id
        )

        if not assigned:

            raise ConflictError(
                "Subject is not assigned "
                "to this study plan"
            )


# ==========================================================
# 2. СТВОРЕННЯ НАВЧАЛЬНОЇ СЕСІЇ
# ==========================================================

def create_session(
    user_id: UUID,
    data: SessionCreate
) -> SessionResponse:

    values = data.model_dump()

    # Нормалізація та перевірка часу
    values["start_at"] = to_utc(values["start_at"])
    values["end_at"] = to_utc(values["end_at"])

    validate_datetime_range(
        values["start_at"],
        values["end_at"]
    )

    try:

        with write_transaction(user_id) as connection:

            validate_session_context(
                connection=connection,
                user_id=user_id,
                data=values
            )

            result = repository.create_session(
                connection=connection,
                user_id=user_id,
                data=values
            )

            response = SessionResponse.model_validate(result)

    except ForeignKeyViolation:

        raise ConflictError(
            "Session cannot be created "
            "because of a resource conflict"
        ) from None

    return response


# ==========================================================
# 3. ОТРИМАННЯ СПИСКУ НАВЧАЛЬНИХ СЕСІЙ
# ==========================================================


def list_sessions(
    user_id: UUID,
    pagination: PaginationParams,
    plan_id: UUID | None = None,
    subject_id: UUID | None = None,
    task_id: UUID | None = None,
    module_id: UUID | None = None,
    session_type: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    search: str | None = None,
    token: str | None = None
) -> SessionListResponse:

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

        # Узгодженість результатів COUNT та SELECT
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

        # 3. Отримання дозволених навчальних сесій
        items, total = repository.list_sessions(
            connection=connection,
            user_id=owner_id,
            limit=pagination.limit,
            offset=pagination.offset,
            plan_id=effective_plan_id,
            subject_id=subject_id,
            task_id=task_id,
            module_id=module_id,
            session_type=session_type,
            date_from=date_from,
            date_to=date_to,
            search=search
        )

        response = SessionListResponse(
            items=items,
            total=total,
            limit=pagination.limit,
            offset=pagination.offset
        )

    return response


# ==========================================================
# 4. ОТРИМАННЯ ОКРЕМОЇ НАВЧАЛЬНОЇ СЕСІЇ
# ==========================================================


def get_session(
    user_id: UUID,
    session_id: UUID,
    token: str | None = None
) -> SessionResponse:

    with get_connection() as connection:

        with connection.cursor() as cursor:

            cursor.execute("""
                SET TRANSACTION
                ISOLATION LEVEL REPEATABLE READ,
                READ ONLY
            """)

        # 1. Визначення фактичного контексту
        context = repository.get_session_context(
            connection=connection,
            session_id=session_id
        )

        # 2. Перевірка права перегляду
        owner_id = require_resource_view(
            connection=connection,
            user_id=user_id,
            context=context,
            not_found_message="Study session not found",
            token=token
        )

        # 3. Отримання дозволеної сесії
        result = repository.get_session(
            connection=connection,
            user_id=owner_id,
            session_id=session_id
        )

        result = require_resource(
            result,
            "Study session not found"
        )

        response = SessionResponse.model_validate(
            result
        )

    return response

# ==========================================================
# 5. ЧАСТКОВЕ ОНОВЛЕННЯ НАВЧАЛЬНОЇ СЕСІЇ
# ==========================================================

def update_session(
    user_id: UUID,
    session_id: UUID,
    data: SessionUpdate
) -> SessionResponse:

    update_data = get_update_data(data)

    try:

        with write_transaction(user_id) as connection:

            current = repository.get_session(
                connection=connection,
                user_id=user_id,
                session_id=session_id
            )

            current = require_resource(
                current,
                "Study session not found"
            )

            # Формування повного часового інтервалу
            start_at = to_utc(
                update_data.get(
                    "start_at",
                    current["start_at"]
                )
            )

            end_at = to_utc(
                update_data.get(
                    "end_at",
                    current["end_at"]
                )
            )

            validate_datetime_range(
                start_at,
                end_at
            )

            if "start_at" in update_data:
                update_data["start_at"] = start_at

            if "end_at" in update_data:
                update_data["end_at"] = end_at

            # Перевірка зміни безпосереднього контексту
            if any(
                field in update_data
                for field in CONTEXT_FIELDS
            ):

                direct_links = (
                    SessionDirectLinks.model_validate(
                        current["direct_links"]
                    ).model_dump()
                )

                merged_context = {
                    **direct_links,
                    **{
                        field: update_data[field]
                        for field in CONTEXT_FIELDS
                        if field in update_data
                    }
                }

                validate_session_context(
                    connection=connection,
                    user_id=user_id,
                    data=merged_context
                )

            result = repository.update_session(
                connection=connection,
                user_id=user_id,
                session_id=session_id,
                data=update_data
            )

            result = require_resource(
                result,
                "Study session not found"
            )

            response = SessionResponse.model_validate(result)

    except ForeignKeyViolation:

        raise ConflictError(
            "Session cannot be updated "
            "because of a resource conflict"
        ) from None

    return response


# ==========================================================
# 6. ВИДАЛЕННЯ НАВЧАЛЬНОЇ СЕСІЇ
# ==========================================================

def delete_session(
    user_id: UUID,
    session_id: UUID
) -> None:

    try:

        with write_transaction(user_id) as connection:

            deleted = repository.delete_session(
                connection=connection,
                user_id=user_id,
                session_id=session_id
            )

            if not deleted:

                raise NotFoundError(
                    "Study session not found"
                )

    except ForeignKeyViolation:

        raise ConflictError(
            "Session cannot be deleted "
            "because of a resource conflict"
        ) from None
