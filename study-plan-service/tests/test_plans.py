"""
Автоматизовані тести навчальних планів Study Plan Service.

Перевірка Pydantic-схем, бізнес-логіки, REST API,
прав власності та обробки винятків.
"""

from datetime import date, datetime, timezone
from unittest.mock import MagicMock, patch
from uuid import UUID

import pytest

from psycopg.errors import ForeignKeyViolation
from pydantic import ValidationError

from dependencies import PaginationParams
from dictionaries import PLAN_TYPES

from exceptions import (
    BadRequestError,
    ConflictError,
    NotFoundError
)

from schemas.plans import (
    PlanCreate,
    PlanUpdate
)

from services import plans as service


# ==========================================================
# 1. ТЕСТОВІ ДАНІ
# ==========================================================

USER_ID = UUID(
    "11111111-1111-4111-8111-111111111111"
)

PLAN_ID = UUID(
    "33333333-3333-4333-8333-333333333333"
)

PLAN_PATH = f"/plans/{PLAN_ID}"

STRUCTURE_PATH = f"{PLAN_PATH}/structure"


@pytest.fixture
def plan_data():
    """Коректні вхідні дані навчального плану."""

    return {
        "plan_type": "exam_preparation",
        "title": "Підготовка до зимової сесії",
        "description": "Підготовка до іспитів",
        "start_date": date(2026, 12, 1),
        "end_date": date(2026, 12, 23)
    }


@pytest.fixture
def plan_record(plan_data):
    """Імітація запису PostgreSQL."""

    timestamp = datetime(
        2026, 11, 28, 12, 0,
        tzinfo=timezone.utc
    )

    return {
        "id": PLAN_ID,
        "user_id": USER_ID,
        **plan_data,
        "created_at": timestamp,
        "updated_at": timestamp
    }


@pytest.fixture
def mock_connection():
    """Імітація підключення до PostgreSQL."""

    connection = MagicMock()

    connection.__enter__.return_value = connection
    connection.__exit__.return_value = False

    return connection


# ==========================================================
# 2. ПЕРЕВІРКА PYDANTIC-СХЕМ
# ==========================================================

def test_create_minimal_plan():

    result = PlanCreate(
        plan_type="academic",
        title="Навчальний план"
    )

    assert result.title == "Навчальний план"
    assert result.description is None
    assert result.start_date is None
    assert result.end_date is None


def test_create_full_plan(plan_data):

    result = PlanCreate(**plan_data)

    assert result.model_dump() == plan_data


def test_plan_title_strip():

    result = PlanCreate(
        plan_type="academic",
        title="  Навчальний план  "
    )

    assert result.title == "Навчальний план"


@pytest.mark.parametrize(
    "plan_type",
    list(PLAN_TYPES)
)
def test_allowed_plan_types(plan_type):

    result = PlanCreate(
        plan_type=plan_type,
        title="Test"
    )

    assert result.plan_type == plan_type


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"title": "Test"},
        {"plan_type": "academic"},
        {"plan_type": "unknown", "title": "Test"},
        {"plan_type": None, "title": "Test"},
        {"plan_type": "academic", "title": None},
        {"plan_type": "academic", "title": ""},
        {"plan_type": "academic", "title": "   "},
        {"plan_type": "academic", "title": "A" * 256},
        {
            "plan_type": "academic",
            "title": "Test",
            "start_date": "invalid"
        },
        {
            "plan_type": "academic",
            "title": "Test",
            "end_date": "2026-02-30"
        },
        {
            "plan_type": "academic",
            "title": "Test",
            "user_id": str(USER_ID)
        }
    ]
)
def test_invalid_create_schema(data):

    with pytest.raises(ValidationError):

        PlanCreate(**data)


def test_partial_update():

    result = PlanUpdate(
        title="Нова назва"
    )

    assert result.model_dump(
        exclude_unset=True
    ) == {
        "title": "Нова назва"
    }


