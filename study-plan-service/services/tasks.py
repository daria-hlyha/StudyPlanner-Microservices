
"""
Бізнес-логіка навчальних завдань Study Plan Service.

Забезпечує перевірку власності, навчального контексту,
цілісності предметних зв'язків та безпечне видалення.
"""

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
from repositories import modules as modules_repository
from repositories import plan_subjects as plan_subjects_repository
from repositories import tasks as repository

from schemas.tasks import (
    TaskCreate,
    TaskUpdate,
    TaskResponse,
    TaskListResponse,
    TaskDirectLinks
)

from services.common import (
    require_resource,
    get_update_data,
    write_transaction
)

from services.plan_access import require_plan_view

from services.integration_events import (
    enqueue_task_created,
    enqueue_task_updated,
    enqueue_task_deleted
)









CONTEXT_FIELDS = (
    "subject_id",
    "plan_id",
    "module_id"
)


# ==========================================================
# 1. ПЕРЕВІРКА НАВЧАЛЬНОГО КОНТЕКСТУ
# ==========================================================

def validate_task_context(
    connection,
    user_id: UUID,
    data: dict[str, Any]
) -> dict[str, Any]:
    """Перевірка та нормалізація зв'язків завдання."""

    normalized = dict(data)

    subject_id = data.get("subject_id")
    plan_id = data.get("plan_id")
    module_id = data.get("module_id")

    # Завдання не може одночасно мати
    # прямий зв'язок із планом та модулем
    if module_id is not None and plan_id is not None:

        raise BadRequestError(
            "Task cannot have both "
            "plan_id and module_id"
        )

    # Перевірка власної дисципліни завдання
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

    effective_plan_id = plan_id
    effective_subject_id = subject_id

    # Отримання навчального контексту модуля
    if module_id is not None:

        module = modules_repository.get_module(
            connection=connection,
            user_id=user_id,
            module_id=module_id
        )

        module = require_resource(
            module,
            "Study module not found"
        )

        effective_plan_id = module["plan_id"]

        module_subject_id = module["subject_id"]

        if module_subject_id is not None:

            # Заборона суперечливих дисциплін
            if (
                subject_id is not None
                and subject_id != module_subject_id
            ):

                raise ConflictError(
                    "Task subject must match "
                    "the module subject"
                )

            effective_subject_id = module_subject_id

            # Успадкований зв'язок не дублюється
            normalized["subject_id"] = None

    # Перевірка фактичного навчального плану
    if effective_plan_id is not None:

        plan = plans_repository.get_plan(
            connection=connection,
            user_id=user_id,
            plan_id=effective_plan_id
        )

        require_resource(
            plan,
            "Study plan not found"
        )

    # Перевірка фактичної дисципліни
    if effective_subject_id is not None:

        subject = subjects_repository.get_subject(
            connection=connection,
            user_id=user_id,
            subject_id=effective_subject_id
        )

        require_resource(
            subject,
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
# 2. СТВОРЕННЯ НАВЧАЛЬНОГО ЗАВДАННЯ
# ==========================================================


def create_task(
    user_id: UUID,
    data: TaskCreate
) -> TaskResponse:

    try:

        with write_transaction(user_id) as connection:

            normalized = validate_task_context(
                connection=connection,
                user_id=user_id,
                data=data.model_dump()
            )

            result = repository.create_task(
                connection=connection,
                user_id=user_id,
                data=normalized
            )

            response = TaskResponse.model_validate(
                result
            )

            # Збереження інтеграційної події
            # у тій самій транзакції
            enqueue_task_created(
                connection=connection,
                task=response
            )

    except ForeignKeyViolation:

        raise ConflictError(
            "Task cannot be created "
            "because of a resource conflict"
        ) from None

    return response


# ==========================================================
# 3. ОТРИМАННЯ СПИСКУ ЗАВДАНЬ
# ==========================================================


def list_tasks(
    user_id: UUID,
    pagination: PaginationParams,
    plan_id: UUID | None = None,
    subject_id: UUID | None = None,
    module_id: UUID | None = None,
    task_type: str | None = None,
    search: str | None = None,
    token: str | None = None
) -> TaskListResponse:

    with get_connection() as connection:

        with connection.cursor() as cursor:

            cursor.execute("""
                SET TRANSACTION
                ISOLATION LEVEL REPEATABLE READ,
                READ ONLY
            """)

        # За замовчуванням лише власні завдання
        owner_id = user_id

        effective_plan_id = plan_id

        # 1. Визначення фактичного плану модуля
        if module_id is not None:

            module_plan_id = (
                modules_repository.get_module_plan_id(
                    connection=connection,
                    module_id=module_id
                )
            )

            if module_plan_id is None:
                raise NotFoundError(
                    "Study module not found"
                )

            # Модуль повинен належати зазначеному плану
            if (
                plan_id is not None
                and plan_id != module_plan_id
            ):
                raise NotFoundError(
                    "Study module not found"
                )

            effective_plan_id = module_plan_id

        # 2. Перевірка права перегляду плану
        if effective_plan_id is not None:

            access = require_plan_view(
                connection=connection,
                user_id=user_id,
                plan_id=effective_plan_id,
                token=token
            )

            owner_id = access.owner_id

        # 3. Перевірка навчальної дисципліни
        if subject_id is not None:

            # Для спільного доступу дисципліна
            # повинна належати дозволеному плану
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

        # 4. Отримання лише дозволених завдань
        items, total = repository.list_tasks(
            connection=connection,
            user_id=owner_id,
            limit=pagination.limit,
            offset=pagination.offset,
            plan_id=effective_plan_id,
            subject_id=subject_id,
            module_id=module_id,
            task_type=task_type,
            search=search
        )

        response = TaskListResponse(
            items=items,
            total=total,
            limit=pagination.limit,
            offset=pagination.offset
        )

    return response


# ==========================================================
# 4. ОТРИМАННЯ ОКРЕМОГО ЗАВДАННЯ
# ==========================================================


def get_task(
    user_id: UUID,
    task_id: UUID,
    token: str | None = None
) -> TaskResponse:

    with get_connection() as connection:

        # Узгоджений знімок даних
        with connection.cursor() as cursor:

            cursor.execute("""
                SET TRANSACTION
                ISOLATION LEVEL REPEATABLE READ,
                READ ONLY
            """)

        # 1. Отримання фактичного контексту завдання
        context = repository.get_task_context(
            connection=connection,
            task_id=task_id
        )

        if context is None:
            raise NotFoundError(
                "Study task not found"
            )

        owner_id = context["user_id"]
        plan_id = context["plan_id"]

        # 2. Перевірка спільного доступу
        if user_id != owner_id:

            # Особисте завдання без навчального плану
            # не доступне сторонньому користувачу
            if plan_id is None:
                raise NotFoundError(
                    "Study task not found"
                )

            access = require_plan_view(
                connection=connection,
                user_id=user_id,
                plan_id=plan_id,
                token=token
            )

            # Власник завдання повинен відповідати
            # фактичному власнику навчального плану
            if access.owner_id != owner_id:
                raise NotFoundError(
                    "Study task not found"
                )

        # 3. Отримання дозволеного завдання
        result = repository.get_task(
            connection=connection,
            user_id=owner_id,
            task_id=task_id
        )

        result = require_resource(
            result,
            "Study task not found"
        )

        response = TaskResponse.model_validate(
            result
        )

    return response


# ==========================================================
# 5. ЧАСТКОВЕ ОНОВЛЕННЯ ЗАВДАННЯ
# ==========================================================

def update_task(
    user_id: UUID,
    task_id: UUID,
    data: TaskUpdate
) -> TaskResponse:

    update_data = get_update_data(data)

    try:

        with write_transaction(user_id) as connection:

            current = repository.get_task(
                connection=connection,
                user_id=user_id,
                task_id=task_id
            )

            current = require_resource(
                current,
                "Study task not found"
            )

            # Отримання безпосередніх зв'язків.
            # Pydantic перетворює UUID-рядки з JSONB
            # на об'єкти UUID.
            direct_links = (
                TaskDirectLinks.model_validate(
                    current["direct_links"]
                ).model_dump()
            )

            # Перевірка зміни навчального контексту
            if any(
                field in update_data
                for field in CONTEXT_FIELDS
            ):

                merged_context = {
                    **direct_links,
                    **{
                        field: update_data[field]
                        for field in CONTEXT_FIELDS
                        if field in update_data
                    }
                }

                normalized = validate_task_context(
                    connection=connection,
                    user_id=user_id,
                    data=merged_context
                )

                context_changed = any(
                    normalized[field] != direct_links[field]
                    for field in CONTEXT_FIELDS
                )

                # Захист контексту залежних ресурсів
                if context_changed:

                    has_dependencies = (
                        repository.has_task_dependencies(
                            connection=connection,
                            user_id=user_id,
                            task_id=task_id
                        )
                    )

                    if has_dependencies:

                        raise ConflictError(
                            "Task context cannot be changed "
                            "because it has related "
                            "sessions or events"
                        )

                # Зберігаємо нормалізований контекст
                for field in CONTEXT_FIELDS:

                    update_data[field] = normalized[field]

            result = repository.update_task(
                connection=connection,
                user_id=user_id,
                task_id=task_id,
                data=update_data
            )

            result = require_resource(
                result,
                "Study task not found"
            )

            response = TaskResponse.model_validate(
                result
            )

            # Збереження події оновлення завдання
            enqueue_task_updated(
                connection=connection,
                task=response
            )

    except ForeignKeyViolation:

        raise ConflictError(
            "Task cannot be updated "
            "because of a resource conflict"
        ) from None

    return response


# ==========================================================
# 6. БЕЗПЕЧНЕ ВИДАЛЕННЯ НАВЧАЛЬНОГО ЗАВДАННЯ
# ==========================================================


def delete_task(
    user_id: UUID,
    task_id: UUID
) -> None:

    try:

        with write_transaction(user_id) as connection:

            task = repository.get_task(
                connection=connection,
                user_id=user_id,
                task_id=task_id
            )

            task = require_resource(
                task,
                "Study task not found"
            )

            # Видалення залежних навчальних сесій
            repository.delete_task_sessions(
                connection=connection,
                user_id=user_id,
                task_id=task_id
            )

            # Видалення залежних важливих подій
            repository.delete_task_events(
                connection=connection,
                user_id=user_id,
                task_id=task_id
            )

            # Видалення навчального завдання
            deleted = repository.delete_task(
                connection=connection,
                user_id=user_id,
                task_id=task_id
            )

            if not deleted:

                raise NotFoundError(
                    "Study task not found"
                )

            # Збереження інтеграційної події
            enqueue_task_deleted(
                connection=connection,
                user_id=user_id,
                task_id=task_id
            )

    except ForeignKeyViolation:

        raise ConflictError(
            "Task cannot be deleted "
            "because of a resource conflict"
        ) from None
