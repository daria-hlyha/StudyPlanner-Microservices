
"""
Автоматизовані тести навчальних сесій Study Plan Service.

Перевірка схем, бізнес-логіки, навчального контексту,
часових інтервалів та REST API.
"""

from datetime import datetime, timezone
from unittest.mock import MagicMock, patch
from uuid import UUID

import pytest

from pydantic import ValidationError
from psycopg.errors import ForeignKeyViolation

from dependencies import PaginationParams
from dictionaries import SESSION_TYPES

from exceptions import (
    BadRequestError,
    ConflictError,
    NotFoundError
)

from schemas.sessions import (
    SessionCreate,
    SessionUpdate
)

from services import sessions as service


# ==========================================================
# 1. ТЕСТОВІ ДАНІ
# ==========================================================

USER_ID = UUID("11111111-1111-4111-8111-111111111111")
PLAN_ID = UUID("33333333-3333-4333-8333-333333333333")
SUBJECT_ID = UUID("44444444-4444-4444-8444-444444444444")
MODULE_ID = UUID("55555555-5555-4555-8555-555555555555")
TASK_ID = UUID("77777777-7777-4777-8777-777777777777")
SESSION_ID = UUID("99999999-9999-4999-8999-999999999999")

ITEM_PATH = f"/sessions/{SESSION_ID}"

START = datetime(
    2026, 12, 15, 16, 0,
    tzinfo=timezone.utc
)

END = datetime(
    2026, 12, 15, 17, 30,
    tzinfo=timezone.utc
)


def session_data(**fields):
    """Базові вхідні дані навчальної сесії."""

    return {
        "session_type": "defense_preparation",
        "title": "Підготовка до захисту",
        "start_at": START,
        "end_at": END,
        **fields
    }