@pytest.mark.parametrize(
    "field",
    [
        "description",
        "start_date",
        "end_date"
    ]
)
def test_nullable_update_fields(field):

    result = PlanUpdate(
        **{field: None}
    )

    assert result.model_dump(
        exclude_unset=True
    ) == {
        field: None
    }


@pytest.mark.parametrize(
    "data",
    [
        {"title": None},
        {"plan_type": None},
        {"title": ""},
        {"title": "A" * 256},
        {"plan_type": "unknown"},
        {"start_date": "invalid"},
        {"user_id": str(USER_ID)}
    ]
)
def test_invalid_update_schema(data):

    with pytest.raises(ValidationError):

        PlanUpdate(**data)


# ==========================================================
# 3. ПЕРЕВІРКА СЕРВІСНОГО РІВНЯ
# ==========================================================

@pytest.mark.parametrize(
    "start_date,end_date",
    [
        (None, None),
        (date(2026, 12, 1), None),
        (None, date(2026, 12, 23)),
        (date(2026, 12, 1), date(2026, 12, 23)),
        (date(2026, 12, 1), date(2026, 12, 1))
    ]
)
def test_service_create_valid_dates(
    plan_record,
    mock_connection,
    start_date,
    end_date
):

    data = PlanCreate(
        plan_type="academic",
        title="Test",
        start_date=start_date,
        end_date=end_date
    )

    record = {
        **plan_record,
        **data.model_dump()
    }

    with (
        patch(
            "services.plans.write_transaction",
            return_value=mock_connection
        ) as transaction,

        patch(
            "services.plans.repository.create_plan",
            return_value=record
        ) as repository
    ):

        result = service.create_plan(
            USER_ID,
            data
        )

    transaction.assert_called_once_with(USER_ID)

    repository.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        data=data.model_dump()
    )

    assert result.start_date == start_date
    assert result.end_date == end_date


def test_service_create_invalid_dates():

    data = PlanCreate(
        plan_type="academic",
        title="Test",
        start_date=date(2026, 12, 25),
        end_date=date(2026, 12, 23)
    )

    with patch(
        "services.plans.write_transaction"
    ) as transaction:

        with pytest.raises(BadRequestError):

            service.create_plan(USER_ID, data)

    transaction.assert_not_called()


def test_service_list_plans(
    plan_record,
    mock_connection
):

    with (
        patch(
            "services.plans.get_connection",
            return_value=mock_connection
        ),

        patch(
            "services.plans.repository.list_plans",
            return_value=([plan_record], 1)
        ) as repository
    ):

        result = service.list_plans(
            user_id=USER_ID,
            pagination=PaginationParams(
                limit=10,
                offset=0
            ),
            search="сесії",
            plan_type="exam_preparation"
        )

    repository.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        limit=10,
        offset=0,
        search="сесії",
        plan_type="exam_preparation"
    )

    assert result.total == 1
    assert result.items[0].id == PLAN_ID

    cursor = (
        mock_connection.cursor.return_value
        .__enter__.return_value
    )

    query = cursor.execute.call_args.args[0]

    assert "REPEATABLE READ" in query
    assert "READ ONLY" in query



@pytest.mark.parametrize(
    "operation",
    ["get_plan", "get_plan_structure"]
)
def test_service_plan_not_found(
    mock_connection,
    operation
):

    with (
        patch(
            "services.plans.get_connection",
            return_value=mock_connection
        ),

        patch(
            "services.plan_access.repository.get_plan_owner_id",
            return_value=None
        ),

        patch(
            "services.plan_access.check_resource_access"
        ) as acl_check,

        patch(
            "services.plans.repository.get_plan",
            return_value=None
        ) as get_plan
    ):

        with pytest.raises(NotFoundError):

            getattr(service, operation)(
                USER_ID,
                PLAN_ID
            )

        acl_check.assert_not_called()
        get_plan.assert_not_called()


