
"""
Бізнес-логіка зв'язків навчальних планів із дисциплінами.

Забезпечує перевірку власності,
захист від дублювання та цілісність ресурсів.
"""

from uuid import UUID

from psycopg.errors import ForeignKeyViolation

from database import get_connection

from dependencies import PaginationParams

from exceptions import (
    ConflictError,
    NotFoundError
)

from repositories import plans as plans_repository
from repositories import subjects as subjects_repository
from repositories import plan_subjects as repository

from schemas.plan_subjects import (
    PlanSubjectResponse,
    PlanSubjectListResponse
)

from services.common import (
    require_resource,
    write_transaction
)

from services.plan_access import require_plan_view

# ==========================================================
# 1. ОТРИМАННЯ ДИСЦИПЛІН НАВЧАЛЬНОГО ПЛАНУ
# ==========================================================


def list_plan_subjects(
    user_id: UUID,
    plan_id: UUID,
    pagination: PaginationParams,
    token: str | None = None
) -> PlanSubjectListResponse:

    with get_connection() as connection:

        # Єдиний узгоджений знімок даних
        with connection.cursor() as cursor:

            cursor.execute("""
                SET TRANSACTION
                ISOLATION LEVEL REPEATABLE READ,
                READ ONLY
            """)

        # Перевірка права перегляду навчального плану
        access = require_plan_view(
            connection=connection,
            user_id=user_id,
            plan_id=plan_id,
            token=token
        )

        # Отримання дисциплін дозволеного плану
        items, total = repository.list_plan_subjects(
            connection=connection,
            user_id=access.owner_id,
            plan_id=plan_id,
            limit=pagination.limit,
            offset=pagination.offset
        )

        result = PlanSubjectListResponse(
            items=items,
            total=total,
            limit=pagination.limit,
            offset=pagination.offset
        )

    return result


# ==========================================================
# 2. ДОДАВАННЯ ДИСЦИПЛІНИ ДО НАВЧАЛЬНОГО ПЛАНУ
# ==========================================================

def add_plan_subject(
    user_id: UUID,
    plan_id: UUID,
    subject_id: UUID
) -> PlanSubjectResponse:

    with write_transaction(user_id) as connection:

        # Перевірка власника навчального плану
        plan = plans_repository.get_plan(
            connection=connection,
            user_id=user_id,
            plan_id=plan_id
        )

        require_resource(
            plan,
            "Study plan not found"
        )

        # Перевірка власника навчальної дисципліни
        subject = subjects_repository.get_subject(
            connection=connection,
            user_id=user_id,
            subject_id=subject_id
        )

        subject = require_resource(
            subject,
            "Subject not found"
        )

        # Створення зв'язку
        created = repository.add_plan_subject(
            connection=connection,
            user_id=user_id,
            plan_id=plan_id,
            subject_id=subject_id
        )

        # Захист від повторного додавання
        if not created:

            raise ConflictError(
                "Subject is already assigned "
                "to this study plan"
            )

        # Формування відповіді лише з необхідних полів
        result = PlanSubjectResponse(
            id=subject["id"],
            name=subject["name"],
            short_name=subject["short_name"],
            academic_year=subject["academic_year"],
            semester=subject["semester"],
            assessment_type=subject["assessment_type"]
        )

    return result


# ==========================================================
# 3. ВИДАЛЕННЯ ДИСЦИПЛІНИ З НАВЧАЛЬНОГО ПЛАНУ
# ==========================================================

def delete_plan_subject(
    user_id: UUID,
    plan_id: UUID,
    subject_id: UUID
) -> None:

    try:

        with write_transaction(user_id) as connection:

            # Перевірка власника навчального плану
            plan = plans_repository.get_plan(
                connection=connection,
                user_id=user_id,
                plan_id=plan_id
            )

            require_resource(
                plan,
                "Study plan not found"
            )

            # Перевірка власника дисципліни
            subject = subjects_repository.get_subject(
                connection=connection,
                user_id=user_id,
                subject_id=subject_id
            )

            require_resource(
                subject,
                "Subject not found"
            )

            # Перевірка існування зв'язку
            exists = repository.plan_subject_exists(
                connection=connection,
                user_id=user_id,
                plan_id=plan_id,
                subject_id=subject_id
            )

            if not exists:

                raise NotFoundError(
                    "Subject is not assigned "
                    "to this study plan"
                )

            # Перевірка залежних ресурсів
            has_dependencies = (
                repository.has_plan_subject_dependencies(
                    connection=connection,
                    user_id=user_id,
                    plan_id=plan_id,
                    subject_id=subject_id
                )
            )

            if has_dependencies:

                raise ConflictError(
                    "Subject cannot be removed "
                    "because it has related "
                    "resources in this study plan"
                )

            # Видалення лише зв'язку
            deleted = repository.delete_plan_subject(
                connection=connection,
                user_id=user_id,
                plan_id=plan_id,
                subject_id=subject_id
            )

            if not deleted:

                raise NotFoundError(
                    "Subject is not assigned "
                    "to this study plan"
                )

    except ForeignKeyViolation:

        raise ConflictError(
            "Subject cannot be removed "
            "because it has related "
            "resources in this study plan"
        ) from None
