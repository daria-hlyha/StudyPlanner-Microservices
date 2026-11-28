
"""
Автоматизовані тести навчального календаря Study Plan Service.

Перевірка часових поясів, формування елементів,
групування, сортування, обмежень та REST API.
"""

from datetime import date, datetime, timedelta, timezone
from unittest.mock import MagicMock, patch
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest

from dictionaries import CLASS_TYPES, SESSION_TYPES, EVENT_TYPES
from exceptions import BadRequestError, NotFoundError
from services import calendar as service


# ==========================================================
# 1. ТЕСТОВІ ДАНІ
# ==========================================================

USER_ID = UUID("11111111-1111-4111-8111-111111111111")
PLAN_ID = UUID("33333333-3333-4333-8333-333333333333")
SUBJECT_ID = UUID("44444444-4444-4444-8444-444444444444")
MODULE_ID = UUID("55555555-5555-4555-8555-555555555555")
TASK_ID = UUID("77777777-7777-4777-8777-777777777777")
CLASS_ID = UUID("88888888-8888-4888-8888-888888888888")
SESSION_ID = UUID("99999999-9999-4999-8999-999999999999")
EVENT_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")

START = datetime(2026, 12, 16, 8, 0, tzinfo=timezone.utc)
END = datetime(2026, 12, 16, 9, 30, tzinfo=timezone.utc)

DATE_FROM = datetime(2026, 12, 15, 22, 0, tzinfo=timezone.utc)
DATE_TO = datetime(2026, 12, 16, 22, 0, tzinfo=timezone.utc)

KYIV = ZoneInfo("Europe/Kyiv")
UTC = ZoneInfo("UTC")

QUERY_PARAMS = {
    "date_from": DATE_FROM.isoformat(),
    "date_to": DATE_TO.isoformat()
}


def calendar_record(item_type="class", **fields):
    """Формування тестового запису репозиторію."""

    identifiers = {
        "class": CLASS_ID,
        "session": SESSION_ID,
        "event": EVENT_ID
    }

    type_codes = {
        "class": "practical",
        "session": "self_study",
        "event": "defense"
    }

    return {
        "id": identifiers[item_type],
        "item_type": item_type,
        "type_code": type_codes[item_type],
        "title": None if item_type == "class" else "Навчальна активність",
        "description": None,
        "subject_id": SUBJECT_ID,
        "subject_name": "Програмування",
        "plan_id": None if item_type == "class" else PLAN_ID,
        "module_id": None,
        "task_id": None,
        "class_id": CLASS_ID if item_type == "class" else None,
        "event_date": None,
        "start_at": START,
        "end_at": END,
        "details": {"class_number": 5} if item_type == "class" else {},
        **fields
    }


@pytest.fixture
def mock_connection():

    connection = MagicMock()
    connection.__enter__.return_value = connection
    connection.__exit__.return_value = False

    return connection


@pytest.fixture
def mock_service(mock_connection):

    with (
        patch(
            "services.calendar.get_connection",
            return_value=mock_connection
        ) as connection,

        patch("services.calendar.repository") as repository,
        patch("services.calendar.plans_repository") as plans,
        patch("services.calendar.subjects_repository") as subjects,
        patch("services.calendar.modules_repository") as modules,
        patch("services.calendar.tasks_repository") as tasks,
        patch("services.calendar.classes_repository") as classes
    ):

        repository.get_calendar_classes.return_value = [
            calendar_record("class")
        ]

        repository.get_calendar_sessions.return_value = [
            calendar_record("session")
        ]

        repository.get_calendar_events.return_value = [
            calendar_record("event", class_id=CLASS_ID)
        ]

        plans.get_plan.return_value = {"id": PLAN_ID}
        subjects.get_subject.return_value = {"id": SUBJECT_ID}
        modules.get_module.return_value = {"id": MODULE_ID}
        tasks.get_task.return_value = {"id": TASK_ID}
        classes.get_class.return_value = {"id": CLASS_ID}

        yield {
            "connection": connection,
            "repository": repository,
            "plans": plans,
            "subjects": subjects,
            "modules": modules,
            "tasks": tasks,
            "classes": classes
        }


# ==========================================================
# 2. ЧАСОВІ ІНТЕРВАЛИ
# ==========================================================

