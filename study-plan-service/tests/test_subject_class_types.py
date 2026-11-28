
"""
Автоматизовані тести типів навчальних занять.

Перевірка схем, бізнес-логіки, REST API,
власності ресурсів та обробки винятків.
"""

from unittest.mock import MagicMock, patch
from uuid import UUID

import pytest

from pydantic import ValidationError
from psycopg.errors import ForeignKeyViolation

from dependencies import PaginationParams
from dictionaries import CLASS_TYPES

from exceptions import (
    BadRequestError,
    ConflictError,
    NotFoundError
)

from schemas.subject_class_types import (
    SubjectClassTypeCreate,
    SubjectClassTypeUpdate
)

from services import subject_class_types as service


# ==========================================================
# 1. ТЕСТОВІ ДАНІ
# ==========================================================

USER_ID = UUID(
    "11111111-1111-4111-8111-111111111111"
)

SUBJECT_ID = UUID(
    "44444444-4444-4444-8444-444444444444"
)

CLASS_TYPE = "practical"

LIST_PATH = f"/subjects/{SUBJECT_ID}/class-types"

ITEM_PATH = f"{LIST_PATH}/{CLASS_TYPE}"


@pytest.fixture
def class_type_record():

    return {
        "subject_id": SUBJECT_ID,
        "class_type": CLASS_TYPE,
        "total_classes": 7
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
    class_type_record
):
    """Підготовка спільних Mock-об'єктів."""

    with (
        patch(
            "services.subject_class_types.write_transaction",
            return_value=mock_connection
        ) as transaction,

        patch(
            "services.subject_class_types.get_connection",
            return_value=mock_connection
        ),

        patch(
            "services.subject_class_types.subjects_repository"
        ) as subjects,

        patch(
            "services.subject_class_types.repository"
        ) as repository
    ):

        subjects.get_subject.return_value = {
            "id": SUBJECT_ID,
            "user_id": USER_ID
        }

        repository.create_subject_class_type.return_value = (
            class_type_record
        )

        repository.list_subject_class_types.return_value = (
            [class_type_record],
            1
        )

        repository.get_subject_class_type.return_value = (
            class_type_record
        )

        repository.update_subject_class_type.return_value = (
            class_type_record
        )

        repository.get_max_class_number.return_value = 5

        repository.has_scheduled_classes.return_value = False

        repository.delete_subject_class_type.return_value = True

        yield {
            "transaction": transaction,
            "subjects": subjects,
            "repository": repository
        }


# ==========================================================
# 2. ПЕРЕВІРКА PYDANTIC-СХЕМ
# ==========================================================

@pytest.mark.parametrize(
    "class_type",
    list(CLASS_TYPES)
)
def test_allowed_class_types(class_type):

    result = SubjectClassTypeCreate(
        class_type=class_type
    )

    assert result.class_type == class_type
    assert result.total_classes is None


@pytest.mark.parametrize(
    "total",
    [None, 1, 7, 32767]
)
def test_valid_total_classes(total):

    result = SubjectClassTypeCreate(
        class_type=CLASS_TYPE,
        total_classes=total
    )

    assert result.total_classes == total


@pytest.mark.parametrize(
    "total",
    [0, -1, 32768, 1.5, "5", True]
)
def test_invalid_total_classes(total):

    with pytest.raises(ValidationError):

        SubjectClassTypeCreate(
            class_type=CLASS_TYPE,
            total_classes=total
        )

    with pytest.raises(ValidationError):

        SubjectClassTypeUpdate(
            total_classes=total
        )


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"class_type": None},
        {"class_type": ""},
        {"class_type": "unknown"},
        {"class_type": "Practical"},
        {
            "class_type": "practical",
            "subject_id": str(SUBJECT_ID)
        },
        {
            "class_type": "practical",
            "user_id": str(USER_ID)
        }
    ]
)
def test_invalid_create_schema(data):

    with pytest.raises(ValidationError):

        SubjectClassTypeCreate(**data)


def test_update_total_classes():

    result = SubjectClassTypeUpdate(
        total_classes=10
    )

    assert result.model_dump(
        exclude_unset=True
    ) == {
        "total_classes": 10
    }


