
"""
Бізнес-логіка навчальних планів Study Plan Service.

Модуль забезпечує управління навчальними планами,
перевірку дат, власників та транзакцій.
"""

from uuid import UUID

from database import get_connection

from dependencies import PaginationParams

from repositories import plans as repository

from schemas.plans import (
    PlanCreate,
    PlanUpdate,
    PlanResponse,
    PlanListResponse,
    PlanStructureResponse,
    SharedPlanPermissions,
    SharedPlanResponse,
    SharedPlanListResponse
)

from services.common import (
    require_resource,
    get_update_data,
    validate_date_range,
    write_transaction
)


from acl_client import (
    list_shared_plan_access,
    check_resource_access
)


from services.plan_access import require_plan_view

from services.integration_events import (
    enqueue_module_deleted,
    enqueue_plan_deleted
)

from psycopg.errors import ForeignKeyViolation

from exceptions import (
    ConflictError,
    NotFoundError
)

# ==========================================================
# 1. СТВОРЕННЯ НАВЧАЛЬНОГО ПЛАНУ
# ==========================================================

def create_plan(
    user_id: UUID,
    data: PlanCreate
) -> PlanResponse:

    # Перевірка початкової та кінцевої дат
    validate_date_range(
        data.start_date,
        data.end_date
    )

    with write_transaction(user_id) as connection:

        plan = repository.create_plan(
            connection=connection,
            user_id=user_id,
            data=data.model_dump()
        )

        result = PlanResponse.model_validate(plan)

    return result


# ==========================================================
# 2. ОТРИМАННЯ СПИСКУ ПЛАНІВ
# ==========================================================

def list_plans(
    user_id: UUID,
    pagination: PaginationParams,
    search: str | None = None,
    plan_type: str | None = None
) -> PlanListResponse:

    with get_connection() as connection:

        # Узгоджений знімок даних для COUNT та SELECT
        with connection.cursor() as cursor:

            cursor.execute("""
                SET TRANSACTION
                ISOLATION LEVEL REPEATABLE READ,
                READ ONLY
            """)

        items, total = repository.list_plans(
            connection=connection,
            user_id=user_id,
            limit=pagination.limit,
            offset=pagination.offset,
            search=search,
            plan_type=plan_type
        )

        result = PlanListResponse(
            items=items,
            total=total,
            limit=pagination.limit,
            offset=pagination.offset
        )

    return result


# ==========================================================
# 3. ОТРИМАННЯ ОКРЕМОГО ПЛАНУ
# ==========================================================


def get_plan(
    user_id: UUID,
    plan_id: UUID,
    token: str | None = None
) -> PlanResponse:

    with get_connection() as connection:

        # Перевірка права перегляду навчального плану
        access = require_plan_view(
            connection=connection,
            user_id=user_id,
            plan_id=plan_id,
            token=token
        )

        # Отримання плану за фактичним власником
        plan = repository.get_plan(
            connection=connection,
            user_id=access.owner_id,
            plan_id=plan_id
        )

        plan = require_resource(
            plan,
            "Study plan not found"
        )

        result = PlanResponse.model_validate(plan)

    return result

# ==========================================================
# 4. ЧАСТКОВЕ ОНОВЛЕННЯ ПЛАНУ
# ==========================================================

def update_plan(
    user_id: UUID,
    plan_id: UUID,
    data: PlanUpdate
) -> PlanResponse:

    update_data = get_update_data(data)

    with write_transaction(user_id) as connection:

        # Отримання поточного стану плану
        current_plan = repository.get_plan(
            connection=connection,
            user_id=user_id,
            plan_id=plan_id
        )

        current_plan = require_resource(
            current_plan,
            "Study plan not found"
        )

        # Визначення кінцевого стану дат
        start_date = update_data.get(
            "start_date",
            current_plan["start_date"]
        )

        end_date = update_data.get(
            "end_date",
            current_plan["end_date"]
        )

        # Перевірка дат після оновлення
        validate_date_range(
            start_date,
            end_date
        )

        updated_plan = repository.update_plan(
            connection=connection,
            user_id=user_id,
            plan_id=plan_id,
            data=update_data
        )

        updated_plan = require_resource(
            updated_plan,
            "Study plan not found"
        )

        result = PlanResponse.model_validate(
            updated_plan
        )

    return result



# ==========================================================
# 5. БЕЗПЕЧНЕ ВИДАЛЕННЯ НАВЧАЛЬНОГО ПЛАНУ
# ==========================================================

def delete_plan(
    user_id: UUID,
    plan_id: UUID
) -> None:

    try:

        with write_transaction(user_id) as connection:

            # Перевірка існування та власності плану
            plan = repository.get_plan(
                connection=connection,
                user_id=user_id,
                plan_id=plan_id
            )

            require_resource(
                plan,
                "Study plan not found"
            )

            # Отримання модулів перед видаленням плану
            modules = repository.get_plan_modules(
                connection=connection,
                user_id=user_id,
                plan_id=plan_id
            )

            # Видалення залежних ресурсів
            repository.delete_plan_resources(
                connection=connection,
                user_id=user_id,
                plan_id=plan_id
            )

            # Видалення навчальних модулів
            repository.delete_plan_modules(
                connection=connection,
                user_id=user_id,
                plan_id=plan_id
            )

            # Видалення навчального плану
            deleted = repository.delete_plan(
                connection=connection,
                user_id=user_id,
                plan_id=plan_id
            )

            if not deleted:

                raise NotFoundError(
                    "Study plan not found"
                )

            # Збереження подій видалення модулів
            for module in modules:

                enqueue_module_deleted(
                    connection=connection,
                    user_id=user_id,
                    plan_id=plan_id,
                    module_id=module["id"]
                )

            # Збереження події видалення плану
            enqueue_plan_deleted(
                connection=connection,
                user_id=user_id,
                plan_id=plan_id
            )

    except ForeignKeyViolation:

        raise ConflictError(
            "Study plan cannot be deleted because "
            "it is associated with other resources"
        ) from None