def test_valid_calendar_range():

    result = service.validate_calendar_range(
        DATE_FROM,
        DATE_TO
    )

    assert result == (DATE_FROM, DATE_TO)


def test_calendar_range_normalization():

    start = datetime.fromisoformat("2026-12-16T00:00:00+02:00")
    end = datetime.fromisoformat("2026-12-17T00:00:00+02:00")

    assert service.validate_calendar_range(
        start, end
    ) == (DATE_FROM, DATE_TO)


@pytest.mark.parametrize(
    "start,end",
    [
        (DATE_FROM, DATE_FROM),
        (DATE_TO, DATE_FROM),
        (DATE_FROM.replace(tzinfo=None), DATE_TO),
        (DATE_FROM, DATE_TO.replace(tzinfo=None)),
        (DATE_FROM, DATE_FROM + timedelta(days=367))
    ]
)
def test_invalid_calendar_range(start, end):

    with pytest.raises(BadRequestError):
        service.validate_calendar_range(start, end)


def test_maximum_calendar_range():

    end = DATE_FROM + timedelta(days=366)

    assert service.validate_calendar_range(
        DATE_FROM, end
    ) == (DATE_FROM, end)


def test_calendar_range_above_maximum():

    end = DATE_FROM + timedelta(days=366, seconds=1)

    with pytest.raises(BadRequestError):
        service.validate_calendar_range(DATE_FROM, end)


# ==========================================================
# 3. ФОРМУВАННЯ ЕЛЕМЕНТІВ КАЛЕНДАРЯ
# ==========================================================

def test_build_class_item():

    item = service.build_calendar_item(
        calendar_record("class"),
        KYIV
    )

    assert item.id == CLASS_ID
    assert item.item_type == "class"
    assert item.type_label == CLASS_TYPES["practical"]

    assert item.title == (
        f"{CLASS_TYPES['practical']} №5 — Програмування"
    )

    assert item.date == date(2026, 12, 16)
    assert item.weekday == "Середа"
    assert item.start_at.hour == 10
    assert item.end_at.hour == 11
    assert item.end_at.minute == 30
    assert item.duration_minutes == 90
    assert item.all_day is False
    assert item.related_events == []


def test_build_unnumbered_class():

    item = service.build_calendar_item(
        calendar_record(
            "class",
            details={"class_number": None}
        ),
        KYIV
    )

    assert item.title == (
        f"{CLASS_TYPES['practical']} — Програмування"
    )


def test_build_session_item():

    item = service.build_calendar_item(
        calendar_record("session", task_id=TASK_ID),
        KYIV
    )

    assert item.type_label == SESSION_TYPES["self_study"]
    assert item.task_id == TASK_ID
    assert item.plan_id == PLAN_ID
    assert item.duration_minutes == 90


def test_build_date_only_event():

    item = service.build_calendar_item(
        calendar_record(
            "event",
            type_code="deadline",
            event_date=date(2026, 12, 16),
            start_at=None,
            end_at=None
        ),
        KYIV
    )

    assert item.type_label == EVENT_TYPES["deadline"]
    assert item.all_day is True
    assert item.date == date(2026, 12, 16)
    assert item.start_at is None
    assert item.end_at is None
    assert item.duration_minutes is None


def test_build_point_event():

    item = service.build_calendar_item(
        calendar_record("event", end_at=None),
        KYIV
    )

    assert item.all_day is False
    assert item.start_at is not None
    assert item.end_at is None
    assert item.duration_minutes is None


@pytest.mark.parametrize(
    "zone,hour",
    [
        ("UTC", 8),
        ("Europe/Kyiv", 10),
        ("Europe/Warsaw", 9),
        ("America/New_York", 3),
        ("Asia/Tokyo", 17)
    ]
)
def test_timezone_conversion(zone, hour):

    item = service.build_calendar_item(
        calendar_record("session"),
        ZoneInfo(zone)
    )

    assert item.start_at.hour == hour
    assert item.duration_minutes == 90


def test_local_date_changes_with_timezone():

    start = datetime(
        2026, 12, 16, 23, 30,
        tzinfo=timezone.utc
    )

    item = service.build_calendar_item(
        calendar_record(
            "session",
            start_at=start,
            end_at=start + timedelta(hours=1)
        ),
        KYIV
    )

    assert item.date == date(2026, 12, 17)
    assert item.weekday == "Четвер"
    assert item.start_at.hour == 1