@pytest.mark.parametrize(
    "update_data",
    [
        {"start_date": date(2026, 12, 25)},
        {"end_date": date(2026, 11, 30)}
    ]
)
def test_service_update_invalid_date_range(
    plan_record,
    mock_connection,
    update_data
):

    with (
        patch(
            "services.plans.write_transaction",
            return_value=mock_connection
        ),

        patch(
            "services.plans.repository.get_plan",
            return_value=plan_record
        ),

        patch(
            "services.plans.repository.update_plan"
        ) as update
    ):

        with pytest.raises(BadRequestError):

            service.update_plan(
                USER_ID,
                PLAN_ID,
                PlanUpdate(**update_data)
            )

    update.assert_not_called()


def test_service_update_clear_date(
    plan_record,
    mock_connection
):

    updated_record = {
        **plan_record,
        "end_date": None
    }

    with (
        patch(
            "services.plans.write_transaction",
            return_value=mock_connection
        ),

        patch(
            "services.plans.repository.get_plan",
            return_value=plan_record
        ),

        patch(
            "services.plans.repository.update_plan",
            return_value=updated_record
        ) as repository
    ):

        result = service.update_plan(
            USER_ID,
            PLAN_ID,
            PlanUpdate(end_date=None)
        )

    repository.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        plan_id=PLAN_ID,
        data={"end_date": None}
    )

    assert result.end_date is None
    assert result.start_date == plan_record["start_date"]


def test_service_empty_update():

    with patch(
        "services.plans.write_transaction"
    ) as transaction:

        with pytest.raises(BadRequestError):

            service.update_plan(
                USER_ID,
                PLAN_ID,
                PlanUpdate()
            )

    transaction.assert_not_called()


# ==========================================================
# 4. СТРУКТУРА ТА БЕЗПЕЧНЕ ВИДАЛЕННЯ
# ==========================================================


def test_service_delete_operation_order(
    plan_record,
    mock_connection
):

    with (
        patch(
            "services.plans.write_transaction",
            return_value=mock_connection
        ) as transaction,

        patch(
            "services.plans.repository"
        ) as repository,

        patch(
            "services.plans.enqueue_module_deleted"
        ) as module_event,

        patch(
            "services.plans.enqueue_plan_deleted"
        ) as plan_event
    ):

        repository.get_plan.return_value = plan_record

        repository.get_plan_modules.return_value = []

        repository.delete_plan.return_value = True

        service.delete_plan(
            USER_ID,
            PLAN_ID
        )

        transaction.assert_called_once_with(USER_ID)

        operations = [
            call[0]
            for call in repository.method_calls
        ]

        assert operations == [
            "get_plan",
            "get_plan_modules",
            "delete_plan_resources",
            "delete_plan_modules",
            "delete_plan"
        ]

        for call in repository.method_calls:

            assert call.kwargs == {
                "connection": mock_connection,
                "user_id": USER_ID,
                "plan_id": PLAN_ID
            }

        module_event.assert_not_called()

        plan_event.assert_called_once_with(
            connection=mock_connection,
            user_id=USER_ID,
            plan_id=PLAN_ID
        )


def test_service_delete_not_found(mock_connection):

    with (
        patch(
            "services.plans.write_transaction",
            return_value=mock_connection
        ),

        patch(
            "services.plans.repository"
        ) as repository,

        patch(
            "services.plans.enqueue_module_deleted"
        ) as module_event,

        patch(
            "services.plans.enqueue_plan_deleted"
        ) as plan_event
    ):

        repository.get_plan.return_value = None

        with pytest.raises(NotFoundError):

            service.delete_plan(
                USER_ID,
                PLAN_ID
            )

        repository.get_plan_modules.assert_not_called()
        repository.delete_plan_resources.assert_not_called()
        repository.delete_plan_modules.assert_not_called()
        repository.delete_plan.assert_not_called()

        module_event.assert_not_called()
        plan_event.assert_not_called()


