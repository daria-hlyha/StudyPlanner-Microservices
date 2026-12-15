
"""
Автоматизовані тести важливих подій Study Plan Service.

Перевірка схем, часових режимів, навчального контексту,
бізнес-логіки та REST API.
"""

from datetime import date, datetime, timezone
from unittest.mock import MagicMock, patch
from uuid import UUID

import pytest

from pydantic import ValidationError
from psycopg.errors import ForeignKeyViolation

from dependencies import PaginationParams
from dictionaries import EVENT_TYPES

from exceptions import (
    BadRequestError,
    ConflictError,
    NotFoundError
)

from schemas.events import EventCreate, EventUpdate
from services import events as service


# ==========================================================
# 1. ТЕСТОВІ ДАНІ
# ==========================================================

USER_ID = UUID("11111111-1111-4111-8111-111111111111")
PLAN_ID = UUID("33333333-3333-4333-8333-333333333333")
SUBJECT_ID = UUID("44444444-4444-4444-8444-444444444444")
MODULE_ID = UUID("55555555-5555-4555-8555-555555555555")
OTHER_SUBJECT_ID = UUID("66666666-6666-4666-8666-666666666666")
TASK_ID = UUID("77777777-7777-4777-8777-777777777777")
CLASS_ID = UUID("88888888-8888-4888-8888-888888888888")
EVENT_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")

ITEM_PATH = f"/events/{EVENT_ID}"

EVENT_DATE = date(2026, 12, 16)

START = datetime(
    2026, 12, 16, 8, 0,
    tzinfo=timezone.utc
)

END = datetime(
    2026, 12, 16, 9, 30,
    tzinfo=timezone.utc
)


def event_data(**fields):
    """Базові вхідні дані події з конкретною датою."""

    return {
        "event_type": "defense",
        "title": "Захист практичної роботи",
        "event_date": EVENT_DATE,
        **fields
    }


@pytest.fixture
def event_record():

    return {
        "id": EVENT_ID,
        "user_id": USER_ID,
        "subject_id": SUBJECT_ID,
        "plan_id": PLAN_ID,
        "task_id": TASK_ID,
        "class_id": CLASS_ID,
        "event_type": "defense",
        "title": "Захист практичної роботи",
        "description": "Підготовка матеріалів",
        "event_date": None,
        "start_at": START,
        "end_at": END,
        "event_url": None,
        "direct_links": {
            "subject_id": None,
            "plan_id": None,
            "task_id": str(TASK_ID),
            "class_id": str(CLASS_ID)
        },
        "created_at": START,
        "updated_at": START
    }


@pytest.fixture
def mock_connection():

    connection = MagicMock()
    connection.__enter__.return_value = connection
    connection.__exit__.return_value = False

    return connection


@pytest.fixture
def mock_service(mock_connection, event_record):

    with (
        patch(
            "services.events.write_transaction",
            return_value=mock_connection
        ) as transaction,

        patch(
            "services.events.get_connection",
            return_value=mock_connection
        ),

        patch(
            "services.events.plans_repository"
        ) as plans,

        patch(
            "services.plan_access.repository",
            plans
        ),

        patch(
            "services.events.subjects_repository"
        ) as subjects,

        patch(
            "services.events.tasks_repository"
        ) as tasks,

        patch(
            "services.plan_access.tasks_repository",
            tasks
        ),

        patch(
            "services.events.modules_repository"
        ) as modules,

        patch(
            "services.plan_access.modules_repository",
            modules
        ),

        patch(
            "services.events.classes_repository"
        ) as classes,

        patch(
            "services.events.plan_subjects_repository"
        ) as links,

        patch(
            "services.events.repository"
        ) as repository
    ):

        plans.get_plan.return_value = {
            "id": PLAN_ID,
            "user_id": USER_ID
        }

        plans.get_plan_owner_id.return_value = USER_ID

        subjects.get_subject.return_value = {
            "id": SUBJECT_ID,
            "user_id": USER_ID
        }

        tasks.get_task.return_value = {
            "id": TASK_ID,
            "user_id": USER_ID,
            "plan_id": PLAN_ID,
            "subject_id": SUBJECT_ID,
            "module_id": MODULE_ID
        }

        tasks.get_task_context.return_value = {
            "user_id": USER_ID,
            "plan_id": PLAN_ID
        }

        modules.get_module.return_value = {
            "id": MODULE_ID,
            "plan_id": PLAN_ID,
            "subject_id": SUBJECT_ID
        }
        modules.get_module_plan_id.return_value = PLAN_ID

        classes.get_class.return_value = {
            "id": CLASS_ID,
            "subject_id": SUBJECT_ID,
            "start_at": START,
            "end_at": END
        }

        links.plan_subject_exists.return_value = True

        repository.create_event.return_value = event_record
        repository.get_event.return_value = event_record

        repository.get_event_context.return_value = {
            "user_id": USER_ID,
            "plan_id": PLAN_ID
        }

        repository.update_event.return_value = event_record

        repository.list_events.return_value = (
            [event_record], 1
        )

        repository.delete_event.return_value = True

        yield {
            "transaction": transaction,
            "plans": plans,
            "subjects": subjects,
            "tasks": tasks,
            "modules": modules,
            "classes": classes,
            "links": links,
            "repository": repository
        }