@pytest.mark.parametrize(
    "start,end",
    [
        (
            "2026-03-29T00:30:00Z",
            "2026-03-29T01:30:00Z"
        ),
        (
            "2026-10-25T00:30:00Z",
            "2026-10-25T01:30:00Z"
        )
    ]
)
def test_duration_across_dst_transition(start, end):

    item = service.build_calendar_item(
        calendar_record(
            "session",
            start_at=datetime.fromisoformat(start),
            end_at=datetime.fromisoformat(end)
        ),
        KYIV
    )

    # Реальна тривалість не залежить від зміни годинника
    assert item.duration_minutes == 60


# ==========================================================
# 4. СОРТУВАННЯ ТА ГРУПУВАННЯ
# ==========================================================

def test_chronological_sort():

    early = service.build_calendar_item(
        calendar_record("session"),
        KYIV
    )

    late = service.build_calendar_item(
        calendar_record(
            "event",
            start_at=START + timedelta(hours=3),
            end_at=END + timedelta(hours=3)
        ),
        KYIV
    )

    result, count = service.group_calendar_items(
        [late, early],
        KYIV
    )

    assert [item.id for item in result] == [
        SESSION_ID, EVENT_ID
    ]

    assert count == 0


def test_all_day_event_before_timed_items():

    event = service.build_calendar_item(
        calendar_record(
            "event",
            event_date=date(2026, 12, 16),
            start_at=None,
            end_at=None
        ),
        KYIV
    )

    session = service.build_calendar_item(
        calendar_record("session"),
        KYIV
    )

    result, count = service.group_calendar_items(
        [session, event],
        KYIV
    )

    assert result[0].id == EVENT_ID
    assert count == 0


def test_stable_order_for_equal_start():

    items = [
        service.build_calendar_item(calendar_record(kind), KYIV)
        for kind in ["event", "session", "class"]
    ]

    result, count = service.group_calendar_items(items, KYIV)

    assert [item.item_type for item in result] == [
        "class", "session", "event"
    ]

    assert count == 0


def test_group_related_events():

    lesson = service.build_calendar_item(
        calendar_record("class"),
        KYIV
    )

    event = service.build_calendar_item(
        calendar_record("event", class_id=CLASS_ID),
        KYIV
    )

    result, count = service.group_calendar_items(
        [event, lesson],
        KYIV
    )

    assert len(result) == 1
    assert count == 1
    assert result[0].id == CLASS_ID
    assert result[0].related_events[0].id == EVENT_ID


def test_multiple_related_events():

    lesson = service.build_calendar_item(
        calendar_record("class"),
        KYIV
    )

    events = [
        service.build_calendar_item(
            calendar_record(
                "event",
                id=UUID(int=i),
                class_id=CLASS_ID
            ),
            KYIV
        )
        for i in [3, 1, 2]
    ]

    result, count = service.group_calendar_items(
        [lesson, *events],
        KYIV
    )

    assert len(result) == 1
    assert count == 3

    assert [
        item.id for item in result[0].related_events
    ] == [UUID(int=1), UUID(int=2), UUID(int=3)]


def test_event_without_selected_class():

    event = service.build_calendar_item(
        calendar_record("event", class_id=CLASS_ID),
        KYIV
    )

    result, count = service.group_calendar_items(
        [event],
        KYIV
    )

    assert len(result) == 1
    assert count == 0
    assert result[0].class_id == CLASS_ID


def test_empty_grouping():

    assert service.group_calendar_items(
        [], KYIV
    ) == ([], 0)


# ==========================================================
# 5. ПЕРЕВІРКА ВЛАСНОСТІ ФІЛЬТРІВ
# ==========================================================

