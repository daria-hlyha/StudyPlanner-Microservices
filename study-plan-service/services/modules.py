
"""
Бізнес-логіка навчальних модулів Study Plan Service.

Забезпечує перевірку власності, предметних зв'язків,
послідовності модулів та безпечного видалення.
"""

from uuid import UUID

from psycopg.errors import (
    ForeignKeyViolation,
    UniqueViolation
)

from database import get_connection

from dependencies import PaginationParams

from exceptions import (
    BadRequestError,
    ConflictError,
    NotFoundError
)

from repositories import plans as plans_repository
from repositories import subjects as subjects_repository
from repositories import plan_subjects as plan_subjects_repository
from repositories import modules as repository

from schemas.modules import (
    ModuleCreate,
    ModuleUpdate,
    ModuleReorder,
    ModuleResponse,
    ModuleListResponse
)

from services.common import (
    require_resource,
    get_update_data,
    write_transaction
)

from services.plan_access import require_plan_view
from services.integration_events import enqueue_module_deleted

MAX_POSITION = 32767


# ==========================================================
# 1. ПЕРЕВІРКА КОНТЕКСТУ НАВЧАЛЬНОГО МОДУЛЯ
# ==========================================================

def validate_module_context(
    connection,
    user_id: UUID,
    plan_id: UUID,
    subject_id: UUID | None
) -> None:

    # Перевірка навчального плану
    plan = plans_repository.get_plan(
        connection=connection,
        user_id=user_id,
        plan_id=plan_id
    )

    require_resource(
        plan,
        "Study plan not found"
    )

    # Для загального модуля дисципліна не потрібна
    if subject_id is None:

        return

    # Перевірка навчальної дисципліни
    subject = subjects_repository.get_subject(
        connection=connection,
        user_id=user_id,
        subject_id=subject_id
    )

    require_resource(
        subject,
        "Subject not found"
    )

    # Дисципліна повинна бути додана до плану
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
# 2. СТВОРЕННЯ НАВЧАЛЬНОГО МОДУЛЯ
# ==========================================================

def create_module(
    user_id: UUID,
    data: ModuleCreate
) -> ModuleResponse:

    try:

        with write_transaction(user_id) as connection:

            validate_module_context(
                connection=connection,
                user_id=user_id,
                plan_id=data.plan_id,
                subject_id=data.subject_id
            )

            # Отримання модулів відповідної групи
            modules = repository.get_module_group(
                connection=connection,
                user_id=user_id,
                plan_id=data.plan_id,
                subject_id=data.subject_id
            )

            if len(modules) >= MAX_POSITION:

                raise ConflictError(
                    "Maximum number of modules reached"
                )

            # Нормалізація позицій у групі
            repository.reorder_modules(
                connection=connection,
                user_id=user_id,
                plan_id=data.plan_id,
                subject_id=data.subject_id,
                module_ids=[
                    module["id"]
                    for module in modules
                ]
            )

            # Новий модуль додається в кінець групи
            position = len(modules) + 1

            result = repository.create_module(
                connection=connection,
                user_id=user_id,
                data=data.model_dump(),
                position=position
            )

            result = require_resource(
                result,
                "Study plan not found"
            )

            response = ModuleResponse.model_validate(
                result
            )

    except (ForeignKeyViolation, UniqueViolation):

        raise ConflictError(
            "Module cannot be created "
            "because of a resource conflict"
        ) from None

    return response


# ==========================================================
# 3. ОТРИМАННЯ СПИСКУ МОДУЛІВ
# ==========================================================


def list_modules(
    user_id: UUID,
    pagination: PaginationParams,
    plan_id: UUID | None = None,
    subject_id: UUID | None = None,
    search: str | None = None,
    token: str | None = None
) -> ModuleListResponse:

    with get_connection() as connection:

        with connection.cursor() as cursor:

            cursor.execute("""
                SET TRANSACTION
                ISOLATION LEVEL REPEATABLE READ,
                READ ONLY
            """)

        # За замовчуванням отримуємо лише власні модулі
        owner_id = user_id

        # Перевірка доступу до конкретного плану
        if plan_id is not None:

            access = require_plan_view(
                connection=connection,
                user_id=user_id,
                plan_id=plan_id,
                token=token
            )

            owner_id = access.owner_id

        # Перевірка дисципліни
        if subject_id is not None:

            # Для спільного плану дисципліна повинна
            # належати саме цьому плану
            if owner_id != user_id:

                assigned = (
                    plan_subjects_repository.plan_subject_exists(
                        connection=connection,
                        user_id=owner_id,
                        plan_id=plan_id,
                        subject_id=subject_id
                    )
                )

                if not assigned:
                    raise NotFoundError(
                        "Subject not found"
                    )

            subject = subjects_repository.get_subject(
                connection=connection,
                user_id=owner_id,
                subject_id=subject_id
            )

            require_resource(
                subject,
                "Subject not found"
            )

        # Отримання лише дозволених модулів
        items, total = repository.list_modules(
            connection=connection,
            user_id=owner_id,
            limit=pagination.limit,
            offset=pagination.offset,
            plan_id=plan_id,
            subject_id=subject_id,
            search=search
        )

        response = ModuleListResponse(
            items=items,
            total=total,
            limit=pagination.limit,
            offset=pagination.offset
        )

    return response


