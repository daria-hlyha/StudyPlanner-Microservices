
"""
Бізнес-логіка типів навчальних занять дисципліни.

Забезпечує перевірку власності, захист від дублювання
та цілісність запланованих навчальних занять.
"""

from uuid import UUID

from psycopg.errors import ForeignKeyViolation

from database import get_connection

from dependencies import PaginationParams

from exceptions import (
    ConflictError,
    NotFoundError
)

from repositories import subjects as subjects_repository

from repositories import subject_class_types as repository

from schemas.subject_class_types import (
    SubjectClassTypeCreate,
    SubjectClassTypeUpdate,
    SubjectClassTypeResponse,
    SubjectClassTypeListResponse
)

from services.common import (
    require_resource,
    get_update_data,
    write_transaction
)


# ==========================================================
# 1. СТВОРЕННЯ ТИПУ ЗАНЯТТЯ
# ==========================================================

def create_subject_class_type(
    user_id: UUID,
    subject_id: UUID,
    data: SubjectClassTypeCreate
) -> SubjectClassTypeResponse:
    """Створення налаштування для власної дисципліни."""

    with write_transaction(user_id) as connection:

        subject = subjects_repository.get_subject(
            connection=connection,
            user_id=user_id,
            subject_id=subject_id
        )

        require_resource(
            subject,
            "Subject not found"
        )

        result = repository.create_subject_class_type(
            connection=connection,
            user_id=user_id,
            subject_id=subject_id,
            class_type=data.class_type,
            total_classes=data.total_classes
        )

        if result is None:

            raise ConflictError(
                "Class type is already configured "
                "for this subject"
            )

        response = SubjectClassTypeResponse.model_validate(
            result
        )

    return response


# ==========================================================
# 2. ОТРИМАННЯ СПИСКУ ТИПІВ ЗАНЯТЬ
# ==========================================================

def list_subject_class_types(
    user_id: UUID,
    subject_id: UUID,
    pagination: PaginationParams
) -> SubjectClassTypeListResponse:
    """Отримання налаштувань власної дисципліни."""

    with get_connection() as connection:

        # Узгодженість результатів COUNT та SELECT
        with connection.cursor() as cursor:

            cursor.execute("""
                SET TRANSACTION
                ISOLATION LEVEL REPEATABLE READ,
                READ ONLY
            """)

        subject = subjects_repository.get_subject(
            connection=connection,
            user_id=user_id,
            subject_id=subject_id
        )

        require_resource(
            subject,
            "Subject not found"
        )

        items, total = repository.list_subject_class_types(
            connection=connection,
            user_id=user_id,
            subject_id=subject_id,
            limit=pagination.limit,
            offset=pagination.offset
        )

        response = SubjectClassTypeListResponse(
            items=items,
            total=total,
            limit=pagination.limit,
            offset=pagination.offset
        )

    return response


# ==========================================================
# 3. ОТРИМАННЯ ОКРЕМОГО ТИПУ ЗАНЯТТЯ
# ==========================================================

def get_subject_class_type(
    user_id: UUID,
    subject_id: UUID,
    class_type: str
) -> SubjectClassTypeResponse:
    """Отримання налаштування конкретного типу заняття."""

    with get_connection() as connection:

        result = repository.get_subject_class_type(
            connection=connection,
            user_id=user_id,
            subject_id=subject_id,
            class_type=class_type
        )

        result = require_resource(
            result,
            "Subject class type not found"
        )

        response = SubjectClassTypeResponse.model_validate(
            result
        )

    return response


# ==========================================================
# 4. ОНОВЛЕННЯ КІЛЬКОСТІ НАВЧАЛЬНИХ ЗАНЯТЬ
# ==========================================================

def update_subject_class_type(
    user_id: UUID,
    subject_id: UUID,
    class_type: str,
    data: SubjectClassTypeUpdate
) -> SubjectClassTypeResponse:
    """Оновлення кількості з перевіркою наявних занять."""

    update_data = get_update_data(data)

    total_classes = update_data["total_classes"]

    with write_transaction(user_id) as connection:

        current = repository.get_subject_class_type(
            connection=connection,
            user_id=user_id,
            subject_id=subject_id,
            class_type=class_type
        )

        require_resource(
            current,
            "Subject class type not found"
        )

        # Якщо кількість визначена,
        # перевіряємо номери наявних занять
        if total_classes is not None:

            max_class_number = repository.get_max_class_number(
                connection=connection,
                user_id=user_id,
                subject_id=subject_id,
                class_type=class_type
            )

            if (
                max_class_number is not None
                and total_classes < max_class_number
            ):

                raise ConflictError(
                    "Total classes cannot be less "
                    "than the highest scheduled class number"
                )

        result = repository.update_subject_class_type(
            connection=connection,
            user_id=user_id,
            subject_id=subject_id,
            class_type=class_type,
            total_classes=total_classes
        )

        result = require_resource(
            result,
            "Subject class type not found"
        )

        response = SubjectClassTypeResponse.model_validate(
            result
        )

    return response


# ==========================================================
# 5. ВИДАЛЕННЯ ТИПУ НАВЧАЛЬНОГО ЗАНЯТТЯ
# ==========================================================

def delete_subject_class_type(
    user_id: UUID,
    subject_id: UUID,
    class_type: str
) -> None:
    """Видалення типу за відсутності залежних занять."""

    try:

        with write_transaction(user_id) as connection:

            current = repository.get_subject_class_type(
                connection=connection,
                user_id=user_id,
                subject_id=subject_id,
                class_type=class_type
            )

            require_resource(
                current,
                "Subject class type not found"
            )

            has_dependencies = repository.has_scheduled_classes(
                connection=connection,
                user_id=user_id,
                subject_id=subject_id,
                class_type=class_type
            )

            if has_dependencies:

                raise ConflictError(
                    "Class type cannot be deleted "
                    "because it has scheduled classes"
                )

            deleted = repository.delete_subject_class_type(
                connection=connection,
                user_id=user_id,
                subject_id=subject_id,
                class_type=class_type
            )

            if not deleted:

                raise NotFoundError(
                    "Subject class type not found"
                )

    except ForeignKeyViolation:

        raise ConflictError(
            "Class type cannot be deleted "
            "because it has scheduled classes"
        ) from None