@pytest.fixture
def session_record():

    return {
        "id": SESSION_ID,
        "user_id": USER_ID,
        "subject_id": SUBJECT_ID,
        "plan_id": PLAN_ID,
        "task_id": TASK_ID,
        "session_type": "defense_preparation",
        "title": "Підготовка до захисту",
        "description": "Повторення матеріалу",
        "start_at": START,
        "end_at": END,
        "direct_links": {
            "subject_id": None,
            "plan_id": None,
            "task_id": str(TASK_ID)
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
def mock_service(mock_connection, session_record):

    with (
        patch(
            "services.sessions.write_transaction",
            return_value=mock_connection
        ) as transaction,

        patch(
            "services.sessions.get_connection",
            return_value=mock_connection
        ),

        patch(
            "services.sessions.plans_repository"
        ) as plans,

        patch(
            "services.plan_access.repository",
            plans
        ),

        patch(
            "services.sessions.subjects_repository"
        ) as subjects,

        patch(
            "services.sessions.tasks_repository"
        ) as tasks,

        patch(
            "services.plan_access.tasks_repository",
            tasks
        ),

        patch(
            "services.sessions.modules_repository"
        ) as modules,

        patch(
            "services.plan_access.modules_repository",
            modules
        ),

        patch(
            "services.sessions.plan_subjects_repository"
        ) as links,

        patch(
            "services.sessions.repository"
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

        links.plan_subject_exists.return_value = True

        repository.create_session.return_value = session_record
        repository.get_session.return_value = session_record
        repository.get_session_context.return_value = {
            "user_id": USER_ID,
            "plan_id": PLAN_ID
        }

        repository.update_session.return_value = session_record

        repository.list_sessions.return_value = (
            [session_record], 1
        )

        repository.delete_session.return_value = True

        yield {
            "transaction": transaction,
            "plans": plans,
            "subjects": subjects,
            "tasks": tasks,
            "modules": modules,
            "links": links,
            "repository": repository
        }


# ==========================================================
# 2. ПЕРЕВІРКА PYDANTIC-СХЕМ
# ==========================================================

def test_minimal_session():

    result = SessionCreate(**session_data())

    assert result.subject_id is None
    assert result.plan_id is None
    assert result.task_id is None
    assert result.description is None


@pytest.mark.parametrize(
    "session_type",
    list(SESSION_TYPES)
)
def test_allowed_session_types(session_type):

    result = SessionCreate(
        **session_data(session_type=session_type)
    )

    assert result.session_type == session_type


def test_title_strip():

    result = SessionCreate(
        **session_data(title="  Підготовка до іспиту  ")
    )

    assert result.title == "Підготовка до іспиту"


@pytest.mark.parametrize(
    "field",
    ["session_type", "title", "start_at", "end_at"]
)
def test_missing_required_create_fields(field):

    values = session_data()
    values.pop(field)

    with pytest.raises(ValidationError):
        SessionCreate(**values)


@pytest.mark.parametrize(
    "fields",
    [
        {"session_type": None},
        {"session_type": "unknown"},
        {"title": None},
        {"title": ""},
        {"title": "   "},
        {"title": "A" * 256},
        {"start_at": None},
        {"end_at": None},
        {"start_at": "2026-12-15T18:00:00"},
        {"end_at": "2026-12-15T19:30:00"},
        {"subject_id": "invalid"},
        {"plan_id": "invalid"},
        {"task_id": "invalid"},
        {"user_id": USER_ID},
        {"module_id": MODULE_ID},
        {"duration": 90},
        {"status": "completed"}
    ]
)
def test_invalid_create_schema(fields):

    with pytest.raises(ValidationError):
        SessionCreate(**session_data(**fields))


@pytest.mark.parametrize(
    "field",
    ["session_type", "title", "start_at", "end_at"]
)
def test_required_update_fields(field):

    with pytest.raises(ValidationError):
        SessionUpdate(**{field: None})


@pytest.mark.parametrize(
    "field",
    ["subject_id", "plan_id", "task_id", "description"]
)
def test_nullable_update_fields(field):

    result = SessionUpdate(**{field: None})

    assert result.model_dump(
        exclude_unset=True
    ) == {field: None}


@pytest.mark.parametrize(
    "fields",
    [
        {"title": ""},
        {"session_type": "unknown"},
        {"start_at": "2026-12-15T18:00:00"},
        {"user_id": USER_ID},
        {"module_id": MODULE_ID},
        {"direct_links": {}}
    ]
)
def test_invalid_update_schema(fields):

    with pytest.raises(ValidationError):
        SessionUpdate(**fields)


# ==========================================================
# 3. НАВЧАЛЬНИЙ КОНТЕКСТ
# ==========================================================

@pytest.mark.parametrize(
    "subject_id,plan_id,task_id",
    [
        (None, None, None),
        (SUBJECT_ID, None, None),
        (None, PLAN_ID, None),
        (SUBJECT_ID, PLAN_ID, None),
        (None, None, TASK_ID)
    ]
)
def test_valid_session_context(
    mock_service,
    mock_connection,
    subject_id,
    plan_id,
    task_id
):

    service.validate_session_context(
        mock_connection,
        USER_ID,
        {
            "subject_id": subject_id,
            "plan_id": plan_id,
            "task_id": task_id
        }
    )


def test_task_context_inheritance(
    mock_service,
    mock_connection
):

    service.validate_session_context(
        mock_connection,
        USER_ID,
        {
            "subject_id": None,
            "plan_id": None,
            "task_id": TASK_ID
        }
    )

    mock_service["tasks"].get_task.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        task_id=TASK_ID
    )

    mock_service["plans"].get_plan.assert_not_called()
    mock_service["subjects"].get_subject.assert_not_called()
    mock_service["links"].plan_subject_exists.assert_not_called()


@pytest.mark.parametrize(
    "fields",
    [
        {"task_id": TASK_ID, "plan_id": PLAN_ID},
        {"task_id": TASK_ID, "subject_id": SUBJECT_ID},
        {
            "task_id": TASK_ID,
            "plan_id": PLAN_ID,
            "subject_id": SUBJECT_ID
        }
    ]
)
def test_conflicting_session_context(
    mock_service,
    mock_connection,
    fields
):

    with pytest.raises(BadRequestError):

        service.validate_session_context(
            mock_connection,
            USER_ID,
            fields
        )

    mock_service["tasks"].get_task.assert_not_called()


@pytest.mark.parametrize(
    "resource,operation,field,value",
    [
        ("plans", "get_plan", "plan_id", PLAN_ID),
        ("subjects", "get_subject", "subject_id", SUBJECT_ID),
        ("tasks", "get_task", "task_id", TASK_ID)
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

        service.validate_session_context(
            mock_connection,
            USER_ID,
            {field: value}
        )


def test_subject_not_assigned(
    mock_service,
    mock_connection
):

    mock_service[
        "links"
    ].plan_subject_exists.return_value = False

    with pytest.raises(ConflictError):

        service.validate_session_context(
            mock_connection,
            USER_ID,
            {
                "plan_id": PLAN_ID,
                "subject_id": SUBJECT_ID
            }
        )


# ==========================================================
# 4. СТВОРЕННЯ СЕСІЙ ТА ЧАСОВІ ІНТЕРВАЛИ
# ==========================================================

def test_create_session_utc(
    mock_service,
    mock_connection
):

    data = SessionCreate(
        **session_data(
            task_id=TASK_ID,
            start_at="2026-12-15T18:00:00+02:00",
            end_at="2026-12-15T19:30:00+02:00"
        )
    )

    result = service.create_session(USER_ID, data)

    mock_service["transaction"].assert_called_once_with(
        USER_ID
    )

    arguments = mock_service[
        "repository"
    ].create_session.call_args.kwargs

    assert arguments["connection"] == mock_connection
    assert arguments["user_id"] == USER_ID

    values = arguments["data"]

    assert values["start_at"] == START
    assert values["end_at"] == END

    assert values["start_at"].utcoffset().total_seconds() == 0
    assert values["end_at"].utcoffset().total_seconds() == 0

    assert result.id == SESSION_ID
    assert result.plan_id == PLAN_ID
    assert result.subject_id == SUBJECT_ID
    assert result.direct_links.task_id == TASK_ID


@pytest.mark.parametrize(
    "start_at,end_at",
    [
        (START, START),
        (END, START),
        (
            "2026-12-15T18:00:00+02:00",
            "2026-12-15T16:00:00Z"
        )
    ]
)
def test_invalid_create_interval(start_at, end_at):

    data = SessionCreate(
        **session_data(
            start_at=start_at,
            end_at=end_at
        )
    )

    with patch(
        "services.sessions.write_transaction"
    ) as transaction:

        with pytest.raises(BadRequestError):
            service.create_session(USER_ID, data)

        transaction.assert_not_called()


# ==========================================================
# 5. ОТРИМАННЯ НАВЧАЛЬНИХ СЕСІЙ
# ==========================================================

def test_list_sessions(
    mock_service,
    mock_connection
):

    result = service.list_sessions(
        user_id=USER_ID,
        pagination=PaginationParams(limit=10, offset=0),
        plan_id=PLAN_ID,
        subject_id=SUBJECT_ID,
        task_id=TASK_ID,
        module_id=MODULE_ID,
        session_type="defense_preparation",
        date_from=START,
        date_to=END,
        search="Підготовка"
    )

    mock_service["repository"].list_sessions.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        limit=10,
        offset=0,
        plan_id=PLAN_ID,
        subject_id=SUBJECT_ID,
        task_id=TASK_ID,
        module_id=MODULE_ID,
        session_type="defense_preparation",
        date_from=START,
        date_to=END,
        search="Підготовка"
    )

    assert result.total == 1
    assert result.items[0].id == SESSION_ID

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

        service.list_sessions(
            USER_ID,
            PaginationParams(),
            **{field: value}
        )

    mock_service[
        "repository"
    ].list_sessions.assert_not_called()


def test_invalid_list_interval():

    with patch(
        "services.sessions.get_connection"
    ) as connection:

        with pytest.raises(BadRequestError):

            service.list_sessions(
                USER_ID,
                PaginationParams(),
                date_from=END,
                date_to=START
            )

        connection.assert_not_called()


def test_get_session(mock_service):

    result = service.get_session(
        USER_ID,
        SESSION_ID
    )

    assert result.id == SESSION_ID
    assert result.task_id == TASK_ID
    assert result.plan_id == PLAN_ID


# ==========================================================
# 6. ЧАСТКОВЕ ОНОВЛЕННЯ
# ==========================================================

def test_update_session_description(
    mock_service,
    mock_connection,
    session_record
):

    repository = mock_service["repository"]

    repository.update_session.return_value = {
        **session_record,
        "description": None
    }

    result = service.update_session(
        USER_ID,
        SESSION_ID,
        SessionUpdate(description=None)
    )

    repository.update_session.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        session_id=SESSION_ID,
        data={"description": None}
    )

    assert result.description is None

    mock_service["tasks"].get_task.assert_not_called()


def test_update_session_time(
    mock_service,
    session_record
):

    new_start = datetime(
        2026, 12, 15, 16, 30,
        tzinfo=timezone.utc
    )

    repository = mock_service["repository"]

    repository.update_session.return_value = {
        **session_record,
        "start_at": new_start
    }

    result = service.update_session(
        USER_ID,
        SESSION_ID,
        SessionUpdate(
            start_at="2026-12-15T18:30:00+02:00"
        )
    )

    values = repository.update_session.call_args.kwargs["data"]

    assert values["start_at"] == new_start

    assert values["start_at"].utcoffset().total_seconds() == 0

    assert result.start_at == new_start
    assert result.end_at == END


@pytest.mark.parametrize(
    "fields",
    [
        {"start_at": END},
        {"end_at": START},
        {"start_at": END, "end_at": START}
    ]
)
def test_invalid_partial_time_update(
    mock_service,
    fields
):

    with pytest.raises(BadRequestError):

        service.update_session(
            USER_ID,
            SESSION_ID,
            SessionUpdate(**fields)
        )

    mock_service[
        "repository"
    ].update_session.assert_not_called()


def test_update_session_context(
    mock_service,
    mock_connection,
    session_record
):

    repository = mock_service["repository"]

    repository.update_session.return_value = {
        **session_record,
        "task_id": None,
        "direct_links": {
            "task_id": None,
            "plan_id": str(PLAN_ID),
            "subject_id": str(SUBJECT_ID)
        }
    }

    result = service.update_session(
        USER_ID,
        SESSION_ID,
        SessionUpdate(
            task_id=None,
            plan_id=PLAN_ID,
            subject_id=SUBJECT_ID
        )
    )

    repository.update_session.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        session_id=SESSION_ID,
        data={
            "task_id": None,
            "plan_id": PLAN_ID,
            "subject_id": SUBJECT_ID
        }
    )

    assert result.task_id is None
    assert result.direct_links.plan_id == PLAN_ID
    assert result.direct_links.subject_id == SUBJECT_ID


def test_update_preserves_inherited_context(
    mock_service,
    mock_connection
):

    result = service.update_session(
        USER_ID,
        SESSION_ID,
        SessionUpdate(task_id=TASK_ID)
    )

    mock_service["tasks"].get_task.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        task_id=TASK_ID
    )

    assert result.direct_links.plan_id is None
    assert result.direct_links.subject_id is None


def test_update_conflicting_context(mock_service):

    # Сесія вже пов'язана із завданням.
    # Додавати прямий план без очищення task_id не можна.
    with pytest.raises(BadRequestError):

        service.update_session(
            USER_ID,
            SESSION_ID,
            SessionUpdate(plan_id=PLAN_ID)
        )

    mock_service[
        "repository"
    ].update_session.assert_not_called()


def test_empty_update():

    with patch(
        "services.sessions.write_transaction"
    ) as transaction:

        with pytest.raises(BadRequestError):

            service.update_session(
                USER_ID,
                SESSION_ID,
                SessionUpdate()
            )

        transaction.assert_not_called()


@pytest.mark.parametrize(
    "operation",
    ["get_session", "update_session", "delete_session"]
)
def test_session_not_found(mock_service, operation):

    repository = mock_service["repository"]

    repository.get_session.return_value = None
    repository.update_session.return_value = None
    repository.delete_session.return_value = False

    args = [USER_ID, SESSION_ID]

    if operation == "update_session":
        args.append(SessionUpdate(title="Test"))

    with pytest.raises(NotFoundError):
        getattr(service, operation)(*args)


# ==========================================================
# 7. ВИДАЛЕННЯ ТА ОБРОБКА КОНФЛІКТІВ
# ==========================================================

def test_delete_session(
    mock_service,
    mock_connection
):

    result = service.delete_session(
        USER_ID,
        SESSION_ID
    )

    mock_service["transaction"].assert_called_once_with(
        USER_ID
    )

    mock_service["repository"].delete_session.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        session_id=SESSION_ID
    )

    assert result is None

    mock_service["tasks"].get_task.assert_not_called()


