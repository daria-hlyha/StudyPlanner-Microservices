
"""
Автоматизовані тести навчальних завдань Study Plan Service.

Перевірка схем, бізнес-логіки, REST API,
навчального контексту та обробки винятків.
"""

from datetime import datetime, timezone
from unittest.mock import MagicMock, patch
from uuid import UUID

import pytest

from pydantic import ValidationError
from psycopg.errors import ForeignKeyViolation

from dependencies import PaginationParams

from dictionaries import TASK_TYPES

from exceptions import (
    BadRequestError,
    ConflictError,
    NotFoundError
)

from schemas.tasks import (
    TaskCreate,
    TaskUpdate
)

from services import tasks as service


# ==========================================================
# 1. ТЕСТОВІ ДАНІ
# ==========================================================

USER_ID = UUID(
    "11111111-1111-4111-8111-111111111111"
)

PLAN_ID = UUID(
    "33333333-3333-4333-8333-333333333333"
)

SUBJECT_ID = UUID(
    "44444444-4444-4444-8444-444444444444"
)

MODULE_ID = UUID(
    "55555555-5555-4555-8555-555555555555"
)

OTHER_SUBJECT_ID = UUID(
    "66666666-6666-4666-8666-666666666666"
)

TASK_ID = UUID(
    "77777777-7777-4777-8777-777777777777"
)

ITEM_PATH = f"/tasks/{TASK_ID}"


@pytest.fixture
def task_record():

    timestamp = datetime(
        2026, 11, 28, 12, 0,
        tzinfo=timezone.utc
    )

    return {
        "id": TASK_ID,
        "user_id": USER_ID,
        "subject_id": SUBJECT_ID,
        "plan_id": PLAN_ID,
        "module_id": MODULE_ID,
        "task_type": "practical_work",
        "task_number": 3,
        "title": "Практична робота №3",
        "description": "Розробка мікросервісу",
        "direct_links": {
            "subject_id": None,
            "plan_id": None,
            "module_id": str(MODULE_ID)
        },
        "created_at": timestamp,
        "updated_at": timestamp
    }


@pytest.fixture
def mock_connection():

    connection = MagicMock()

    connection.__enter__.return_value = connection
    connection.__exit__.return_value = False

    return connection


@pytest.fixture
def mock_service(mock_connection, task_record):

    with (
        patch(
            "services.tasks.write_transaction",
            return_value=mock_connection
        ) as transaction,

        patch(
            "services.tasks.get_connection",
            return_value=mock_connection
        ),

        patch(
            "services.tasks.plans_repository"
        ) as plans,

        patch(
            "services.plan_access.repository",
            plans
        ),

        patch(
            "services.tasks.subjects_repository"
        ) as subjects,

        patch(
            "services.tasks.modules_repository"
        ) as modules,

        patch(
            "services.tasks.plan_subjects_repository"
        ) as links,

        patch(
            "services.tasks.repository"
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

        modules.get_module.return_value = {
            "id": MODULE_ID,
            "plan_id": PLAN_ID,
            "subject_id": SUBJECT_ID
        }
        modules.get_module_plan_id.return_value = PLAN_ID

        links.plan_subject_exists.return_value = True

        repository.create_task.return_value = task_record
        repository.get_task.return_value = task_record

        repository.get_task_context.return_value = {
            "user_id": USER_ID,
            "plan_id": PLAN_ID
        }

        repository.update_task.return_value = task_record

        repository.list_tasks.return_value = (
            [task_record],
            1
        )

        repository.has_task_dependencies.return_value = False
        repository.delete_task.return_value = True

        yield {
            "transaction": transaction,
            "plans": plans,
            "subjects": subjects,
            "modules": modules,
            "links": links,
            "repository": repository
        }


# ==========================================================
# 2. PYDANTIC-СХЕМИ
# ==========================================================

def test_minimal_task():

    result = TaskCreate(
        task_type="homework",
        title="Самостійне завдання"
    )

    assert result.plan_id is None
    assert result.subject_id is None
    assert result.module_id is None
    assert result.task_number is None
    assert result.description is None


@pytest.mark.parametrize(
    "task_type",
    list(TASK_TYPES)
)
def test_allowed_task_types(task_type):

    result = TaskCreate(
        task_type=task_type,
        title="Test"
    )

    assert result.task_type == task_type


@pytest.mark.parametrize(
    "number",
    [None, 1, 10, 32767]
)
def test_valid_task_number(number):

    result = TaskCreate(
        task_type="practical_work",
        title="Test",
        task_number=number
    )

    assert result.task_number == number


@pytest.mark.parametrize(
    "number",
    [0, -1, 32768, 1.5, "5", True]
)
def test_invalid_task_number(number):

    with pytest.raises(ValidationError):

        TaskCreate(
            task_type="practical_work",
            title="Test",
            task_number=number
        )

    with pytest.raises(ValidationError):

        TaskUpdate(task_number=number)


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"title": "Test"},
        {"task_type": "homework"},
        {"task_type": "unknown", "title": "Test"},
        {"task_type": None, "title": "Test"},
        {"task_type": "homework", "title": None},
        {"task_type": "homework", "title": ""},
        {"task_type": "homework", "title": "   "},
        {"task_type": "homework", "title": "A" * 256},
        {
            "task_type": "homework",
            "title": "Test",
            "module_id": "invalid"
        },
        {
            "task_type": "homework",
            "title": "Test",
            "user_id": USER_ID
        },
        {
            "task_type": "homework",
            "title": "Test",
            "status": "completed"
        }
    ]
)
def test_invalid_create_schema(data):

    with pytest.raises(ValidationError):

        TaskCreate(**data)