# ==========================================================
# 2. ПЕРЕВІРКА PYDANTIC-СХЕМ
# ==========================================================

@pytest.mark.parametrize(
    "event_type",
    list(EVENT_TYPES)
)
def test_allowed_event_types(event_type):

    result = EventCreate(
        **event_data(event_type=event_type)
    )

    assert result.event_type == event_type


def test_minimal_event():

    result = EventCreate(**event_data())

    assert result.subject_id is None
    assert result.plan_id is None
    assert result.task_id is None
    assert result.class_id is None
    assert result.start_at is None
    assert result.end_at is None
    assert result.event_url is None


@pytest.mark.parametrize(
    "fields",
    [
        {"event_type": None},
        {"event_type": "unknown"},
        {"title": None},
        {"title": ""},
        {"title": "   "},
        {"title": "A" * 256},
        {"subject_id": "invalid"},
        {"plan_id": "invalid"},
        {"task_id": "invalid"},
        {"class_id": "invalid"},
        {"event_date": "invalid"},
        {"start_at": "2026-12-16T10:00:00"},
        {"end_at": "2026-12-16T11:30:00"},
        {"event_url": "invalid-url"},
        {"event_url": "ftp://example.com"},
        {"user_id": USER_ID},
        {"module_id": MODULE_ID},
        {"status": "completed"}
    ]
)
def test_invalid_create_schema(fields):

    with pytest.raises(ValidationError):
        EventCreate(**event_data(**fields))


@pytest.mark.parametrize(
    "url",
    [
        None,
        "https://example.com/event",
        "http://example.com/event"
    ]
)
def test_valid_event_url(url):

    result = EventCreate(
        **event_data(event_url=url)
    )

    assert result.event_url == url


@pytest.mark.parametrize(
    "field",
    ["event_type", "title"]
)
def test_required_update_fields(field):

    with pytest.raises(ValidationError):
        EventUpdate(**{field: None})


@pytest.mark.parametrize(
    "field",
    [
        "subject_id",
        "plan_id",
        "task_id",
        "class_id",
        "description",
        "event_date",
        "start_at",
        "end_at",
        "event_url"
    ]
)
def test_nullable_update_fields(field):

    result = EventUpdate(**{field: None})

    assert result.model_dump(
        exclude_unset=True
    ) == {field: None}


# ==========================================================
# 3. ЧАСОВІ РЕЖИМИ ПОДІЙ
# ==========================================================

@pytest.mark.parametrize(
    "fields",
    [
        {"event_date": EVENT_DATE},
        {"start_at": START},
        {"start_at": START, "end_at": END},
        {"class_id": CLASS_ID}
    ]
)
def test_valid_event_time_modes(fields):

    values = {
        "event_type": "defense",
        **fields
    }

    result = service.validate_event_time(values)

    for field, value in fields.items():
        assert result[field] == value


