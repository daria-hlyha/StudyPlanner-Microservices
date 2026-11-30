
"""
Бізнес-логіка навчальних занять Study Plan Service.

Перевірка власності, часу, номерів занять,
автоматичне налаштування типів та безпечне видалення.
"""

from datetime import datetime
from typing import Any
from uuid import UUID

from psycopg.errors import ForeignKeyViolation

from database import get_connection

from dependencies import PaginationParams

from exceptions import (
    ConflictError,
    NotFoundError
)

from repositories import subjects as subjects_repository

from repositories import subject_class_types as class_types_repository

from repositories import classes as repository

from schemas.classes import (
    ClassCreate,
    ClassUpdate,
    ClassResponse,
    ClassListResponse
)

from services.common import (
    require_resource,
    get_update_data,
    write_transaction,
    validate_datetime_range,
    to_utc
)


# ==========================================================
# 1. ПЕРЕВІРКА КОНТЕКСТУ НАВЧАЛЬНОГО ЗАНЯТТЯ
# ==========================================================

def validate_class_context(
    connection,
    user_id: UUID,
    data: dict[str, Any]
) -> None:

    subject_id = data["subject_id"]

    class_type = data["class_type"]

    class_number = data.get("class_number")

    # Перевірка існування та власника дисципліни
    subject = subjects_repository.get_subject(
        connection=connection,
        user_id=user_id,
        subject_id=subject_id
    )

    require_resource(
        subject,
        "Subject not found"
    )

    # Перевірка налаштування типу заняття
    configuration = class_types_repository.get_subject_class_type(
        connection=connection,
        user_id=user_id,
        subject_id=subject_id,
        class_type=class_type
    )

    # Автоматичне налаштування відсутнього типу
    if configuration is None:

        configuration = class_types_repository.create_subject_class_type(
            connection=connection,
            user_id=user_id,
            subject_id=subject_id,
            class_type=class_type,
            total_classes=None
        )

        # Повторне читання у разі конфлікту створення
        if configuration is None:

            configuration = class_types_repository.get_subject_class_type(
                connection=connection,
                user_id=user_id,
                subject_id=subject_id,
                class_type=class_type
            )

        if configuration is None:

            raise ConflictError(
                "Class type configuration unavailable"
            )

    total_classes = configuration["total_classes"]

    # Перевірка номера заняття
    if (
        class_number is not None
        and total_classes is not None
        and class_number > total_classes
    ):

        raise ConflictError(
            "Class number cannot exceed "
            "the configured total classes"
        )


# ==========================================================
# 2. СТВОРЕННЯ НАВЧАЛЬНОГО ЗАНЯТТЯ
# ==========================================================

def create_class(
    user_id: UUID,
    data: ClassCreate
) -> ClassResponse:

    values = data.model_dump()

    # Перевірка та нормалізація часу
    validate_datetime_range(
        values["start_at"],
        values["end_at"]
    )

    values["start_at"] = to_utc(
        values["start_at"]
    )

    values["end_at"] = to_utc(
        values["end_at"]
    )

    try:

        with write_transaction(user_id) as connection:

            validate_class_context(
                connection=connection,
                user_id=user_id,
                data=values
            )

            result = repository.create_class(
                connection=connection,
                user_id=user_id,
                data=values
            )

            result = require_resource(
                result,
                "Subject not found"
            )

            response = ClassResponse.model_validate(
                result
            )

    except ForeignKeyViolation:

        raise ConflictError(
            "Class cannot be created "
            "because of a resource conflict"
        ) from None

    return response


# ==========================================================
# 3. ОТРИМАННЯ СПИСКУ ЗАНЯТЬ
# ==========================================================