def test_update_clear_total_classes():

    result = SubjectClassTypeUpdate(
        total_classes=None
    )

    assert result.model_dump(
        exclude_unset=True
    ) == {
        "total_classes": None
    }


def test_update_class_type_forbidden():

    with pytest.raises(ValidationError):

        SubjectClassTypeUpdate(
            class_type="lecture"
        )


# ==========================================================
# 3. СТВОРЕННЯ ТИПУ ЗАНЯТТЯ
# ==========================================================

def test_service_create(
    mock_service,
    mock_connection
):

    result = service.create_subject_class_type(
        USER_ID,
        SUBJECT_ID,
        SubjectClassTypeCreate(
            class_type=CLASS_TYPE,
            total_classes=7
        )
    )

    mock_service["transaction"].assert_called_once_with(
        USER_ID
    )

    mock_service["subjects"].get_subject.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        subject_id=SUBJECT_ID
    )

    mock_service["repository"].create_subject_class_type.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        subject_id=SUBJECT_ID,
        class_type=CLASS_TYPE,
        total_classes=7
    )

    assert result.total_classes == 7


def test_service_duplicate(mock_service):

    mock_service[
        "repository"
    ].create_subject_class_type.return_value = None

    with pytest.raises(ConflictError):

        service.create_subject_class_type(
            USER_ID,
            SUBJECT_ID,
            SubjectClassTypeCreate(
                class_type=CLASS_TYPE
            )
        )


def test_service_create_subject_not_found(mock_service):

    mock_service[
        "subjects"
    ].get_subject.return_value = None

    with pytest.raises(NotFoundError):

        service.create_subject_class_type(
            USER_ID,
            SUBJECT_ID,
            SubjectClassTypeCreate(
                class_type=CLASS_TYPE
            )
        )

    mock_service[
        "repository"
    ].create_subject_class_type.assert_not_called()


# ==========================================================
# 4. ОТРИМАННЯ ТИПІВ ЗАНЯТЬ
# ==========================================================

def test_service_list(
    mock_service,
    mock_connection
):

    result = service.list_subject_class_types(
        USER_ID,
        SUBJECT_ID,
        PaginationParams(
            limit=5,
            offset=0
        )
    )

    assert result.total == 1
    assert result.limit == 5
    assert result.items[0].class_type == CLASS_TYPE

    mock_service["repository"].list_subject_class_types.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        subject_id=SUBJECT_ID,
        limit=5,
        offset=0
    )

    cursor = (
        mock_connection.cursor.return_value
        .__enter__.return_value
    )

    query = cursor.execute.call_args.args[0]

    assert "REPEATABLE READ" in query
    assert "READ ONLY" in query


def test_service_empty_list(mock_service):

    mock_service[
        "repository"
    ].list_subject_class_types.return_value = ([], 0)

    result = service.list_subject_class_types(
        USER_ID,
        SUBJECT_ID,
        PaginationParams()
    )

    assert result.total == 0
    assert result.items == []


def test_service_list_subject_not_found(mock_service):

    mock_service[
        "subjects"
    ].get_subject.return_value = None

    with pytest.raises(NotFoundError):

        service.list_subject_class_types(
            USER_ID,
            SUBJECT_ID,
            PaginationParams()
        )

    mock_service[
        "repository"
    ].list_subject_class_types.assert_not_called()


def test_service_get(mock_service, mock_connection):

    result = service.get_subject_class_type(
        USER_ID,
        SUBJECT_ID,
        CLASS_TYPE
    )

    mock_service["repository"].get_subject_class_type.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        subject_id=SUBJECT_ID,
        class_type=CLASS_TYPE
    )

    assert result.subject_id == SUBJECT_ID
    assert result.class_type == CLASS_TYPE
    assert result.total_classes == 7


def test_service_get_not_found(mock_service):

    mock_service[
        "repository"
    ].get_subject_class_type.return_value = None

    with pytest.raises(NotFoundError):

        service.get_subject_class_type(
            USER_ID,
            SUBJECT_ID,
            CLASS_TYPE
        )