@pytest.mark.parametrize(
    "field",
    [
        "subject_id",
        "plan_id",
        "module_id",
        "description",
        "task_number"
    ]
)
def test_nullable_update_fields(field):

    result = TaskUpdate(**{field: None})

    assert result.model_dump(
        exclude_unset=True
    ) == {field: None}


@pytest.mark.parametrize(
    "data",
    [
        {"title": None},
        {"title": ""},
        {"task_type": None},
        {"task_type": "unknown"},
        {"user_id": USER_ID},
        {"status": "completed"},
        {"direct_links": {}}
    ]
)
def test_invalid_update_schema(data):

    with pytest.raises(ValidationError):

        TaskUpdate(**data)


# ==========================================================
# 3. НАВЧАЛЬНИЙ КОНТЕКСТ
# ==========================================================

@pytest.mark.parametrize(
    "subject_id,plan_id,module_id",
    [
        (None, None, None),
        (SUBJECT_ID, None, None),
        (None, PLAN_ID, None),
        (SUBJECT_ID, PLAN_ID, None),
        (None, None, MODULE_ID)
    ]
)
def test_valid_task_context(
    mock_service,
    mock_connection,
    subject_id,
    plan_id,
    module_id
):

    data = {
        "subject_id": subject_id,
        "plan_id": plan_id,
        "module_id": module_id
    }

    result = service.validate_task_context(
        mock_connection,
        USER_ID,
        data
    )

    assert result == data


def test_normalize_inherited_subject(
    mock_service,
    mock_connection
):

    result = service.validate_task_context(
        mock_connection,
        USER_ID,
        {
            "subject_id": SUBJECT_ID,
            "plan_id": None,
            "module_id": MODULE_ID
        }
    )

    assert result["subject_id"] is None
    assert result["plan_id"] is None
    assert result["module_id"] == MODULE_ID


def test_general_module_with_own_subject(
    mock_service,
    mock_connection
):

    mock_service["modules"].get_module.return_value = {
        "id": MODULE_ID,
        "plan_id": PLAN_ID,
        "subject_id": None
    }

    result = service.validate_task_context(
        mock_connection,
        USER_ID,
        {
            "subject_id": SUBJECT_ID,
            "plan_id": None,
            "module_id": MODULE_ID
        }
    )

    assert result["subject_id"] == SUBJECT_ID

    mock_service["links"].plan_subject_exists.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        plan_id=PLAN_ID,
        subject_id=SUBJECT_ID
    )


def test_plan_and_module_conflict(
    mock_service,
    mock_connection
):

    with pytest.raises(BadRequestError):

        service.validate_task_context(
            mock_connection,
            USER_ID,
            {
                "subject_id": None,
                "plan_id": PLAN_ID,
                "module_id": MODULE_ID
            }
        )


def test_subject_module_conflict(
    mock_service,
    mock_connection
):

    with pytest.raises(ConflictError):

        service.validate_task_context(
            mock_connection,
            USER_ID,
            {
                "subject_id": OTHER_SUBJECT_ID,
                "plan_id": None,
                "module_id": MODULE_ID
            }
        )


def test_subject_not_assigned_to_plan(
    mock_service,
    mock_connection
):

    mock_service[
        "links"
    ].plan_subject_exists.return_value = False

    with pytest.raises(ConflictError):

        service.validate_task_context(
            mock_connection,
            USER_ID,
            {
                "subject_id": SUBJECT_ID,
                "plan_id": PLAN_ID,
                "module_id": None
            }
        )


