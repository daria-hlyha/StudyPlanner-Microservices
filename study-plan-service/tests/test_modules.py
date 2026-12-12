
"""
Автоматизовані тести навчальних модулів Study Plan Service.

Перевірка схем, бізнес-логіки, REST API,
порядку модулів та обробки винятків.
"""

from datetime import datetime, timezone
from unittest.mock import MagicMock, patch
from uuid import UUID

import pytest

from pydantic import ValidationError

from psycopg.errors import (
    ForeignKeyViolation,
    UniqueViolation
)

from dependencies import PaginationParams

from exceptions import (
    BadRequestError,
    ConflictError,
    NotFoundError
)

from schemas.modules import (
    ModuleCreate,
    ModuleUpdate,
    ModuleReorder
)

from services import modules as service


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

SECOND_MODULE_ID = UUID(
    "66666666-6666-4666-8666-666666666666"
)

ITEM_PATH = f"/modules/{MODULE_ID}"


@pytest.fixture
def module_record():

    timestamp = datetime(
        2026, 11, 28, 12, 0,
        tzinfo=timezone.utc
    )

    return {
        "id": MODULE_ID,
        "plan_id": PLAN_ID,
        "subject_id": SUBJECT_ID,
        "title": "Теоретичний модуль",
        "description": "Вивчення теорії",
        "position": 1,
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
def mock_service(
    mock_connection,
    module_record
):
    """Спільна підготовка Mock-об'єктів."""

    with (
        patch(
            "services.modules.write_transaction",
            return_value=mock_connection
        ) as transaction,

        patch(
            "services.modules.get_connection",
            return_value=mock_connection
        ),

        patch(
            "services.modules.plans_repository"
        ) as plans,

        patch(
            "services.plan_access.repository",
            plans
        ),

        patch(
            "services.modules.subjects_repository"
        ) as subjects,

        patch(
            "services.modules.plan_subjects_repository"
        ) as links,

        patch(
            "services.modules.repository"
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

        links.plan_subject_exists.return_value = True

        repository.get_module_group.return_value = []

        repository.create_module.return_value = (
            module_record
        )

        repository.get_module.return_value = (
            module_record
        )

        repository.get_module_plan_id.return_value = PLAN_ID

        repository.update_module.return_value = (
            module_record
        )

        repository.list_modules.return_value = (
            [module_record],
            1
        )

        repository.delete_module.return_value = True

        yield {
            "transaction": transaction,
            "plans": plans,
            "subjects": subjects,
            "links": links,
            "repository": repository
        }


# ==========================================================
# 2. ПЕРЕВІРКА PYDANTIC-СХЕМ
# ==========================================================

def test_create_general_module():

    result = ModuleCreate(
        plan_id=PLAN_ID,
        title="Загальний модуль"
    )

    assert result.subject_id is None
    assert result.description is None


def test_create_subject_module():

    result = ModuleCreate(
        plan_id=PLAN_ID,
        subject_id=SUBJECT_ID,
        title="Предметний модуль",
        description="Опис"
    )

    assert result.plan_id == PLAN_ID
    assert result.subject_id == SUBJECT_ID
    assert result.description == "Опис"


def test_module_title_strip():

    result = ModuleCreate(
        plan_id=PLAN_ID,
        title="  Навчальний модуль  "
    )

    assert result.title == "Навчальний модуль"


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"title": "Test"},
        {"plan_id": PLAN_ID},
        {"plan_id": None, "title": "Test"},
        {"plan_id": "invalid", "title": "Test"},
        {"plan_id": PLAN_ID, "title": None},
        {"plan_id": PLAN_ID, "title": ""},
        {"plan_id": PLAN_ID, "title": "   "},
        {"plan_id": PLAN_ID, "title": "A" * 256},
        {
            "plan_id": PLAN_ID,
            "title": "Test",
            "subject_id": "invalid"
        },
        {
            "plan_id": PLAN_ID,
            "title": "Test",
            "position": 1
        },
        {
            "plan_id": PLAN_ID,
            "title": "Test",
            "user_id": USER_ID
        }
    ]
)
def test_invalid_create_schema(data):

    with pytest.raises(ValidationError):

        ModuleCreate(**data)