# ==========================================================
# 5. ОНОВЛЕННЯ КІЛЬКОСТІ ЗАНЯТЬ
# ==========================================================

@pytest.mark.parametrize(
    "total,maximum",
    [
        (1, None),
        (5, 5),
        (6, 5),
        (10, 5),
        (32767, 7)
    ]
)
def test_service_valid_update(
    mock_service,
    mock_connection,
    class_type_record,
    total,
    maximum
):

    repository = mock_service["repository"]

    repository.get_max_class_number.return_value = maximum

    repository.update_subject_class_type.return_value = {
        **class_type_record,
        "total_classes": total
    }

    result = service.update_subject_class_type(
        USER_ID,
        SUBJECT_ID,
        CLASS_TYPE,
        SubjectClassTypeUpdate(
            total_classes=total
        )
    )

    mock_service["transaction"].assert_called_once_with(
        USER_ID
    )

    repository.get_max_class_number.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        subject_id=SUBJECT_ID,
        class_type=CLASS_TYPE
    )

    repository.update_subject_class_type.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        subject_id=SUBJECT_ID,
        class_type=CLASS_TYPE,
        total_classes=total
    )

    assert result.total_classes == total


@pytest.mark.parametrize(
    "total",
    [1, 4]
)
def test_service_update_below_maximum(
    mock_service,
    total
):

    repository = mock_service["repository"]

    repository.get_max_class_number.return_value = 5

    with pytest.raises(
        ConflictError,
        match="Total classes cannot be less"
    ):

        service.update_subject_class_type(
            USER_ID,
            SUBJECT_ID,
            CLASS_TYPE,
            SubjectClassTypeUpdate(
                total_classes=total
            )
        )

    repository.update_subject_class_type.assert_not_called()


def test_service_update_clear_total(
    mock_service,
    class_type_record
):

    repository = mock_service["repository"]

    repository.update_subject_class_type.return_value = {
        **class_type_record,
        "total_classes": None
    }

    result = service.update_subject_class_type(
        USER_ID,
        SUBJECT_ID,
        CLASS_TYPE,
        SubjectClassTypeUpdate(
            total_classes=None
        )
    )

    repository.get_max_class_number.assert_not_called()

    assert result.total_classes is None

    assert repository.update_subject_class_type.call_args.kwargs[
        "total_classes"
    ] is None


def test_service_empty_update():

    with patch(
        "services.subject_class_types.write_transaction"
    ) as transaction:

        with pytest.raises(BadRequestError):

            service.update_subject_class_type(
                USER_ID,
                SUBJECT_ID,
                CLASS_TYPE,
                SubjectClassTypeUpdate()
            )

    transaction.assert_not_called()


def test_service_update_not_found(mock_service):

    repository = mock_service["repository"]

    repository.get_subject_class_type.return_value = None

    with pytest.raises(NotFoundError):

        service.update_subject_class_type(
            USER_ID,
            SUBJECT_ID,
            CLASS_TYPE,
            SubjectClassTypeUpdate(
                total_classes=10
            )
        )

    repository.get_max_class_number.assert_not_called()

    repository.update_subject_class_type.assert_not_called()


def test_service_update_missing_result(mock_service):

    mock_service[
        "repository"
    ].update_subject_class_type.return_value = None

    with pytest.raises(NotFoundError):

        service.update_subject_class_type(
            USER_ID,
            SUBJECT_ID,
            CLASS_TYPE,
            SubjectClassTypeUpdate(
                total_classes=10
            )
        )


# ==========================================================
# 6. ВИДАЛЕННЯ ТИПУ ЗАНЯТТЯ
# ==========================================================

def test_service_delete(
    mock_service,
    mock_connection
):

    result = service.delete_subject_class_type(
        USER_ID,
        SUBJECT_ID,
        CLASS_TYPE
    )

    mock_service["transaction"].assert_called_once_with(
        USER_ID
    )

    repository = mock_service["repository"]

    assert [
        call[0]
        for call in repository.method_calls
    ] == [
        "get_subject_class_type",
        "has_scheduled_classes",
        "delete_subject_class_type"
    ]

    for call in repository.method_calls:

        assert call.kwargs == {
            "connection": mock_connection,
            "user_id": USER_ID,
            "subject_id": SUBJECT_ID,
            "class_type": CLASS_TYPE
        }

    assert result is None