def test_service_delete_conflict(
    plan_record,
    mock_connection
):

    with (
        patch(
            "services.plans.write_transaction",
            return_value=mock_connection
        ),

        patch(
            "services.plans.repository"
        ) as repository,

        patch(
            "services.plans.enqueue_module_deleted"
        ) as module_event,

        patch(
            "services.plans.enqueue_plan_deleted"
        ) as plan_event
    ):

        repository.get_plan.return_value = plan_record

        repository.get_plan_modules.return_value = []

        repository.delete_plan_modules.side_effect = (
            ForeignKeyViolation("Test conflict")
        )

        with pytest.raises(ConflictError):

            service.delete_plan(
                USER_ID,
                PLAN_ID
            )

        repository.delete_plan.assert_not_called()

        module_event.assert_not_called()
        plan_event.assert_not_called()

    mock_connection.__exit__.assert_called_once()


def test_service_plan_structure(
    plan_record,
    mock_connection
):

    with (
        patch(
            "services.plans.get_connection",
            return_value=mock_connection
        ),

        patch(
            "services.plan_access.repository.get_plan_owner_id",
            return_value=USER_ID
        ),

        patch(
            "services.plans.repository"
        ) as repository
    ):

        repository.get_plan.return_value = plan_record
        repository.get_plan_subjects.return_value = []
        repository.get_plan_modules.return_value = []
        repository.get_plan_tasks.return_value = []
        repository.get_plan_sessions.return_value = []
        repository.get_plan_events.return_value = []

        result = service.get_plan_structure(
            USER_ID,
            PLAN_ID
        )

    assert result.plan.id == PLAN_ID
    assert result.subjects == []
    assert result.modules == []
    assert result.tasks == []
    assert result.sessions == []
    assert result.events == []

    assert [
        call[0]
        for call in repository.method_calls
    ] == [
        "get_plan",
        "get_plan_subjects",
        "get_plan_modules",
        "get_plan_tasks",
        "get_plan_sessions",
        "get_plan_events"
    ]

    for call in repository.method_calls:

        assert call.kwargs == {
            "connection": mock_connection,
            "user_id": USER_ID,
            "plan_id": PLAN_ID
        }

    cursor = (
        mock_connection.cursor.return_value
        .__enter__.return_value
    )

    query = cursor.execute.call_args.args[0]

    assert "REPEATABLE READ" in query
    assert "READ ONLY" in query


# ==========================================================
# 5. ПЕРЕВІРКА REST API
# ==========================================================

@pytest.mark.parametrize(
    "method,path,target,status_code",
    [
        ("POST", "/plans", "create_plan", 201),
        ("GET", "/plans", "list_plans", 200),
        ("GET", PLAN_PATH, "get_plan", 200),
        ("PATCH", PLAN_PATH, "update_plan", 200),
        ("DELETE", PLAN_PATH, "delete_plan", 204),
        ("GET", STRUCTURE_PATH, "get_plan_structure", 200)
    ]
)
def test_api_success(
    authenticated_client,
    plan_record,
    method,
    path,
    target,
    status_code
):

    kwargs = {}

    result = plan_record

    if method == "POST":

        kwargs["json"] = {
            "plan_type": "exam_preparation",
            "title": "Підготовка до зимової сесії"
        }

    elif method == "PATCH":

        kwargs["json"] = {
            "title": "Оновлений план"
        }

        result = {
            **plan_record,
            "title": "Оновлений план"
        }

    elif target == "list_plans":

        result = {
            "items": [plan_record],
            "total": 1,
            "limit": 50,
            "offset": 0
        }

    elif target == "get_plan_structure":

        result = {
            "plan": plan_record,
            "subjects": [],
            "modules": [],
            "tasks": [],
            "sessions": [],
            "events": []
        }

    elif method == "DELETE":

        result = None

    with patch(
        f"services.plans.{target}",
        return_value=result
    ) as operation:

        response = authenticated_client.request(
            method,
            path,
            **kwargs
        )

    assert response.status_code == status_code

    operation.assert_called_once()

    assert operation.call_args.kwargs["user_id"] == USER_ID

    if target in ("get_plan", "get_plan_structure"):
        assert operation.call_args.kwargs["token"] == "test-token"

    if path != "/plans":

        assert (
            operation.call_args.kwargs["plan_id"]
            == PLAN_ID
        )

    if method == "DELETE":

        assert response.content == b""

    elif target == "list_plans":

        assert response.json()["total"] == 1

    elif target == "get_plan_structure":

        assert response.json()["plan"]["id"] == str(PLAN_ID)

    else:

        assert response.json()["id"] == str(PLAN_ID)


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": 101},
        {"offset": -1},
        {"plan_type": "unknown"},
        {"search": ""},
        {"search": "A" * 256}
    ]
)
def test_api_invalid_filters(
    authenticated_client,
    params
):

    with patch(
        "services.plans.list_plans"
    ) as operation:

        response = authenticated_client.get(
            "/plans",
            params=params
        )

    assert response.status_code == 422

    operation.assert_not_called()