@pytest.mark.parametrize(
    "fields",
    [
        {},
        {"end_at": END},
        {
            "event_date": EVENT_DATE,
            "start_at": START
        },
        {
            "event_date": EVENT_DATE,
            "end_at": END
        },
        {
            "class_id": CLASS_ID,
            "event_date": EVENT_DATE
        },
        {
            "class_id": CLASS_ID,
            "start_at": START
        },
        {
            "class_id": CLASS_ID,
            "end_at": END
        },
        {
            "start_at": END,
            "end_at": START
        },
        {
            "start_at": START,
            "end_at": START
        }
    ]
)
def test_invalid_event_time_modes(fields):

    with pytest.raises(BadRequestError):

        service.validate_event_time({
            "event_type": "defense",
            **fields
        })


@pytest.mark.parametrize(
    "fields",
    [
        {"event_date": EVENT_DATE},
        {"start_at": START}
    ]
)
def test_valid_deadline_modes(fields):

    result = service.validate_event_time({
        "event_type": "deadline",
        **fields
    })

    assert result["event_type"] == "deadline"


@pytest.mark.parametrize(
    "fields",
    [
        {"class_id": CLASS_ID},
        {"start_at": START, "end_at": END},
        {"end_at": END}
    ]
)
def test_invalid_deadline_modes(fields):

    with pytest.raises(BadRequestError):

        service.validate_event_time({
            "event_type": "deadline",
            **fields
        })


def test_event_time_normalization():

    data = EventCreate(
        **event_data(
            event_date=None,
            start_at="2026-12-16T10:00:00+02:00",
            end_at="2026-12-16T11:30:00+02:00"
        )
    )

    result = service.validate_event_time(
        data.model_dump()
    )

    assert result["start_at"] == START
    assert result["end_at"] == END

    assert result["start_at"].utcoffset().total_seconds() == 0
    assert result["end_at"].utcoffset().total_seconds() == 0


# ==========================================================
# 4. НАВЧАЛЬНИЙ КОНТЕКСТ
# ==========================================================

@pytest.mark.parametrize(
    "fields",
    [
        {},
        {"subject_id": SUBJECT_ID},
        {"plan_id": PLAN_ID},
        {
            "plan_id": PLAN_ID,
            "subject_id": SUBJECT_ID
        },
        {"task_id": TASK_ID},
        {"class_id": CLASS_ID},
        {
            "task_id": TASK_ID,
            "class_id": CLASS_ID
        },
        {
            "plan_id": PLAN_ID,
            "class_id": CLASS_ID
        }
    ]
)
def test_valid_event_context(
    mock_service,
    mock_connection,
    fields
):

    values = {
        "subject_id": None,
        "plan_id": None,
        "task_id": None,
        "class_id": None,
        **fields
    }

    result = service.validate_event_context(
        mock_connection,
        USER_ID,
        values
    )

    assert result == values


@pytest.mark.parametrize(
    "fields",
    [
        {
            "task_id": TASK_ID,
            "plan_id": PLAN_ID
        },
        {
            "class_id": CLASS_ID,
            "subject_id": SUBJECT_ID
        }
    ]
)
def test_conflicting_direct_links(
    mock_service,
    mock_connection,
    fields
):

    with pytest.raises(BadRequestError):

        service.validate_event_context(
            mock_connection,
            USER_ID,
            fields
        )


def test_normalize_task_subject(
    mock_service,
    mock_connection
):

    result = service.validate_event_context(
        mock_connection,
        USER_ID,
        {
            "subject_id": SUBJECT_ID,
            "task_id": TASK_ID
        }
    )

    assert result["subject_id"] is None


def test_task_without_subject(
    mock_service,
    mock_connection
):

    mock_service["tasks"].get_task.return_value = {
        "id": TASK_ID,
        "plan_id": PLAN_ID,
        "subject_id": None
    }

    result = service.validate_event_context(
        mock_connection,
        USER_ID,
        {
            "subject_id": SUBJECT_ID,
            "task_id": TASK_ID
        }
    )

    assert result["subject_id"] == SUBJECT_ID

    mock_service["links"].plan_subject_exists.assert_called_once()


def test_task_and_class_subject_conflict(
    mock_service,
    mock_connection
):

    mock_service["classes"].get_class.return_value = {
        "id": CLASS_ID,
        "subject_id": OTHER_SUBJECT_ID
    }

    with pytest.raises(ConflictError):

        service.validate_event_context(
            mock_connection,
            USER_ID,
            {
                "task_id": TASK_ID,
                "class_id": CLASS_ID
            }
        )