@pytest.mark.parametrize(
    "resource,operation,field,value",
    [
        ("plans", "get_plan", "plan_id", PLAN_ID),
        ("subjects", "get_subject", "subject_id", SUBJECT_ID),
        ("modules", "get_module", "module_id", MODULE_ID),
        ("tasks", "get_task", "task_id", TASK_ID),
        ("classes", "get_class", "class_id", CLASS_ID)
    ]
)
def test_valid_resource_filter(
    mock_service,
    mock_connection,
    resource,
    operation,
    field,
    value
):

    service.validate_calendar_filters(
        mock_connection,
        USER_ID,
        {field: value}
    )

    getattr(
        mock_service[resource],
        operation
    ).assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        **{field: value}
    )


@pytest.mark.parametrize(
    "resource,operation,field,value",
    [
        ("plans", "get_plan", "plan_id", PLAN_ID),
        ("subjects", "get_subject", "subject_id", SUBJECT_ID),
        ("modules", "get_module", "module_id", MODULE_ID),
        ("tasks", "get_task", "task_id", TASK_ID),
        ("classes", "get_class", "class_id", CLASS_ID)
    ]
)
def test_missing_resource_filter(
    mock_service,
    mock_connection,
    resource,
    operation,
    field,
    value
):

    getattr(
        mock_service[resource],
        operation
    ).return_value = None

    with pytest.raises(NotFoundError):

        service.validate_calendar_filters(
            mock_connection,
            USER_ID,
            {field: value}
        )


# ==========================================================
# 6. ФОРМУВАННЯ ПОВНОГО КАЛЕНДАРЯ
# ==========================================================

def test_get_calendar(mock_service, mock_connection):

    result = service.get_calendar(
        USER_ID,
        DATE_FROM,
        DATE_TO
    )

    assert result.total == 2
    assert result.class_count == 1
    assert result.session_count == 1
    assert result.event_count == 1
    assert result.grouped_event_count == 1

    assert result.timezone == "Europe/Kyiv"

    repository = mock_service["repository"]

    repository.get_calendar_classes.assert_called_once()
    repository.get_calendar_sessions.assert_called_once()
    repository.get_calendar_events.assert_called_once()

    assert (
        repository.get_calendar_events
        .call_args.kwargs["timezone_name"]
    ) == "Europe/Kyiv"

    cursor = (
        mock_connection.cursor.return_value
        .__enter__.return_value
    )

    query = cursor.execute.call_args.args[0]

    assert "REPEATABLE READ" in query
    assert "READ ONLY" in query


@pytest.mark.parametrize(
    "selected",
    [
        ["class"],
        ["session"],
        ["event"],
        ["class", "event"],
        ["class", "session"],
        ["session", "event"],
        ["class", "session", "event"]
    ]
)
def test_calendar_item_type_selection(
    mock_service,
    selected
):

    result = service.get_calendar(
        USER_ID,
        DATE_FROM,
        DATE_TO,
        item_types=selected
    )

    repository = mock_service["repository"]

    operations = {
        "class": repository.get_calendar_classes,
        "session": repository.get_calendar_sessions,
        "event": repository.get_calendar_events
    }

    for kind, operation in operations.items():

        if kind in selected:
            operation.assert_called_once()
        else:
            operation.assert_not_called()

    assert result.class_count == int("class" in selected)
    assert result.session_count == int("session" in selected)
    assert result.event_count == int("event" in selected)


def test_duplicate_item_types(mock_service):

    result = service.get_calendar(
        USER_ID,
        DATE_FROM,
        DATE_TO,
        item_types=["class", "class"]
    )

    assert result.class_count == 1

    mock_service[
        "repository"
    ].get_calendar_classes.assert_called_once()


def test_empty_calendar(mock_service):

    repository = mock_service["repository"]

    repository.get_calendar_classes.return_value = []
    repository.get_calendar_sessions.return_value = []
    repository.get_calendar_events.return_value = []

    result = service.get_calendar(
        USER_ID,
        DATE_FROM,
        DATE_TO
    )

    assert result.total == 0
    assert result.items == []
    assert result.class_count == 0
    assert result.session_count == 0
    assert result.event_count == 0
    assert result.grouped_event_count == 0


def test_calendar_filter_forwarding(mock_service):

    service.get_calendar(
        USER_ID,
        DATE_FROM,
        DATE_TO,
        plan_id=PLAN_ID,
        subject_id=SUBJECT_ID,
        search="Python"
    )

    repository = mock_service["repository"]

    for operation in [
        repository.get_calendar_classes,
        repository.get_calendar_sessions,
        repository.get_calendar_events
    ]:

        filters = operation.call_args.kwargs["filters"]

        assert filters["plan_id"] == PLAN_ID
        assert filters["subject_id"] == SUBJECT_ID
        assert filters["search"] == "Python"