@pytest.mark.parametrize(
    "resource,operation,field,value",
    [
        ("plans", "get_plan", "plan_id", PLAN_ID),
        ("subjects", "get_subject", "subject_id", SUBJECT_ID),
        ("modules", "get_module", "module_id", MODULE_ID)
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

    data = {
        "subject_id": None,
        "plan_id": None,
        "module_id": None
    }

    data[field] = value

    with pytest.raises(NotFoundError):

        service.validate_task_context(
            mock_connection,
            USER_ID,
            data
        )


# ==========================================================
# 4. CRUD ТА ОНОВЛЕННЯ КОНТЕКСТУ
# ==========================================================

def test_create_task(mock_service, mock_connection):

    data = TaskCreate(
        module_id=MODULE_ID,
        subject_id=SUBJECT_ID,
        task_type="practical_work",
        title="Test"
    )

    result = service.create_task(USER_ID, data)

    mock_service["transaction"].assert_called_once_with(
        USER_ID
    )

    normalized = data.model_dump()
    normalized["subject_id"] = None

    mock_service["repository"].create_task.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        data=normalized
    )

    assert result.plan_id == PLAN_ID
    assert result.subject_id == SUBJECT_ID
    assert result.direct_links.subject_id is None


def test_list_tasks(mock_service, mock_connection):

    result = service.list_tasks(
        user_id=USER_ID,
        pagination=PaginationParams(
            limit=10,
            offset=0
        ),
        plan_id=PLAN_ID,
        subject_id=SUBJECT_ID,
        module_id=MODULE_ID,
        task_type="practical_work",
        search="Практична"
    )

    mock_service["repository"].list_tasks.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        limit=10,
        offset=0,
        plan_id=PLAN_ID,
        subject_id=SUBJECT_ID,
        module_id=MODULE_ID,
        task_type="practical_work",
        search="Практична"
    )

    assert result.total == 1

    cursor = (
        mock_connection.cursor.return_value
        .__enter__.return_value
    )

    query = cursor.execute.call_args.args[0]

    assert "REPEATABLE READ" in query
    assert "READ ONLY" in query


def test_get_task(mock_service):

    result = service.get_task(
        USER_ID,
        TASK_ID
    )

    assert result.id == TASK_ID
    assert result.plan_id == PLAN_ID
    assert result.direct_links.plan_id is None


def test_update_without_context_change(
    mock_service,
    mock_connection,
    task_record
):

    repository = mock_service["repository"]

    repository.has_task_dependencies.return_value = True

    repository.update_task.return_value = {
        **task_record,
        "title": "Оновлене завдання"
    }

    result = service.update_task(
        USER_ID,
        TASK_ID,
        TaskUpdate(title="Оновлене завдання")
    )

    repository.has_task_dependencies.assert_not_called()

    repository.update_task.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        task_id=TASK_ID,
        data={"title": "Оновлене завдання"}
    )

    assert result.title == "Оновлене завдання"


def test_update_task_context(
    mock_service,
    mock_connection,
    task_record
):

    repository = mock_service["repository"]

    repository.update_task.return_value = {
        **task_record,
        "module_id": None,
        "direct_links": {
            "module_id": None,
            "plan_id": str(PLAN_ID),
            "subject_id": str(SUBJECT_ID)
        }
    }

    result = service.update_task(
        USER_ID,
        TASK_ID,
        TaskUpdate(
            module_id=None,
            plan_id=PLAN_ID,
            subject_id=SUBJECT_ID
        )
    )

    repository.has_task_dependencies.assert_called_once()

    repository.update_task.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        task_id=TASK_ID,
        data={
            "module_id": None,
            "plan_id": PLAN_ID,
            "subject_id": SUBJECT_ID
        }
    )

    assert result.module_id is None
    assert result.direct_links.plan_id == PLAN_ID


def test_context_change_with_dependencies(mock_service):

    repository = mock_service["repository"]

    repository.has_task_dependencies.return_value = True

    with pytest.raises(ConflictError):

        service.update_task(
            USER_ID,
            TASK_ID,
            TaskUpdate(
                module_id=None,
                plan_id=PLAN_ID
            )
        )

    repository.update_task.assert_not_called()


def test_same_context_with_dependencies(mock_service):

    repository = mock_service["repository"]

    repository.has_task_dependencies.return_value = True

    result = service.update_task(
        USER_ID,
        TASK_ID,
        TaskUpdate(module_id=MODULE_ID)
    )

    repository.has_task_dependencies.assert_not_called()

    repository.update_task.assert_called_once()

    assert result.module_id == MODULE_ID


def test_empty_update():

    with patch(
        "services.tasks.write_transaction"
    ) as transaction:

        with pytest.raises(BadRequestError):

            service.update_task(
                USER_ID,
                TASK_ID,
                TaskUpdate()
            )

    transaction.assert_not_called()


