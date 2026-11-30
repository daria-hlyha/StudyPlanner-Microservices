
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
    PlanStructureResponse
)

from services.common import (
    require_resource,
    get_update_data,
    validate_date_range,
    write_transaction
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
    plan_id: UUID
) -> PlanResponse:

    with get_connection() as connection:

        plan = repository.get_plan(
            connection=connection,
            user_id=user_id,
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
    """Видалення плану зі збереженням навчальних ресурсів."""

    try:

        with write_transaction(user_id) as connection:

            # 1. Перевірка існування та власника плану
            plan = repository.get_plan(
                connection=connection,
                user_id=user_id,
                plan_id=plan_id
            )

            require_resource(
                plan,
                "Study plan not found"
            )

            # 2. Відокремлення завдань від модулів
            repository.detach_module_tasks(
                connection=connection,
                user_id=user_id,
                plan_id=plan_id
            )

            # 3. Відокремлення прямих зв'язків ресурсів
            repository.detach_plan_resources(
                connection=connection,
                user_id=user_id,
                plan_id=plan_id
            )

            # 4. Видалення модулів навчального плану
            repository.delete_plan_modules(
                connection=connection,
                user_id=user_id,
                plan_id=plan_id
            )

            # 5. Видалення самого навчального плану
            deleted = repository.delete_plan(
                connection=connection,
                user_id=user_id,
                plan_id=plan_id
            )

            if not deleted:

                raise NotFoundError(
                    "Study plan not found"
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
    plan_id: UUID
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

        # 1. Отримання та перевірка навчального плану
        plan = repository.get_plan(
            connection=connection,
            user_id=user_id,
            plan_id=plan_id
        )

        plan = require_resource(
            plan,
            "Study plan not found"
        )

        # 2. Отримання пов'язаних дисциплін
        subjects = repository.get_plan_subjects(
            connection=connection,
            user_id=user_id,
            plan_id=plan_id
        )

        # 3. Отримання навчальних модулів
        modules = repository.get_plan_modules(
            connection=connection,
            user_id=user_id,
            plan_id=plan_id
        )

        # 4. Отримання навчальних завдань
        tasks = repository.get_plan_tasks(
            connection=connection,
            user_id=user_id,
            plan_id=plan_id
        )

        # 5. Отримання навчальних сесій
        sessions = repository.get_plan_sessions(
            connection=connection,
            user_id=user_id,
            plan_id=plan_id
        )

        # 6. Отримання важливих подій
        events = repository.get_plan_events(
            connection=connection,
            user_id=user_id,
            plan_id=plan_id
        )

        # 7. Формування структурованої відповіді
        result = PlanStructureResponse(
            plan=plan,
            subjects=subjects,
            modules=modules,
            tasks=tasks,
            sessions=sessions,
            events=events
        )

    return result