@pytest.mark.parametrize(
    "method,path,target",
    [
        ("GET", PLAN_PATH, "get_plan"),
        ("PATCH", PLAN_PATH, "update_plan"),
        ("DELETE", PLAN_PATH, "delete_plan"),
        ("GET", STRUCTURE_PATH, "get_plan_structure")
    ]
)
def test_api_plan_not_found(
    authenticated_client,
    method,
    path,
    target
):

    kwargs = {}

    if method == "PATCH":

        kwargs["json"] = {
            "title": "New title"
        }

    with patch(
        f"services.plans.{target}",
        side_effect=NotFoundError(
            "Study plan not found"
        )
    ):

        response = authenticated_client.request(
            method,
            path,
            **kwargs
        )

    assert response.status_code == 404

    assert response.json() == {
        "detail": "Study plan not found"
    }


def test_api_invalid_create(authenticated_client):

    response = authenticated_client.post(
        "/plans",
        json={
            "plan_type": "academic",
            "title": ""
        }
    )

    assert response.status_code == 422


def test_api_invalid_dates(authenticated_client):

    response = authenticated_client.post(
        "/plans",
        json={
            "plan_type": "academic",
            "title": "Test",
            "start_date": "2026-12-25",
            "end_date": "2026-12-23"
        }
    )

    assert response.status_code == 400


def test_api_empty_update(authenticated_client):

    response = authenticated_client.patch(
        PLAN_PATH,
        json={}
    )

    assert response.status_code == 400


def test_api_delete_conflict(authenticated_client):

    with patch(
        "services.plans.delete_plan",
        side_effect=ConflictError(
            "Study plan has related resources"
        )
    ):

        response = authenticated_client.delete(
            PLAN_PATH
        )

    assert response.status_code == 409


def test_api_invalid_uuid(authenticated_client):

    response = authenticated_client.get(
        "/plans/invalid-uuid"
    )

    assert response.status_code == 422


# ==========================================================
# 6. АВТЕНТИФІКАЦІЯ ТА OPENAPI
# ==========================================================

@pytest.mark.parametrize(
    "method,path",
    [
        ("POST", "/plans"),
        ("GET", "/plans"),
        ("GET", PLAN_PATH),
        ("PATCH", PLAN_PATH),
        ("DELETE", PLAN_PATH),
        ("GET", STRUCTURE_PATH)
    ]
)
def test_api_requires_authentication(
    api_client,
    method,
    path
):

    kwargs = {}

    if method == "POST":

        kwargs["json"] = {
            "plan_type": "academic",
            "title": "Test"
        }

    elif method == "PATCH":

        kwargs["json"] = {
            "title": "Test"
        }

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
        "/plans",
        headers={
            "Authorization":
                "Bearer unverified-test-token"
        }
    )

    assert response.status_code == 401


def test_plans_openapi(test_app):

    paths = test_app.openapi()["paths"]

    expected = {
        "/plans": {
            "get",
            "post"
        },
        "/plans/{plan_id}": {
            "get",
            "patch",
            "delete"
        },
        "/plans/{plan_id}/structure": {
            "get"
        }
    }

    for path, methods in expected.items():

        assert set(paths[path]) == methods

        for operation in paths[path].values():

            assert operation["tags"] == ["Plans"]

            assert "401" in operation["responses"]
            assert "503" in operation["responses"]

            assert operation.get("security")