@pytest.mark.parametrize(
    "operation",
    ["get_task", "update_task", "delete_task"]
)
def test_task_not_found(mock_service, operation):

    repository = mock_service["repository"]

    repository.get_task.return_value = None

    args = [USER_ID, TASK_ID]

    if operation == "update_task":

        args.append(TaskUpdate(title="Test"))

    with pytest.raises(NotFoundError):

        getattr(service, operation)(*args)

    repository.delete_task_sessions.assert_not_called()
    repository.delete_task_events.assert_not_called()


# ==========================================================
# 5. БЕЗПЕЧНЕ ВИДАЛЕННЯ
# ==========================================================

def test_safe_delete_operation_order(
    mock_service,
    mock_connection
):

    repository = mock_service["repository"]

    service.delete_task(
        USER_ID,
        TASK_ID
    )

    assert [
        call[0]
        for call in repository.method_calls
    ] == [
        "get_task",
        "delete_task_sessions",
        "delete_task_events",
        "delete_task"
    ]

    for operation in [
        repository.delete_task_sessions,
        repository.delete_task_events
    ]:

        operation.assert_called_once_with(
            connection=mock_connection,
            user_id=USER_ID,
            task_id=TASK_ID
        )


@pytest.mark.parametrize(
    "operation",
    [
        "create_task",
        "update_task",
        "delete_task"
    ]
)
def test_foreign_key_conflict(
    mock_service,
    operation
):

    repository = mock_service["repository"]

    getattr(
        repository,
        operation
    ).side_effect = ForeignKeyViolation(
        "Test conflict"
    )

    if operation == "create_task":

        args = [
            USER_ID,
            TaskCreate(
                task_type="homework",
                title="Test"
            )
        ]

    elif operation == "update_task":

        args = [
            USER_ID,
            TASK_ID,
            TaskUpdate(title="Test")
        ]

    else:

        args = [USER_ID, TASK_ID]

    with pytest.raises(ConflictError):

        getattr(service, operation)(*args)


# ==========================================================
# 6. REST API
# ==========================================================

API_CASES = [
    (
        "POST",
        "/tasks",
        "create_task",
        201,
        {
            "task_type": "homework",
            "title": "Test"
        }
    ),
    ("GET", "/tasks", "list_tasks", 200, None),
    ("GET", ITEM_PATH, "get_task", 200, None),
    (
        "PATCH",
        ITEM_PATH,
        "update_task",
        200,
        {"title": "Updated"}
    ),
    ("DELETE", ITEM_PATH, "delete_task", 204, None)
]


@pytest.mark.parametrize(
    "method,path,target,code,data",
    API_CASES
)
def test_api_success(
    authenticated_client,
    task_record,
    method,
    path,
    target,
    code,
    data
):

    result = task_record

    if target == "list_tasks":

        result = {
            "items": [task_record],
            "total": 1,
            "limit": 50,
            "offset": 0
        }

    elif target == "delete_task":

        result = None

    elif target == "update_task":

        result = {
            **task_record,
            "title": "Updated"
        }

    kwargs = {}

    if data is not None:

        kwargs["json"] = data

    with patch(
        f"services.tasks.{target}",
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
    if target in ("list_tasks", "get_task"):

        assert operation.call_args.kwargs["token"] == (
            "test-token"
        )

    if path == ITEM_PATH:

        assert operation.call_args.kwargs[
            "task_id"
        ] == TASK_ID

    if method == "DELETE":

        assert response.content == b""

    elif target == "list_tasks":

        assert response.json()["total"] == 1

    else:

        assert response.json()["id"] == str(TASK_ID)


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": 101},
        {"offset": -1},
        {"plan_id": "invalid"},
        {"subject_id": "invalid"},
        {"module_id": "invalid"},
        {"task_type": "unknown"},
        {"search": ""}
    ]
)
def test_api_invalid_filters(
    authenticated_client,
    params
):

    response = authenticated_client.get(
        "/tasks",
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
        "services.tasks.delete_task",
        side_effect=error("Test error")
    ):

        response = authenticated_client.delete(
            ITEM_PATH
        )

    assert response.status_code == code


# ==========================================================
# 7. АВТЕНТИФІКАЦІЯ ТА OPENAPI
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

    kwargs = {}

    if data is not None:

        kwargs["json"] = data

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
        "/tasks",
        headers={
            "Authorization":
                "Bearer unverified-test-token"
        }
    )

    assert response.status_code == 401


def test_tasks_openapi(test_app):

    paths = test_app.openapi()["paths"]

    expected = {
        "/tasks": {"get", "post"},
        "/tasks/{task_id}": {
            "get",
            "patch",
            "delete"
        }
    }

    for path, methods in expected.items():

        assert set(paths[path]) == methods

        for operation in paths[path].values():

            assert operation["tags"] == ["Tasks"]

            assert "401" in operation["responses"]
            assert "503" in operation["responses"]

            assert operation.get("security")