def test_partial_update():

    result = ModuleUpdate(
        title="Нова назва"
    )

    assert result.model_dump(
        exclude_unset=True
    ) == {
        "title": "Нова назва"
    }


def test_clear_description():

    result = ModuleUpdate(
        description=None
    )

    assert result.model_dump(
        exclude_unset=True
    ) == {
        "description": None
    }


@pytest.mark.parametrize(
    "data",
    [
        {"title": None},
        {"title": ""},
        {"title": "   "},
        {"title": "A" * 256},
        {"position": 2},
        {"plan_id": PLAN_ID},
        {"subject_id": SUBJECT_ID},
        {"user_id": USER_ID}
    ]
)
def test_invalid_update_schema(data):

    with pytest.raises(ValidationError):

        ModuleUpdate(**data)


@pytest.mark.parametrize(
    "subject_id",
    [None, SUBJECT_ID]
)
def test_valid_reorder_schema(subject_id):

    result = ModuleReorder(
        plan_id=PLAN_ID,
        subject_id=subject_id,
        module_ids=[
            SECOND_MODULE_ID,
            MODULE_ID
        ]
    )

    assert result.module_ids == [
        SECOND_MODULE_ID,
        MODULE_ID
    ]


@pytest.mark.parametrize(
    "data",
    [
        {
            "plan_id": PLAN_ID,
            "module_ids": [MODULE_ID]
        },
        {
            "plan_id": PLAN_ID,
            "subject_id": None,
            "module_ids": []
        },
        {
            "plan_id": PLAN_ID,
            "subject_id": None,
            "module_ids": [MODULE_ID, MODULE_ID]
        },
        {
            "plan_id": PLAN_ID,
            "subject_id": None,
            "module_ids": ["invalid"]
        }
    ]
)
def test_invalid_reorder_schema(data):

    with pytest.raises(ValidationError):

        ModuleReorder(**data)


# ==========================================================
# 3. ПЕРЕВІРКА КОНТЕКСТУ МОДУЛЯ
# ==========================================================

def test_general_module_context(
    mock_service,
    mock_connection
):

    service.validate_module_context(
        mock_connection,
        USER_ID,
        PLAN_ID,
        None
    )

    mock_service["plans"].get_plan.assert_called_once()

    mock_service["subjects"].get_subject.assert_not_called()

    mock_service["links"].plan_subject_exists.assert_not_called()


def test_subject_module_context(
    mock_service,
    mock_connection
):

    service.validate_module_context(
        mock_connection,
        USER_ID,
        PLAN_ID,
        SUBJECT_ID
    )

    mock_service["links"].plan_subject_exists.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        plan_id=PLAN_ID,
        subject_id=SUBJECT_ID
    )


@pytest.mark.parametrize(
    "resource,operation",
    [
        ("plans", "get_plan"),
        ("subjects", "get_subject")
    ]
)
def test_missing_context(
    mock_service,
    mock_connection,
    resource,
    operation
):

    getattr(
        mock_service[resource],
        operation
    ).return_value = None

    with pytest.raises(NotFoundError):

        service.validate_module_context(
            mock_connection,
            USER_ID,
            PLAN_ID,
            SUBJECT_ID
        )


def test_subject_not_assigned(
    mock_service,
    mock_connection
):

    mock_service[
        "links"
    ].plan_subject_exists.return_value = False

    with pytest.raises(ConflictError):

        service.validate_module_context(
            mock_connection,
            USER_ID,
            PLAN_ID,
            SUBJECT_ID
        )


# ==========================================================
# 4. СТВОРЕННЯ МОДУЛІВ
# ==========================================================

@pytest.mark.parametrize(
    "existing_count",
    [0, 1, 3]
)
def test_create_module_position(
    mock_service,
    mock_connection,
    module_record,
    existing_count
):

    repository = mock_service["repository"]

    existing = [
        {
            "id": UUID(int=i + 1),
            "position": i + 1
        }
        for i in range(existing_count)
    ]

    repository.get_module_group.return_value = existing

    repository.create_module.return_value = {
        **module_record,
        "position": existing_count + 1
    }

    data = ModuleCreate(
        plan_id=PLAN_ID,
        subject_id=SUBJECT_ID,
        title="Новий модуль"
    )

    result = service.create_module(
        USER_ID,
        data
    )

    mock_service["transaction"].assert_called_once_with(
        USER_ID
    )

    repository.reorder_modules.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        plan_id=PLAN_ID,
        subject_id=SUBJECT_ID,
        module_ids=[
            item["id"]
            for item in existing
        ]
    )

    repository.create_module.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        data=data.model_dump(),
        position=existing_count + 1
    )

    assert result.position == existing_count + 1