def test_event_and_task_subject_conflict(
    mock_service,
    mock_connection
):

    with pytest.raises(ConflictError):

        service.validate_event_context(
            mock_connection,
            USER_ID,
            {
                "task_id": TASK_ID,
                "subject_id": OTHER_SUBJECT_ID
            }
        )


def test_subject_not_assigned(
    mock_service,
    mock_connection
):

    mock_service[
        "links"
    ].plan_subject_exists.return_value = False

    with pytest.raises(ConflictError):

        service.validate_event_context(
            mock_connection,
            USER_ID,
            {
                "plan_id": PLAN_ID,
                "class_id": CLASS_ID
            }
        )


@pytest.mark.parametrize(
    "resource,operation,field,value",
    [
        ("plans", "get_plan", "plan_id", PLAN_ID),
        ("subjects", "get_subject", "subject_id", SUBJECT_ID),
        ("tasks", "get_task", "task_id", TASK_ID),
        ("classes", "get_class", "class_id", CLASS_ID)
    ]
)
def test_missing_context_resource(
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

        service.validate_event_context(
            mock_connection,
            USER_ID,
            {field: value}
        )


# ==========================================================
# 5. СТВОРЕННЯ ТА ОТРИМАННЯ ПОДІЙ
# ==========================================================

def test_create_event(
    mock_service,
    mock_connection
):

    data = EventCreate(
        **event_data(
            event_date=None,
            task_id=TASK_ID,
            class_id=CLASS_ID
        )
    )

    result = service.create_event(USER_ID, data)

    mock_service["transaction"].assert_called_once_with(
        USER_ID
    )

    mock_service["repository"].create_event.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        data=data.model_dump()
    )

    assert result.id == EVENT_ID
    assert result.plan_id == PLAN_ID
    assert result.subject_id == SUBJECT_ID

    assert result.start_at == START
    assert result.end_at == END


def test_invalid_time_before_transaction():

    data = EventCreate(
        event_type="deadline",
        title="Некоректний дедлайн"
    )

    with patch(
        "services.events.write_transaction"
    ) as transaction:

        with pytest.raises(BadRequestError):
            service.create_event(USER_ID, data)

        transaction.assert_not_called()


def test_get_event(mock_service):

    result = service.get_event(
        USER_ID,
        EVENT_ID
    )

    assert result.id == EVENT_ID
    assert result.direct_links.class_id == CLASS_ID


def test_list_events(
    mock_service,
    mock_connection
):

    result = service.list_events(
        user_id=USER_ID,
        pagination=PaginationParams(limit=10, offset=0),
        plan_id=PLAN_ID,
        subject_id=SUBJECT_ID,
        task_id=TASK_ID,
        class_id=CLASS_ID,
        module_id=MODULE_ID,
        event_type="defense",
        date_from=START,
        date_to=END,
        search="Захист"
    )

    mock_service["repository"].list_events.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        limit=10,
        offset=0,
        plan_id=PLAN_ID,
        subject_id=SUBJECT_ID,
        task_id=TASK_ID,
        class_id=CLASS_ID,
        module_id=MODULE_ID,
        event_type="defense",
        date_from=START,
        date_to=END,
        search="Захист",
        timezone_name="Europe/Kyiv"
    )
    assert result.total == 1

    cursor = (
        mock_connection.cursor.return_value
        .__enter__.return_value
    )

    query = cursor.execute.call_args.args[0]

    assert "REPEATABLE READ" in query
    assert "READ ONLY" in query


@pytest.mark.parametrize(
    "resource,operation,field,value",
    [
        ("plans", "get_plan_owner_id", "plan_id", PLAN_ID),
        ("subjects", "get_subject", "subject_id", SUBJECT_ID),
        ("tasks", "get_task_context", "task_id", TASK_ID),
        ("classes", "get_class", "class_id", CLASS_ID),
        ("modules", "get_module_plan_id", "module_id", MODULE_ID)
    ]
)