@pytest.mark.parametrize(
    "operation",
    ["create_session", "update_session", "delete_session"]
)
def test_foreign_key_conflict(mock_service, operation):

    repository = mock_service["repository"]

    getattr(
        repository,
        operation
    ).side_effect = ForeignKeyViolation("Test conflict")

    if operation == "create_session":

        args = [
            USER_ID,
            SessionCreate(**session_data())
        ]

    elif operation == "update_session":

        args = [
            USER_ID,
            SESSION_ID,
            SessionUpdate(title="Updated")
        ]

    else:

        args = [USER_ID, SESSION_ID]

    with pytest.raises(ConflictError):
        getattr(service, operation)(*args)


# ==========================================================
# 8. REST API
# ==========================================================

API_CASES = [
    (
        "POST",
        "/sessions",
        "create_session",
        201,
        {
            "session_type": "self_study",
            "title": "Test",
            "start_at": START.isoformat(),
            "end_at": END.isoformat()
        }
    ),
    ("GET", "/sessions", "list_sessions", 200, None),
    ("GET", ITEM_PATH, "get_session", 200, None),
    (
        "PATCH",
        ITEM_PATH,
        "update_session",
        200,
        {"title": "Updated"}
    ),
    ("DELETE", ITEM_PATH, "delete_session", 204, None)
]