def test_module_group_limit(
    mock_service,
    monkeypatch
):

    monkeypatch.setattr(
        service,
        "MAX_POSITION",
        2
    )

    repository = mock_service["repository"]

    repository.get_module_group.return_value = [
        {"id": MODULE_ID},
        {"id": SECOND_MODULE_ID}
    ]

    with pytest.raises(ConflictError):

        service.create_module(
            USER_ID,
            ModuleCreate(
                plan_id=PLAN_ID,
                title="Новий модуль"
            )
        )

    repository.create_module.assert_not_called()

    repository.reorder_modules.assert_not_called()


@pytest.mark.parametrize(
    "error",
    [ForeignKeyViolation, UniqueViolation]
)
def test_create_module_conflict(
    mock_service,
    error
):

    mock_service[
        "repository"
    ].create_module.side_effect = error(
        "Test conflict"
    )

    with pytest.raises(ConflictError):

        service.create_module(
            USER_ID,
            ModuleCreate(
                plan_id=PLAN_ID,
                title="Test"
            )
        )


# ==========================================================
# 5. ОТРИМАННЯ ТА ОНОВЛЕННЯ
# ==========================================================

def test_service_list_modules(
    mock_service,
    mock_connection
):

    result = service.list_modules(
        user_id=USER_ID,
        pagination=PaginationParams(
            limit=10,
            offset=0
        ),
        plan_id=PLAN_ID,
        subject_id=SUBJECT_ID,
        search="Теорія"
    )

    mock_service["repository"].list_modules.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        limit=10,
        offset=0,
        plan_id=PLAN_ID,
        subject_id=SUBJECT_ID,
        search="Теорія"
    )

    assert result.total == 1
    assert result.items[0].id == MODULE_ID

    cursor = (
        mock_connection.cursor.return_value
        .__enter__.return_value
    )

    query = cursor.execute.call_args.args[0]

    assert "REPEATABLE READ" in query
    assert "READ ONLY" in query


def test_service_get_module(
    mock_service,
    mock_connection
):

    result = service.get_module(
        USER_ID,
        MODULE_ID
    )

    mock_service["repository"].get_module.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        module_id=MODULE_ID
    )

    assert result.id == MODULE_ID


def test_service_update_module(
    mock_service,
    mock_connection,
    module_record
):

    repository = mock_service["repository"]

    repository.update_module.return_value = {
        **module_record,
        "title": "Оновлений модуль",
        "description": None
    }

    result = service.update_module(
        USER_ID,
        MODULE_ID,
        ModuleUpdate(
            title="Оновлений модуль",
            description=None
        )
    )

    repository.update_module.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        module_id=MODULE_ID,
        data={
            "title": "Оновлений модуль",
            "description": None
        }
    )

    assert result.title == "Оновлений модуль"
    assert result.description is None
    assert result.position == 1


def test_empty_module_update():

    with patch(
        "services.modules.write_transaction"
    ) as transaction:

        with pytest.raises(BadRequestError):

            service.update_module(
                USER_ID,
                MODULE_ID,
                ModuleUpdate()
            )

    transaction.assert_not_called()


@pytest.mark.parametrize(
    "operation",
    ["get_module", "update_module", "delete_module"]
)
def test_module_not_found(
    mock_service,
    operation
):

    repository = mock_service["repository"]

    repository.get_module.return_value = None

    repository.update_module.return_value = None

    args = [USER_ID, MODULE_ID]

    if operation == "update_module":

        args.append(
            ModuleUpdate(title="Test")
        )

    with pytest.raises(NotFoundError):

        getattr(service, operation)(*args)

    repository.delete_module_tasks.assert_not_called()


# ==========================================================
# 6. ЗМІНА ПОРЯДКУ МОДУЛІВ
# ==========================================================

