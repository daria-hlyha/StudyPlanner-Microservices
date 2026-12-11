
"""
Бізнес-логіка навчальних дисциплін Study Plan Service.

Модуль забезпечує управління дисциплінами,
перевірку ресурсів та управління транзакціями.
"""

from uuid import UUID

from psycopg.errors import ForeignKeyViolation

from database import get_connection

from dependencies import PaginationParams

from exceptions import (
    ConflictError,
    NotFoundError
)

from repositories import subjects as repository

from schemas.subjects import (
    SubjectCreate,
    SubjectUpdate,
    SubjectResponse,
    SubjectListResponse
)

from services.common import (
    require_resource,
    get_update_data,
    write_transaction
)

from services.integration_events import (
    enqueue_task_deleted,
    enqueue_module_deleted
)



# ==========================================================
# 1. СТВОРЕННЯ ДИСЦИПЛІНИ
# ==========================================================

def create_subject(
    user_id: UUID,
    data: SubjectCreate
) -> SubjectResponse:
    """Створення навчальної дисципліни користувача."""

    with write_transaction(user_id) as connection:

        subject = repository.create_subject(
            connection=connection,
            user_id=user_id,
            data=data.model_dump()
        )

        result = SubjectResponse.model_validate(
            subject
        )

    return result


# ==========================================================
# 2. ОТРИМАННЯ СПИСКУ ДИСЦИПЛІН
# ==========================================================

def list_subjects(
    user_id: UUID,
    pagination: PaginationParams,
    search: str | None = None,
    academic_year: str | None = None,
    semester: int | None = None,
    assessment_type: str | None = None
) -> SubjectListResponse:
    """Отримання списку дисциплін поточного користувача."""

    with get_connection() as connection:

        # COUNT та SELECT повинні використовувати
        # один узгоджений знімок даних
        with connection.cursor() as cursor:

            cursor.execute("""
                SET TRANSACTION
                ISOLATION LEVEL REPEATABLE READ,
                READ ONLY
            """)

        items, total = repository.list_subjects(
            connection=connection,
            user_id=user_id,
            limit=pagination.limit,
            offset=pagination.offset,
            search=search,
            academic_year=academic_year,
            semester=semester,
            assessment_type=assessment_type
        )

        result = SubjectListResponse(
            items=items,
            total=total,
            limit=pagination.limit,
            offset=pagination.offset
        )

    return result


# ==========================================================
# 3. ОТРИМАННЯ ОКРЕМОЇ ДИСЦИПЛІНИ
# ==========================================================

def get_subject(
    user_id: UUID,
    subject_id: UUID
) -> SubjectResponse:
    """Отримання інформації про власну дисципліну."""

    with get_connection() as connection:

        subject = repository.get_subject(
            connection=connection,
            user_id=user_id,
            subject_id=subject_id
        )

        subject = require_resource(
            subject,
            "Subject not found"
        )

        result = SubjectResponse.model_validate(
            subject
        )

    return result


# ==========================================================
# 4. ЧАСТКОВЕ ОНОВЛЕННЯ ДИСЦИПЛІНИ
# ==========================================================

def update_subject(
    user_id: UUID,
    subject_id: UUID,
    data: SubjectUpdate
) -> SubjectResponse:
    """Часткове оновлення власної навчальної дисципліни."""

    update_data = get_update_data(data)

    with write_transaction(user_id) as connection:

        subject = repository.update_subject(
            connection=connection,
            user_id=user_id,
            subject_id=subject_id,
            data=update_data
        )

        subject = require_resource(
            subject,
            "Subject not found"
        )

        result = SubjectResponse.model_validate(
            subject
        )

    return result


# ==========================================================
# 5. ВИДАЛЕННЯ ДИСЦИПЛІНИ
# ==========================================================


def delete_subject(
    user_id: UUID,
    subject_id: UUID
) -> None:

    """Видалення дисципліни з урахуванням зв'язків БД."""

    try:

        with write_transaction(user_id) as connection:

            # Отримання завдань до їх видалення
            task_ids = repository.get_subject_task_ids(
                connection=connection,
                user_id=user_id,
                subject_id=subject_id
            )

            # Отримання модулів до їх видалення
            modules = repository.get_subject_modules(
                connection=connection,
                user_id=user_id,
                subject_id=subject_id
            )

            # Видалення дисципліни та залежних ресурсів
            deleted = repository.delete_subject(
                connection=connection,
                user_id=user_id,
                subject_id=subject_id
            )

            if not deleted:

                raise NotFoundError(
                    "Subject not found"
                )

            # Збереження подій видалення завдань
            for task_id in task_ids:

                enqueue_task_deleted(
                    connection=connection,
                    user_id=user_id,
                    task_id=task_id
                )

            # Збереження подій видалення модулів
            for module in modules:

                enqueue_module_deleted(
                    connection=connection,
                    user_id=user_id,
                    plan_id=module["plan_id"],
                    module_id=module["id"]
                )

    except ForeignKeyViolation:

        raise ConflictError(
            "Subject cannot be deleted because "
            "it is associated with other resources"
        ) from None