def test_maximum_record_count(
    mock_service,
    monkeypatch
):

    # Зменшений ліміт для швидкої перевірки механізму
    monkeypatch.setattr(service, "MAX_CALENDAR_ITEMS", 3)

    result = service.get_calendar(
        USER_ID,
        DATE_FROM,
        DATE_TO
    )

    assert result.class_count == 1
    assert result.session_count == 1
    assert result.event_count == 1

    repository = mock_service["repository"]

    assert (
        repository.get_calendar_classes.call_args.kwargs["limit"]
    ) == 4

    assert (
        repository.get_calendar_sessions.call_args.kwargs["limit"]
    ) == 3

    assert (
        repository.get_calendar_events.call_args.kwargs["limit"]
    ) == 2


def test_calendar_record_limit_exceeded(
    mock_service,
    monkeypatch
):

    monkeypatch.setattr(service, "MAX_CALENDAR_ITEMS", 2)

    with pytest.raises(
        BadRequestError,
        match="Calendar contains too many items"
    ):

        service.get_calendar(
            USER_ID,
            DATE_FROM,
            DATE_TO
        )


def test_invalid_range_before_database():

    with patch(
        "services.calendar.get_connection"
    ) as connection:

        with pytest.raises(BadRequestError):

            service.get_calendar(
                USER_ID,
                DATE_TO,
                DATE_FROM
            )

        connection.assert_not_called()


# ==========================================================
# 7. REST API
# ==========================================================

def test_calendar_api(
    authenticated_client,
    mock_service
):

    response = authenticated_client.get(
        "/calendar",
        params=QUERY_PARAMS
    )

    assert response.status_code == 200

    result = response.json()

    assert result["timezone"] == "Europe/Kyiv"
    assert result["total"] == 2
    assert result["grouped_event_count"] == 1


@pytest.mark.parametrize(
    "fields",
    [
        {"date_from": "invalid"},
        {"date_to": "invalid"},
        {"date_from": "2026-12-16T00:00:00"},
        {"date_to": "2026-12-17T00:00:00"},
        {"timezone": "Invalid/Timezone"},
        {"timezone": ""},
        {"item_type": "unknown"},
        {"plan_id": "invalid"},
        {"subject_id": "invalid"},
        {"module_id": "invalid"},
        {"task_id": "invalid"},
        {"class_id": "invalid"},
        {"class_type": "unknown"},
        {"session_type": "unknown"},
        {"event_type": "unknown"},
        {"education_format": "unknown"},
        {"search": ""}
    ]
)
def test_invalid_api_parameters(
    authenticated_client,
    fields
):

    response = authenticated_client.get(
        "/calendar",
        params={**QUERY_PARAMS, **fields}
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "field",
    ["date_from", "date_to"]
)
def test_missing_required_api_parameter(
    authenticated_client,
    field
):

    params = dict(QUERY_PARAMS)
    params.pop(field)

    response = authenticated_client.get(
        "/calendar",
        params=params
    )

    assert response.status_code == 422


def test_api_invalid_interval(authenticated_client):

    response = authenticated_client.get(
        "/calendar",
        params={
            "date_from": DATE_TO.isoformat(),
            "date_to": DATE_FROM.isoformat()
        }
    )

    assert response.status_code == 400


def test_api_requires_authentication(api_client):

    response = api_client.get(
        "/calendar",
        params=QUERY_PARAMS
    )

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_api_unverified_token(api_client):

    response = api_client.get(
        "/calendar",
        params=QUERY_PARAMS,
        headers={
            "Authorization": "Bearer unverified-test-token"
        }
    )

    assert response.status_code == 401


def test_calendar_openapi(test_app):

    paths = test_app.openapi()["paths"]

    assert set(paths["/calendar"]) == {"get"}

    operation = paths["/calendar"]["get"]

    assert operation["tags"] == ["Calendar"]

    for status in ["200", "400", "401", "404", "422", "503"]:

        assert status in operation["responses"]

    assert operation.get("security")