def test_missing_filter_resource(
    mock_service,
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

        service.list_events(
            USER_ID,
            PaginationParams(),
            **{field: value}
        )

    mock_service[
        "repository"
    ].list_events.assert_not_called()


def test_invalid_list_interval():

    with patch(
        "services.events.get_connection"
    ) as connection:

        with pytest.raises(BadRequestError):

            service.list_events(
                USER_ID,
                PaginationParams(),
                date_from=END,
                date_to=START
            )

        connection.assert_not_called()


# ==========================================================
# 6. ЧАСТКОВЕ ОНОВЛЕННЯ
# ==========================================================

def test_update_class_linked_event(
    mock_service,
    mock_connection,
    event_record
):

    repository = mock_service["repository"]

    repository.update_event.return_value = {
        **event_record,
        "title": "Оновлена назва"
    }

    result = service.update_event(
        USER_ID,
        EVENT_ID,
        EventUpdate(title="Оновлена назва")
    )

    repository.update_event.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        event_id=EVENT_ID,
        data={"title": "Оновлена назва"}
    )

    assert result.title == "Оновлена назва"
    assert result.start_at == START
    assert result.end_at == END

    mock_service["classes"].get_class.assert_not_called()


def test_convert_class_event_to_date(
    mock_service,
    event_record
):

    repository = mock_service["repository"]

    repository.update_event.return_value = {
        **event_record,
        "class_id": None,
        "event_date": EVENT_DATE,
        "start_at": None,
        "end_at": None,
        "direct_links": {
            "subject_id": None,
            "plan_id": None,
            "task_id": str(TASK_ID),
            "class_id": None
        }
    }

    result = service.update_event(
        USER_ID,
        EVENT_ID,
        EventUpdate(
            class_id=None,
            event_date=EVENT_DATE
        )
    )

    values = repository.update_event.call_args.kwargs["data"]

    assert values["class_id"] is None
    assert values["event_date"] == EVENT_DATE
    assert values["task_id"] == TASK_ID

    assert result.start_at is None
    assert result.end_at is None


@pytest.mark.parametrize(
    "fields",
    [
        {"event_date": EVENT_DATE},
        {"start_at": START},
        {"class_id": None},
        {"event_type": "deadline"},
        {"plan_id": PLAN_ID}
    ]
)
def test_invalid_class_event_update(
    mock_service,
    fields
):

    with pytest.raises(BadRequestError):

        service.update_event(
            USER_ID,
            EVENT_ID,
            EventUpdate(**fields)
        )

    mock_service[
        "repository"
    ].update_event.assert_not_called()


def test_empty_update():

    with patch(
        "services.events.write_transaction"
    ) as transaction:

        with pytest.raises(BadRequestError):

            service.update_event(
                USER_ID,
                EVENT_ID,
                EventUpdate()
            )

        transaction.assert_not_called()


# ==========================================================
# 7. ВИДАЛЕННЯ ТА ОБРОБКА ВИНЯТКІВ
# ==========================================================

def test_delete_event(
    mock_service,
    mock_connection
):

    result = service.delete_event(
        USER_ID,
        EVENT_ID
    )

    mock_service["repository"].delete_event.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        event_id=EVENT_ID
    )

    assert result is None


@pytest.mark.parametrize(
    "operation",
    ["get_event", "update_event", "delete_event"]
)
def test_event_not_found(
    mock_service,
    operation
):

    repository = mock_service["repository"]

    repository.get_event.return_value = None
    repository.update_event.return_value = None
    repository.delete_event.return_value = False

    args = [USER_ID, EVENT_ID]

    if operation == "update_event":
        args.append(EventUpdate(title="Test"))

    with pytest.raises(NotFoundError):
        getattr(service, operation)(*args)


@pytest.mark.parametrize(
    "operation",
    ["create_event", "update_event", "delete_event"]
)
def test_foreign_key_conflict(
    mock_service,
    operation
):

    getattr(
        mock_service["repository"],
        operation
    ).side_effect = ForeignKeyViolation(
        "Test conflict"
    )

    if operation == "create_event":

        args = [
            USER_ID,
            EventCreate(**event_data())
        ]

    elif operation == "update_event":

        args = [
            USER_ID,
            EVENT_ID,
            EventUpdate(title="Updated")
        ]

    else:

        args = [USER_ID, EVENT_ID]

    with pytest.raises(ConflictError):
        getattr(service, operation)(*args)