def test_service_delete_not_found(mock_service):

    repository = mock_service["repository"]

    repository.get_subject_class_type.return_value = None

    with pytest.raises(NotFoundError):

        service.delete_subject_class_type(
            USER_ID,
            SUBJECT_ID,
            CLASS_TYPE
        )

    repository.has_scheduled_classes.assert_not_called()

    repository.delete_subject_class_type.assert_not_called()


def test_service_delete_with_dependencies(mock_service):

    repository = mock_service["repository"]

    repository.has_scheduled_classes.return_value = True

    with pytest.raises(ConflictError):

        service.delete_subject_class_type(
            USER_ID,
            SUBJECT_ID,
            CLASS_TYPE
        )

    repository.delete_subject_class_type.assert_not_called()


def test_service_delete_not_completed(mock_service):

    mock_service[
        "repository"
    ].delete_subject_class_type.return_value = False

    with pytest.raises(NotFoundError):

        service.delete_subject_class_type(
            USER_ID,
            SUBJECT_ID,
            CLASS_TYPE
        )


def test_service_delete_foreign_key_conflict(
    mock_service,
    mock_connection
):

    mock_service[
        "repository"
    ].delete_subject_class_type.side_effect = (
        ForeignKeyViolation("Test conflict")
    )

    with pytest.raises(ConflictError):

        service.delete_subject_class_type(
            USER_ID,
            SUBJECT_ID,
            CLASS_TYPE
        )

    mock_connection.__exit__.assert_called_once()


# ==========================================================
# 7. ПЕРЕВІРКА REST API
# ==========================================================

@pytest.mark.parametrize(
    "method,path,target,expected_status",
    [
        (
            "POST",
            LIST_PATH,
            "create_subject_class_type",
            201
        ),
        (
            "GET",
            LIST_PATH,
            "list_subject_class_types",
            200
        ),
        (
            "GET",
            ITEM_PATH,
            "get_subject_class_type",
            200
        ),
        (
            "PATCH",
            ITEM_PATH,
            "update_subject_class_type",
            200
        ),
        (
            "DELETE",
            ITEM_PATH,
            "delete_subject_class_type",
            204
        )
    ]
)
def test_api_success(
    authenticated_client,
    class_type_record,
    method,
    path,
    target,
    expected_status
):

    kwargs = {}

    result = class_type_record

    if method == "POST":

        kwargs["json"] = {
            "class_type": CLASS_TYPE,
            "total_classes": 7
        }

    elif method == "PATCH":

        kwargs["json"] = {
            "total_classes": 10
        }

        result = {
            **class_type_record,
            "total_classes": 10
        }

    elif target == "list_subject_class_types":

        result = {
            "items": [class_type_record],
            "total": 1,
            "limit": 50,
            "offset": 0
        }

    elif method == "DELETE":

        result = None

    with patch(
        f"services.subject_class_types.{target}",
        return_value=result
    ) as operation:

        response = authenticated_client.request(
            method,
            path,
            **kwargs
        )

    assert response.status_code == expected_status

    operation.assert_called_once()

    arguments = operation.call_args.kwargs

    assert arguments["user_id"] == USER_ID
    assert arguments["subject_id"] == SUBJECT_ID

    if path == ITEM_PATH:

        assert arguments["class_type"] == CLASS_TYPE

    if method == "DELETE":

        assert response.content == b""

    elif target == "list_subject_class_types":

        assert response.json()["total"] == 1

    else:

        assert response.json()["class_type"] == CLASS_TYPE

        assert response.json()["subject_id"] == str(
            SUBJECT_ID
        )


