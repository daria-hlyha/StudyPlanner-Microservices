
"""
Бізнес-логіка навчального календаря Study Plan Service.

Об'єднання навчальних активностей, часові пояси,
групування подій та хронологічне сортування.
"""

from datetime import datetime, time, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from database import get_connection

from dictionaries import (
    CLASS_TYPES,
    SESSION_TYPES,
    EVENT_TYPES
)

from exceptions import BadRequestError

from repositories import plans as plans_repository
from repositories import subjects as subjects_repository
from repositories import modules as modules_repository
from repositories import tasks as tasks_repository
from repositories import classes as classes_repository
from repositories import calendar as repository

from schemas.calendar import (
    CalendarItem,
    CalendarResponse,
    CalendarItemType
)

from services.common import (
    require_resource,
    validate_datetime_range,
    to_utc
)


# ==========================================================
# 1. НАЛАШТУВАННЯ
# ==========================================================

MAX_CALENDAR_DAYS = 366

MAX_CALENDAR_ITEMS = repository.MAX_CALENDAR_ITEMS

WEEKDAYS = (
    "Понеділок",
    "Вівторок",
    "Середа",
    "Четвер",
    "П'ятниця",
    "Субота",
    "Неділя"
)

TYPE_DICTIONARIES = {
    "class": CLASS_TYPES,
    "session": SESSION_TYPES,
    "event": EVENT_TYPES
}

ITEM_ORDER = {
    "class": 0,
    "session": 1,
    "event": 2
}


# ==========================================================
# 2. ПЕРЕВІРКА ЧАСОВОГО ІНТЕРВАЛУ
# ==========================================================

def validate_calendar_range(
    date_from: datetime,
    date_to: datetime
) -> tuple[datetime, datetime]:

    date_from = to_utc(date_from)
    date_to = to_utc(date_to)

    validate_datetime_range(date_from, date_to)

    if date_to - date_from > timedelta(
        days=MAX_CALENDAR_DAYS
    ):
        raise BadRequestError(
            "Calendar interval cannot exceed 366 days"
        )

    return date_from, date_to


# ==========================================================
# 3. ПЕРЕВІРКА ВЛАСНОСТІ РЕСУРСІВ-ФІЛЬТРІВ
# ==========================================================

def validate_calendar_filters(
    connection,
    user_id: UUID,
    filters: dict[str, Any]
) -> None:

    resources = (
        (
            "plan_id",
            plans_repository.get_plan,
            "Study plan not found"
        ),
        (
            "subject_id",
            subjects_repository.get_subject,
            "Subject not found"
        ),
        (
            "module_id",
            modules_repository.get_module,
            "Study module not found"
        ),
        (
            "task_id",
            tasks_repository.get_task,
            "Study task not found"
        ),
        (
            "class_id",
            classes_repository.get_class,
            "Scheduled class not found"
        )
    )

    for field, operation, message in resources:

        resource_id = filters.get(field)

        if resource_id is not None:

            resource = operation(
                connection=connection,
                user_id=user_id,
                **{field: resource_id}
            )

            require_resource(resource, message)


# ==========================================================
# 4. ФОРМУВАННЯ ЕЛЕМЕНТА КАЛЕНДАРЯ
# ==========================================================

def build_calendar_item(
    record: dict[str, Any],
    timezone: ZoneInfo
) -> CalendarItem:

    item_type = record["item_type"]
    type_code = record["type_code"]

    type_label = TYPE_DICTIONARIES[
        item_type
    ][type_code]

    raw_start = record["start_at"]
    raw_end = record["end_at"]

    details = dict(record["details"])

    # Перетворення часу до вибраного часового поясу
    start_at = (
        raw_start.astimezone(timezone)
        if raw_start is not None
        else None
    )

    end_at = (
        raw_end.astimezone(timezone)
        if raw_end is not None
        else None
    )

    all_day = record["event_date"] is not None

    local_date = (
        record["event_date"]
        if all_day
        else start_at.date()
    )

    # Тривалість розраховується через UTC,
    # щоб правильно враховувати зміну часового поясу
    duration_minutes = None

    if raw_start is not None and raw_end is not None:

        duration_minutes = (
            to_utc(raw_end) - to_utc(raw_start)
        ).total_seconds() / 60

    title = record["title"]

    # Формування назви навчального заняття
    if item_type == "class":

        title = type_label

        class_number = details.get("class_number")

        if class_number is not None:
            title += f" №{class_number}"

        if record["subject_name"] is not None:
            title += f" — {record['subject_name']}"

    return CalendarItem(
        id=record["id"],
        item_type=item_type,
        type_code=type_code,
        type_label=type_label,
        title=title,
        description=record["description"],
        subject_id=record["subject_id"],
        subject_name=record["subject_name"],
        plan_id=record["plan_id"],
        module_id=record["module_id"],
        task_id=record["task_id"],
        class_id=record["class_id"],
        date=local_date,
        weekday=WEEKDAYS[local_date.weekday()],
        all_day=all_day,
        start_at=start_at,
        end_at=end_at,
        duration_minutes=duration_minutes,
        details=details
    )