# ==========================================================
# 8. REST API
# ==========================================================

API_CASES = [
    (
        "POST",
        "/events",
        "create_event",
        201,
        {
            "event_type": "deadline",
            "title": "Test",
            "event_date": "2026-12-16"
        }
    ),
    ("GET", "/events", "list_events", 200, None),
    ("GET", ITEM_PATH, "get_event", 200, None),
    (
        "PATCH",
        ITEM_PATH,
        "update_event",
        200,
        {"title": "Updated"}
    ),
    ("DELETE", ITEM_PATH, "delete_event", 204, None)
]


@pytest.mark.parametrize(
    "method,path,target,code,data",
    API_CASES
)
def test_api_success(
    authenticated_client,
    event_record,
    method,
    path,
    target,
    code,
    data
):

    result = event_record

    if target == "list_events":

        result = {
            "items": [event_record],
            "total": 1,
            "limit": 50,
            "offset": 0
        }

    elif target == "delete_event":

        result = None

    kwargs = {"json": data} if data is not None else {}

    with patch(
        f"services.events.{target}",
        return_value=result
    ) as operation:

        response = authenticated_client.request(
            method,
            path,
            **kwargs
        )

    assert response.status_code == code

    operation.assert_called_once()

    assert operation.call_args.kwargs["user_id"] == USER_ID

    if target in ("list_events", "get_event"):

        assert operation.call_args.kwargs["token"] == (
            "test-token"
        )

    if path == ITEM_PATH:

        assert operation.call_args.kwargs["event_id"] == EVENT_ID

    if method == "DELETE":

        assert response.content == b""

    elif target == "list_events":

        assert response.json()["total"] == 1

    else:

        assert response.json()["id"] == str(EVENT_ID)


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": 101},
        {"offset": -1},
        {"subject_id": "invalid"},
        {"plan_id": "invalid"},
        {"task_id": "invalid"},
        {"class_id": "invalid"},
        {"module_id": "invalid"},
        {"event_type": "unknown"},
        {"date_from": "invalid"},
        {"date_to": "2026-12-16T10:00:00"},
        {"search": ""}
    ]
)
def test_api_invalid_filters(
    authenticated_client,
    params
):

    response = authenticated_client.get(
        "/events",
        params=params
    )

    assert response.status_code == 422


def test_api_empty_update(authenticated_client):

    response = authenticated_client.patch(
        ITEM_PATH,
        json={}
    )

    assert response.status_code == 400


@pytest.mark.parametrize(
    "error,code",
    [
        (NotFoundError, 404),
        (ConflictError, 409)
    ]
)
def test_api_delete_errors(
    authenticated_client,
    error,
    code
):

    with patch(
        "services.events.delete_event",
        side_effect=error("Test error")
    ):

        response = authenticated_client.delete(
            ITEM_PATH
        )

    assert response.status_code == code


# ==========================================================
# 9. АВТЕНТИФІКАЦІЯ ТА OPENAPI
# ==========================================================

@pytest.mark.parametrize(
    "method,path,target,code,data",
    API_CASES
)
def test_api_requires_authentication(
    api_client,
    method,
    path,
    target,
    code,
    data
):

    kwargs = {"json": data} if data is not None else {}

    response = api_client.request(
        method,
        path,
        **kwargs
    )

    assert response.status_code == 401

    assert response.headers[
        "WWW-Authenticate"
    ] == "Bearer"


def test_api_unverified_token(api_client):

    response = api_client.get(
        "/events",
        headers={
            "Authorization":
                "Bearer unverified-test-token"
        }
    )

    assert response.status_code == 401


def test_events_openapi(test_app):

    paths = test_app.openapi()["paths"]

    expected = {
        "/events": {"get", "post"},
        "/events/{event_id}": {
            "get", "patch", "delete"
        }
    }

    for path, methods in expected.items():

        assert set(paths[path]) == methods

        for operation in paths[path].values():

            assert operation["tags"] == ["Events"]

            assert "401" in operation["responses"]
            assert "404" in operation["responses"]
            assert "503" in operation["responses"]

            assert operation.get("security")