@pytest.mark.parametrize(
    "method,path,data",
    [
        ("POST", LIST_PATH, {}),
        (
            "POST",
            LIST_PATH,
            {"class_type": "unknown"}
        ),
        (
            "POST",
            LIST_PATH,
            {
                "class_type": CLASS_TYPE,
                "total_classes": 0
            }
        ),
        (
            "PATCH",
            ITEM_PATH,
            {"total_classes": -1}
        ),
        (
            "PATCH",
            ITEM_PATH,
            {"class_type": "lecture"}
        ),
        (
            "GET",
            f"{LIST_PATH}/unknown",
            None
        ),
        (
            "DELETE",
            f"{LIST_PATH}/unknown",
            None
        ),
        (
            "GET",
            "/subjects/invalid/class-types",
            None
        )
    ]
)
def test_api_invalid_data(
    authenticated_client,
    method,
    path,
    data
):

    kwargs = {}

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
        {"offset": -1}
    ]
)
def test_api_invalid_pagination(
    authenticated_client,
    params
):

    response = authenticated_client.get(
        LIST_PATH,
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
    "method,path,target,data",
    [
        (
            "POST",
            LIST_PATH,
            "create_subject_class_type",
            {"class_type": CLASS_TYPE}
        ),
        (
            "GET",
            LIST_PATH,
            "list_subject_class_types",
            None
        ),
        (
            "GET",
            ITEM_PATH,
            "get_subject_class_type",
            None
        ),
        (
            "PATCH",
            ITEM_PATH,
            "update_subject_class_type",
            {"total_classes": 10}
        ),
        (
            "DELETE",
            ITEM_PATH,
            "delete_subject_class_type",
            None
        )
    ]
)
def test_api_not_found(
    authenticated_client,
    method,
    path,
    target,
    data
):

    kwargs = {}

    if data is not None:

        kwargs["json"] = data

    with patch(
        f"services.subject_class_types.{target}",
        side_effect=NotFoundError(
            "Resource not found"
        )
    ):

        response = authenticated_client.request(
            method,
            path,
            **kwargs
        )

    assert response.status_code == 404


@pytest.mark.parametrize(
    "method,path,target,data",
    [
        (
            "POST",
            LIST_PATH,
            "create_subject_class_type",
            {"class_type": CLASS_TYPE}
        ),
        (
            "PATCH",
            ITEM_PATH,
            "update_subject_class_type",
            {"total_classes": 1}
        ),
        (
            "DELETE",
            ITEM_PATH,
            "delete_subject_class_type",
            None
        )
    ]
)
def test_api_conflict(
    authenticated_client,
    method,
    path,
    target,
    data
):

    kwargs = {}

    if data is not None:

        kwargs["json"] = data

    with patch(
        f"services.subject_class_types.{target}",
        side_effect=ConflictError("Test conflict")
    ):

        response = authenticated_client.request(
            method,
            path,
            **kwargs
        )

    assert response.status_code == 409


# ==========================================================
# 8. АВТЕНТИФІКАЦІЯ
# ==========================================================

@pytest.mark.parametrize(
    "method,path,data",
    [
        (
            "POST",
            LIST_PATH,
            {"class_type": CLASS_TYPE}
        ),
        ("GET", LIST_PATH, None),
        ("GET", ITEM_PATH, None),
        (
            "PATCH",
            ITEM_PATH,
            {"total_classes": 5}
        ),
        ("DELETE", ITEM_PATH, None)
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
        LIST_PATH,
        headers={
            "Authorization":
                "Bearer unverified-test-token"
        }
    )

    assert response.status_code == 503


# ==========================================================
# 9. ПЕРЕВІРКА OPENAPI
# ==========================================================

def test_subject_class_types_openapi(test_app):

    paths = test_app.openapi()["paths"]

    expected = {
        "/subjects/{subject_id}/class-types": {
            "get",
            "post"
        },
        "/subjects/{subject_id}/class-types/{class_type}": {
            "get",
            "patch",
            "delete"
        }
    }

    for path, methods in expected.items():

        assert set(paths[path]) == methods

        for operation in paths[path].values():

            assert operation["tags"] == [
                "Subject Class Types"
            ]

            assert "401" in operation["responses"]
            assert "404" in operation["responses"]
            assert "503" in operation["responses"]

            assert operation.get("security")