def list_classes(
    user_id: UUID,
    pagination: PaginationParams,
    subject_id: UUID | None = None,
    class_type: str | None = None,
    education_format: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    search: str | None = None
) -> ClassListResponse:

    if date_from is not None:

        date_from = to_utc(date_from)

    if date_to is not None:

        date_to = to_utc(date_to)

    if (
        date_from is not None
        and date_to is not None
    ):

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

        # Перевірка власника дисципліни-фільтра
        if subject_id is not None:

            require_resource(
                subjects_repository.get_subject(
                    connection=connection,
                    user_id=user_id,
                    subject_id=subject_id
                ),
                "Subject not found"
            )

        items, total = repository.list_classes(
            connection=connection,
            user_id=user_id,
            limit=pagination.limit,
            offset=pagination.offset,
            subject_id=subject_id,
            class_type=class_type,
            education_format=education_format,
            date_from=date_from,
            date_to=date_to,
            search=search
        )

        response = ClassListResponse(
            items=items,
            total=total,
            limit=pagination.limit,
            offset=pagination.offset
        )

    return response


# ==========================================================
# 4. ОТРИМАННЯ ОКРЕМОГО ЗАНЯТТЯ
# ==========================================================

def get_class(
    user_id: UUID,
    class_id: UUID
) -> ClassResponse:

    with get_connection() as connection:

        result = repository.get_class(
            connection=connection,
            user_id=user_id,
            class_id=class_id
        )

        result = require_resource(
            result,
            "Scheduled class not found"
        )

        response = ClassResponse.model_validate(
            result
        )

    return response


# ==========================================================
# 5. ЧАСТКОВЕ ОНОВЛЕННЯ ЗАНЯТТЯ
# ==========================================================

def update_class(
    user_id: UUID,
    class_id: UUID,
    data: ClassUpdate
) -> ClassResponse:

    update_data = get_update_data(data)

    try:

        with write_transaction(user_id) as connection:

            current = repository.get_class(
                connection=connection,
                user_id=user_id,
                class_id=class_id
            )

            current = require_resource(
                current,
                "Scheduled class not found"
            )

            # Об'єднання старих і нових значень
            merged = {
                **current,
                **update_data
            }

            # Перевірка повного часового інтервалу
            validate_datetime_range(
                merged["start_at"],
                merged["end_at"]
            )

            for field in ("start_at", "end_at"):

                if field in update_data:

                    update_data[field] = to_utc(
                        update_data[field]
                    )

            # Перевірка нового контексту і номера
            if any(
                field in update_data
                for field in (
                    "subject_id",
                    "class_type",
                    "class_number"
                )
            ):

                validate_class_context(
                    connection=connection,
                    user_id=user_id,
                    data=merged
                )

            # Зміна дисципліни може порушити
            # контекст уже пов'язаних подій
            if (
                merged["subject_id"]
                != current["subject_id"]
            ):

                if repository.has_class_events(
                    connection=connection,
                    user_id=user_id,
                    class_id=class_id
                ):

                    raise ConflictError(
                        "Class subject cannot be changed "
                        "because it has related events"
                    )

            result = repository.update_class(
                connection=connection,
                user_id=user_id,
                class_id=class_id,
                data=update_data
            )

            result = require_resource(
                result,
                "Scheduled class not found"
            )

            response = ClassResponse.model_validate(
                result
            )

    except ForeignKeyViolation:

        raise ConflictError(
            "Class cannot be updated "
            "because of a resource conflict"
        ) from None

    return response


# ==========================================================
# 6. БЕЗПЕЧНЕ ВИДАЛЕННЯ ЗАНЯТТЯ
# ==========================================================

def delete_class(
    user_id: UUID,
    class_id: UUID
) -> None:

    try:

        with write_transaction(user_id) as connection:

            # Перевірка існування та власності
            current = repository.get_class(
                connection=connection,
                user_id=user_id,
                class_id=class_id
            )

            require_resource(
                current,
                "Scheduled class not found"
            )

            # Збереження часу та контексту подій
            repository.detach_class_events(
                connection=connection,
                user_id=user_id,
                class_id=class_id
            )

            # Видалення самого заняття
            deleted = repository.delete_class(
                connection=connection,
                user_id=user_id,
                class_id=class_id
            )

            if not deleted:

                raise NotFoundError(
                    "Scheduled class not found"
                )

    except ForeignKeyViolation:

        raise ConflictError(
            "Class cannot be deleted "
            "because of a resource conflict"
        ) from None