# ==========================================================
# 4. ОТРИМАННЯ ОКРЕМОГО МОДУЛЯ
# ==========================================================


def get_module(
    user_id: UUID,
    module_id: UUID,
    token: str | None = None
) -> ModuleResponse:

    with get_connection() as connection:

        # Узгоджений знімок даних
        with connection.cursor() as cursor:

            cursor.execute("""
                SET TRANSACTION
                ISOLATION LEVEL REPEATABLE READ,
                READ ONLY
            """)

        # 1. Визначення фактичного навчального плану
        plan_id = repository.get_module_plan_id(
            connection=connection,
            module_id=module_id
        )

        if plan_id is None:
            raise NotFoundError(
                "Study module not found"
            )

        # 2. Перевірка права перегляду плану
        access = require_plan_view(
            connection=connection,
            user_id=user_id,
            plan_id=plan_id,
            token=token
        )

        # 3. Отримання модуля за фактичним власником
        result = repository.get_module(
            connection=connection,
            user_id=access.owner_id,
            module_id=module_id
        )

        result = require_resource(
            result,
            "Study module not found"
        )

        response = ModuleResponse.model_validate(
            result
        )

    return response


# ==========================================================
# 5. ЧАСТКОВЕ ОНОВЛЕННЯ
# ==========================================================

def update_module(
    user_id: UUID,
    module_id: UUID,
    data: ModuleUpdate
) -> ModuleResponse:

    update_data = get_update_data(data)

    with write_transaction(user_id) as connection:

        result = repository.update_module(
            connection=connection,
            user_id=user_id,
            module_id=module_id,
            data=update_data
        )

        result = require_resource(
            result,
            "Study module not found"
        )

        response = ModuleResponse.model_validate(
            result
        )

    return response


# ==========================================================
# 6. ЗМІНА ПОРЯДКУ МОДУЛІВ
# ==========================================================

def reorder_modules(
    user_id: UUID,
    data: ModuleReorder
) -> list[ModuleResponse]:

    try:

        with write_transaction(user_id) as connection:

            validate_module_context(
                connection=connection,
                user_id=user_id,
                plan_id=data.plan_id,
                subject_id=data.subject_id
            )

            current_modules = repository.get_module_group(
                connection=connection,
                user_id=user_id,
                plan_id=data.plan_id,
                subject_id=data.subject_id
            )

            current_ids = {
                module["id"]
                for module in current_modules
            }

            requested_ids = set(data.module_ids)

            # Не допускаємо неповного переліку,
            # сторонніх або неіснуючих модулів
            if current_ids != requested_ids:

                raise BadRequestError(
                    "Module identifiers must match "
                    "all modules in the selected group"
                )

            repository.reorder_modules(
                connection=connection,
                user_id=user_id,
                plan_id=data.plan_id,
                subject_id=data.subject_id,
                module_ids=data.module_ids
            )

            updated_modules = repository.get_module_group(
                connection=connection,
                user_id=user_id,
                plan_id=data.plan_id,
                subject_id=data.subject_id
            )

            response = [
                ModuleResponse.model_validate(module)
                for module in updated_modules
            ]

    except UniqueViolation:

        raise ConflictError(
            "Module positions conflict"
        ) from None

    return response


# ==========================================================
# 7. БЕЗПЕЧНЕ ВИДАЛЕННЯ МОДУЛЯ
# ==========================================================


def delete_module(
    user_id: UUID,
    module_id: UUID
) -> None:

    try:

        with write_transaction(user_id) as connection:

            # Перевірка існування та власності модуля
            module = repository.get_module(
                connection=connection,
                user_id=user_id,
                module_id=module_id
            )

            module = require_resource(
                module,
                "Study module not found"
            )

            plan_id = module["plan_id"]
            subject_id = module["subject_id"]

            # Видалення залежних завдань та ресурсів
            repository.delete_module_tasks(
                connection=connection,
                user_id=user_id,
                module_id=module_id
            )

            # Видалення модуля
            deleted = repository.delete_module(
                connection=connection,
                user_id=user_id,
                module_id=module_id
            )

            if not deleted:

                raise NotFoundError(
                    "Study module not found"
                )

            # Отримання модулів, які залишилися
            remaining_modules = repository.get_module_group(
                connection=connection,
                user_id=user_id,
                plan_id=plan_id,
                subject_id=subject_id
            )

            # Відновлення послідовності позицій
            repository.reorder_modules(
                connection=connection,
                user_id=user_id,
                plan_id=plan_id,
                subject_id=subject_id,
                module_ids=[
                    item["id"]
                    for item in remaining_modules
                ]
            )

            # Збереження інтеграційної події
            enqueue_module_deleted(
                connection=connection,
                user_id=user_id,
                plan_id=plan_id,
                module_id=module_id
            )

    except (ForeignKeyViolation, UniqueViolation):

        raise ConflictError(
            "Module cannot be deleted "
            "because of a resource conflict"
        ) from None