# ==========================================================
# 5. ХРОНОЛОГІЧНЕ СОРТУВАННЯ
# ==========================================================

def calendar_sort_key(
    item: CalendarItem,
    timezone: ZoneInfo
) -> tuple:

    if item.all_day:

        sort_time = to_utc(
            datetime.combine(
                item.date,
                time.min,
                tzinfo=timezone
            )
        )

    else:
        sort_time = to_utc(item.start_at)

    return (
        sort_time,
        0 if item.all_day else 1,
        ITEM_ORDER[item.item_type],
        str(item.id)
    )


# ==========================================================
# 6. ГРУПУВАННЯ ПОВ'ЯЗАНИХ ПОДІЙ
# ==========================================================

def group_calendar_items(
    items: list[CalendarItem],
    timezone: ZoneInfo
) -> tuple[list[CalendarItem], int]:

    classes = {
        item.id: item
        for item in items
        if item.item_type == "class"
    }

    result = []
    grouped_count = 0

    for item in items:

        # Подія групується лише тоді,
        # коли відповідне заняття є у результаті
        if (
            item.item_type == "event"
            and item.class_id is not None
            and item.class_id in classes
        ):

            classes[
                item.class_id
            ].related_events.append(item)

            grouped_count += 1

        else:
            result.append(item)

    for item in classes.values():

        item.related_events.sort(
            key=lambda event: calendar_sort_key(
                event,
                timezone
            )
        )

    result.sort(
        key=lambda item: calendar_sort_key(
            item,
            timezone
        )
    )

    return result, grouped_count


# ==========================================================
# 7. ФОРМУВАННЯ НАВЧАЛЬНОГО КАЛЕНДАРЯ
# ==========================================================

def get_calendar(
    user_id: UUID,
    date_from: datetime,
    date_to: datetime,
    timezone_name: str = "Europe/Kyiv",
    item_types: list[CalendarItemType] | None = None,
    plan_id: UUID | None = None,
    subject_id: UUID | None = None,
    module_id: UUID | None = None,
    task_id: UUID | None = None,
    class_id: UUID | None = None,
    class_type: str | None = None,
    session_type: str | None = None,
    event_type: str | None = None,
    education_format: str | None = None,
    search: str | None = None
) -> CalendarResponse:

    date_from, date_to = validate_calendar_range(
        date_from,
        date_to
    )

    timezone = ZoneInfo(timezone_name)

    selected_types = (
        set(item_types)
        if item_types is not None
        else {"class", "session", "event"}
    )

    filters = {
        "plan_id": plan_id,
        "subject_id": subject_id,
        "module_id": module_id,
        "task_id": task_id,
        "class_id": class_id,
        "class_type": class_type,
        "session_type": session_type,
        "event_type": event_type,
        "education_format": education_format,
        "search": search
    }

    records = []

    # Єдина транзакція для узгодженості календаря
    with get_connection() as connection:

        with connection.cursor() as cursor:

            cursor.execute("""
                SET TRANSACTION
                ISOLATION LEVEL REPEATABLE READ,
                READ ONLY
            """)

        validate_calendar_filters(
            connection,
            user_id,
            filters
        )

        # Спільні аргументи репозиторію
        arguments = {
            "connection": connection,
            "user_id": user_id,
            "date_from": date_from,
            "date_to": date_to,
            "filters": filters
        }

        operations = (
            ("class", repository.get_calendar_classes),
            ("session", repository.get_calendar_sessions),
            ("event", repository.get_calendar_events)
        )

        for item_type, operation in operations:

            if item_type not in selected_types:
                continue

            # Додатковий запис дозволяє визначити,
            # чи перевищено допустиму кількість елементів
            limit = MAX_CALENDAR_ITEMS - len(records) + 1

            extra_arguments = (
                {"timezone_name": timezone_name}
                if item_type == "event"
                else {}
            )

            records.extend(
                operation(
                    **arguments,
                    **extra_arguments,
                    limit=limit
                )
            )

            if len(records) > MAX_CALENDAR_ITEMS:

                raise BadRequestError(
                    "Calendar contains too many items. "
                    "Use a smaller interval or additional filters"
                )

        # Формування елементів єдиної структури
        items = [
            build_calendar_item(record, timezone)
            for record in records
        ]

        class_count = sum(
            item.item_type == "class"
            for item in items
        )

        session_count = sum(
            item.item_type == "session"
            for item in items
        )

        event_count = sum(
            item.item_type == "event"
            for item in items
        )

        grouped_items, grouped_count = group_calendar_items(
            items,
            timezone
        )

        response = CalendarResponse(
            date_from=date_from.astimezone(timezone),
            date_to=date_to.astimezone(timezone),
            timezone=timezone_name,
            total=len(grouped_items),
            class_count=class_count,
            session_count=session_count,
            event_count=event_count,
            grouped_event_count=grouped_count,
            items=grouped_items
        )

    return response