def test_service_reorder(
    mock_service,
    mock_connection,
    module_record
):

    repository = mock_service["repository"]

    first = module_record

    second = {
        **module_record,
        "id": SECOND_MODULE_ID,
        "position": 2
    }

    repository.get_module_group.side_effect = [
        [first, second],
        [
            {**second, "position": 1},
            {**first, "position": 2}
        ]
    ]

    result = service.reorder_modules(
        USER_ID,
        ModuleReorder(
            plan_id=PLAN_ID,
            subject_id=SUBJECT_ID,
            module_ids=[
                SECOND_MODULE_ID,
                MODULE_ID
            ]
        )
    )

    repository.reorder_modules.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        plan_id=PLAN_ID,
        subject_id=SUBJECT_ID,
        module_ids=[
            SECOND_MODULE_ID,
            MODULE_ID
        ]
    )

    assert [
        item.id
        for item in result
    ] == [
        SECOND_MODULE_ID,
        MODULE_ID
    ]

    assert [
        item.position
        for item in result
    ] == [1, 2]


@pytest.mark.parametrize(
    "requested_ids",
    [
        [MODULE_ID],
        [SECOND_MODULE_ID],
        [MODULE_ID, UUID(int=999)]
    ]
)
def test_invalid_module_group(
    mock_service,
    requested_ids
):

    repository = mock_service["repository"]

    repository.get_module_group.return_value = [
        {"id": MODULE_ID},
        {"id": SECOND_MODULE_ID}
    ]

    with pytest.raises(BadRequestError):

        service.reorder_modules(
            USER_ID,
            ModuleReorder(
                plan_id=PLAN_ID,
                subject_id=SUBJECT_ID,
                module_ids=requested_ids
            )
        )

    repository.reorder_modules.assert_not_called()


def test_reorder_conflict(mock_service):

    repository = mock_service["repository"]

    repository.get_module_group.return_value = [
        {"id": MODULE_ID}
    ]

    repository.reorder_modules.side_effect = (
        UniqueViolation("Test conflict")
    )

    with pytest.raises(ConflictError):

        service.reorder_modules(
            USER_ID,
            ModuleReorder(
                plan_id=PLAN_ID,
                subject_id=SUBJECT_ID,
                module_ids=[MODULE_ID]
            )
        )


# ==========================================================
# 7. БЕЗПЕЧНЕ ВИДАЛЕННЯ
# ==========================================================

def test_delete_module_operation_order(
    mock_service,
    mock_connection
):

    repository = mock_service["repository"]

    repository.get_module_group.return_value = [
        {"id": SECOND_MODULE_ID}
    ]

    service.delete_module(
        USER_ID,
        MODULE_ID
    )

    assert [
        call[0]
        for call in repository.method_calls
    ] == [
        "get_module",
        "delete_module_tasks",
        "delete_module",
        "get_module_group",
        "reorder_modules"
    ]

    repository.delete_module_tasks.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        module_id=MODULE_ID
    )

    repository.reorder_modules.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        plan_id=PLAN_ID,
        subject_id=SUBJECT_ID,
        module_ids=[SECOND_MODULE_ID]
    )


def test_delete_module_missing_result(mock_service):

    repository = mock_service["repository"]

    repository.delete_module.return_value = False

    with pytest.raises(NotFoundError):

        service.delete_module(
            USER_ID,
            MODULE_ID
        )

    repository.reorder_modules.assert_not_called()


@pytest.mark.parametrize(
    "error",
    [ForeignKeyViolation, UniqueViolation]
)
def test_delete_module_conflict(
    mock_service,
    mock_connection,
    error
):

    repository = mock_service["repository"]

    repository.delete_module.side_effect = error(
        "Test conflict"
    )

    with pytest.raises(ConflictError):

        service.delete_module(
            USER_ID,
            MODULE_ID
        )

    repository.reorder_modules.assert_not_called()

    mock_connection.__exit__.assert_called_once()


# ==========================================================
# 8. ПЕРЕВІРКА REST API
# ==========================================================