@pytest.mark.parametrize(
    "method,path,target,code,data",
    API_CASES
)
def test_api_success(
    authenticated_client,
    session_record,
    method,
    path,
    target,
    code,
    data
):

    result = session_record

    if target == "list_sessions":

        result = {
            "items": [session_record],
            "total": 1,
            "limit": 50,
            "offset": 0
        }

    elif target == "delete_session":

        result = None

    elif target == "update_session":

        result = {
            **session_record,
            "title": "Updated"
        }

    kwargs = {"json": data} if data is not None else {}

    with patch(
        f"services.sessions.{target}",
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
    if target in ("list_sessions", "get_session"):

        assert operation.call_args.kwargs["token"] == (
            "test-token"
        )

    if path == ITEM_PATH:

        assert operation.call_args.kwargs[
            "session_id"
        ] == SESSION_ID

    if method == "DELETE":

        assert response.content == b""

    elif target == "list_sessions":

        assert response.json()["total"] == 1

    else:

        assert response.json()["id"] == str(SESSION_ID)


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": 101},
        {"offset": -1},
        {"plan_id": "invalid"},
        {"subject_id": "invalid"},
        {"task_id": "invalid"},
        {"module_id": "invalid"},
        {"session_type": "unknown"},
        {"date_from": "invalid"},
        {"date_to": "2026-12-15T19:30:00"},
        {"search": ""}
    ]
)
def test_api_invalid_filters(
    authenticated_client,
    params
):

    response = authenticated_client.get(
        "/sessions",
        params=params
    )

    assert response.status_code == 422


def test_api_empty_update(authenticated_client):

    response = authenticated_client.patch(
        ITEM_PATH,
        json={}
    )

    assert response.status_code == 400


def test_api_invalid_uuid(authenticated_client):

    response = authenticated_client.get(
        "/sessions/invalid"
    )

    assert response.status_code == 422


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
        "services.sessions.delete_session",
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
        "/sessions",
        headers={
            "Authorization": "Bearer unverified-test-token"
        }
    )

    assert response.status_code == 401


def test_sessions_openapi(test_app):

    paths = test_app.openapi()["paths"]

    expected = {
        "/sessions": {"get", "post"},
        "/sessions/{session_id}": {
            "get", "patch", "delete"
        }
    }

    for path, methods in expected.items():

        assert set(paths[path]) == methods

        for operation in paths[path].values():

            assert operation["tags"] == ["Sessions"]

            assert "401" in operation["responses"]
            assert "404" in operation["responses"]
            assert "503" in operation["responses"]

            assert operation.get("security")