# ==========================================================
# 6. ОТРИМАННЯ ПОВНОЇ СТРУКТУРИ НАВЧАЛЬНОГО ПЛАНУ
# ==========================================================

def get_plan_structure(
    user_id: UUID,
    plan_id: UUID,
    token: str | None = None
) -> PlanStructureResponse:
    """Отримання навчального плану та його пов'язаних ресурсів."""

    with get_connection() as connection:

        # Усі запити повинні використовувати
        # один узгоджений знімок даних
        with connection.cursor() as cursor:

            cursor.execute("""
                SET TRANSACTION
                ISOLATION LEVEL REPEATABLE READ,
                READ ONLY
            """)

        # 1. Перевірка права перегляду навчального плану
        access = require_plan_view(
            connection=connection,
            user_id=user_id,
            plan_id=plan_id,
            token=token
        )

        # Фактичний власник навчального плану
        owner_id = access.owner_id

        # 2. Отримання навчального плану
        plan = repository.get_plan(
            connection=connection,
            user_id=owner_id,
            plan_id=plan_id
        )

        plan = require_resource(
            plan,
            "Study plan not found"
        )

        # 3. Отримання пов'язаних дисциплін
        subjects = repository.get_plan_subjects(
            connection=connection,
            user_id=owner_id,
            plan_id=plan_id
        )

        # 4. Отримання навчальних модулів
        modules = repository.get_plan_modules(
            connection=connection,
            user_id=owner_id,
            plan_id=plan_id
        )

        # 5. Отримання навчальних завдань
        tasks = repository.get_plan_tasks(
            connection=connection,
            user_id=owner_id,
            plan_id=plan_id
        )

        # 6. Отримання навчальних сесій
        sessions = repository.get_plan_sessions(
            connection=connection,
            user_id=owner_id,
            plan_id=plan_id
        )

        # 7. Отримання важливих подій
        events = repository.get_plan_events(
            connection=connection,
            user_id=owner_id,
            plan_id=plan_id
        )

        # 8. Формування структурованої відповіді
        result = PlanStructureResponse(
            plan=plan,
            subjects=subjects,
            modules=modules,
            tasks=tasks,
            sessions=sessions,
            events=events
        )

    return result


# ==========================================================
# 7. ОТРИМАННЯ СПІЛЬНИХ НАВЧАЛЬНИХ ПЛАНІВ
# ==========================================================

def list_shared_plans(
    user_id: UUID,
    token: str,
    pagination: PaginationParams,
    search: str | None = None,
    plan_type: str | None = None
) -> SharedPlanListResponse:
    """Отримання навчальних планів зі спільним доступом."""

    # 1. Отримання списку дозволів від Auth Service

    shared_access = list_shared_plan_access(
        token=token,
        user_id=user_id
    )

    items = []

    with get_connection() as connection:

        # 2. Узгоджений знімок даних PostgreSQL

        with connection.cursor() as cursor:

            cursor.execute("""
                SET TRANSACTION
                ISOLATION LEVEL REPEATABLE READ,
                READ ONLY
            """)

        # 3. Перевірка кожного отриманого дозволу

        for grant in shared_access:

            plan_id = grant.resource_id

            # Отримання фактичного власника плану

            owner_id = repository.get_plan_owner_id(
                connection=connection,
                plan_id=plan_id
            )

            # Пропускаємо видалені або неіснуючі плани

            if owner_id is None:
                continue

            # Власний план не належить до спільних

            if owner_id == user_id:
                continue

            # Перевірка відповідності фактичного власника
            # власнику, зазначеному в дозволі ACL

            if owner_id != grant.owner_id:
                continue

            # 4. Перевірка актуальних прав доступу

            permissions = check_resource_access(
                resource_id=plan_id,
                user_id=user_id,
                owner_id=owner_id
            )

            if not permissions.can_view:
                continue

            if permissions.role != grant.role:
                continue

            # 5. Отримання даних навчального плану

            plan = repository.get_plan(
                connection=connection,
                user_id=owner_id,
                plan_id=plan_id
            )

            if plan is None:
                continue

            # 6. Фільтрація за назвою

            if search is not None:

                if search.casefold() not in plan["title"].casefold():
                    continue

            # 7. Фільтрація за типом плану

            if plan_type is not None:

                if plan["plan_type"] != plan_type:
                    continue

            # 8. Формування відповіді

            plan_data = PlanResponse.model_validate(
                plan
            )

            item = SharedPlanResponse(
                **plan_data.model_dump(),

                access_id=grant.access_id,

                permissions=SharedPlanPermissions(
                    role=permissions.role,
                    can_view=True,
                    can_comment=permissions.can_comment,
                    can_edit=False
                )
            )

            items.append(item)

    # 9. Сортування навчальних планів

    items.sort(
        key=lambda item: (
            item.created_at,
            str(item.id)
        ),
        reverse=True
    )

    # 10. Пагінація після перевірки доступу

    total = len(items)

    start = pagination.offset
    end = start + pagination.limit

    return SharedPlanListResponse(
        items=items[start:end],
        total=total,
        limit=pagination.limit,
        offset=pagination.offset
    )