@pytest.mark.parametrize(
    "method,path,target,code,data",
    [
        (
            "POST",
            "/modules",
            "create_module",
            201,
            {
                "plan_id": str(PLAN_ID),
                "title": "Test"
            }
        ),
        (
            "GET",
            "/modules",
            "list_modules",
            200,
            None
        ),
        (
            "GET",
            ITEM_PATH,
            "get_module",
            200,
            None
        ),
        (
            "PATCH",
            ITEM_PATH,
            "update_module",
            200,
            {"title": "Updated"}
        ),
        (
            "DELETE",
            ITEM_PATH,
            "delete_module",
            204,
            None
        ),
        (
            "PATCH",
            "/modules/reorder",
            "reorder_modules",
            200,
            {
                "plan_id": str(PLAN_ID),
                "subject_id": str(SUBJECT_ID),
                "module_ids": [str(MODULE_ID)]
            }
        )
    ]
)
def test_api_success(
    authenticated_client,
    module_record,
    method,
    path,
    target,
    code,
    data
):

    result = module_record

    if target == "list_modules":

        result = {
            "items": [module_record],
            "total": 1,
            "limit": 50,
            "offset": 0
        }

    elif target == "reorder_modules":

        result = [module_record]

    elif target == "delete_module":

        result = None

    kwargs = {}

    if data is not None:

        kwargs["json"] = data

    with patch(
        f"services.modules.{target}",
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

    if target in ("list_modules", "get_module"):

        assert operation.call_args.kwargs["token"] == (
            "test-token"
        )

    if path == ITEM_PATH:

        assert operation.call_args.kwargs["module_id"] == MODULE_ID

    if method == "DELETE":

        assert response.content == b""

    elif target == "list_modules":

        assert response.json()["total"] == 1

    elif target == "reorder_modules":

        assert response.json()[0]["id"] == str(MODULE_ID)

    else:

        assert response.json()["id"] == str(MODULE_ID)


@pytest.mark.parametrize(
    "method,path,data",
    [
        ("POST", "/modules", {}),
        (
            "POST",
            "/modules",
            {
                "plan_id": str(PLAN_ID),
                "title": ""
            }
        ),
        (
            "PATCH",
            ITEM_PATH,
            {"position": 2}
        ),
        (
            "PATCH",
            ITEM_PATH,
            {"title": None}
        ),
        (
            "GET",
            "/modules/invalid",
            None
        ),
        (
            "PATCH",
            "/modules/reorder",
            {
                "plan_id": str(PLAN_ID),
                "subject_id": None,
                "module_ids": [
                    str(MODULE_ID),
                    str(MODULE_ID)
                ]
            }
        )
    ]
)
def test_api_invalid_data(
    authenticated_client,
    method,
    path,
    data
):

    kwargs = {
        "headers": {
            "Authorization": "Bearer module-test-token"
        }
    }

    if data is not None:

        kwargs["json"] = data

    response = authenticated_client.request(
        method,
        path,
        **kwargs
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": 101},
        {"offset": -1},
        {"plan_id": "invalid"},
        {"subject_id": "invalid"},
        {"search": ""}
    ]
)
def test_api_invalid_filters(
    authenticated_client,
    params
):

    response = authenticated_client.get(
        "/modules",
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
        "services.modules.delete_module",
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
    "method,path,data",
    [
        (
            "POST",
            "/modules",
            {
                "plan_id": str(PLAN_ID),
                "title": "Test"
            }
        ),
        ("GET", "/modules", None),
        ("GET", ITEM_PATH, None),
        (
            "PATCH",
            ITEM_PATH,
            {"title": "Updated"}
        ),
        ("DELETE", ITEM_PATH, None),
        (
            "PATCH",
            "/modules/reorder",
            {
                "plan_id": str(PLAN_ID),
                "subject_id": None,
                "module_ids": [str(MODULE_ID)]
            }
        )
    ]
)
def test_api_requires_authentication(
    api_client,
    method,
    path,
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
        "/modules",
        headers={
            "Authorization":
                "Bearer unverified-test-token"
        }
    )

    assert response.status_code == 401


def test_modules_openapi(test_app):

    paths = test_app.openapi()["paths"]

    expected = {
        "/modules": {
            "get",
            "post"
        },
        "/modules/{module_id}": {
            "get",
            "patch",
            "delete"
        },
        "/modules/reorder": {
            "patch"
        }
    }

    for path, methods in expected.items():

        assert set(paths[path]) == methods

        for operation in paths[path].values():

            assert operation["tags"] == ["Modules"]

            assert "401" in operation["responses"]
            assert "503" in operation["responses"]

            assert operation.get("security")
