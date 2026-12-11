
"""
Автоматизовані тести зв'язків навчальних планів
із дисциплінами Study Plan Service.

Перевірка схем, бізнес-логіки, REST API,
прав власності та обробки винятків.
"""

from unittest.mock import MagicMock, patch
from uuid import UUID

import pytest

from pydantic import ValidationError
from psycopg.errors import ForeignKeyViolation

from dependencies import PaginationParams

from exceptions import (
    ConflictError,
    NotFoundError
)

from schemas.plan_subjects import PlanSubjectCreate

from services import plan_subjects as service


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

PLAN_PATH = f"/plans/{PLAN_ID}/subjects"

SUBJECT_PATH = f"{PLAN_PATH}/{SUBJECT_ID}"


@pytest.fixture
def subject_record():

    return {
        "id": SUBJECT_ID,
        "name": "Програмування",
        "short_name": "ПР",
        "academic_year": "2026/2027",
        "semester": 7,
        "assessment_type": "exam"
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
    subject_record
):
    """Підготовка спільних Mock-об'єктів."""

    with (
        patch(
            "services.plan_subjects.write_transaction",
            return_value=mock_connection
        ) as transaction,

        patch(
            "services.plan_subjects.get_connection",
            return_value=mock_connection
        ),

        patch(
            "services.plan_subjects.plans_repository"
        ) as plans,

        patch(
            "services.plan_access.repository",
            plans
        ),

        patch(
            "services.plan_subjects.subjects_repository"
        ) as subjects,

        patch(
            "services.plan_subjects.repository"
        ) as repository
    ):

        plans.get_plan.return_value = {
            "id": PLAN_ID,
            "user_id": USER_ID
        }
        plans.get_plan_owner_id.return_value = USER_ID

        subjects.get_subject.return_value = {
            **subject_record,
            "user_id": USER_ID
        }

        repository.list_plan_subjects.return_value = (
            [subject_record],
            1
        )

        repository.add_plan_subject.return_value = True

        repository.plan_subject_exists.return_value = True

        repository.has_plan_subject_dependencies.return_value = False

        repository.delete_plan_subject.return_value = True

        yield {
            "transaction": transaction,
            "plans": plans,
            "subjects": subjects,
            "repository": repository
        }


# ==========================================================
# 2. ПЕРЕВІРКА PYDANTIC-СХЕМ
# ==========================================================

def test_valid_create_schema():

    result = PlanSubjectCreate(
        subject_id=str(SUBJECT_ID)
    )

    assert result.subject_id == SUBJECT_ID


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"subject_id": None},
        {"subject_id": ""},
        {"subject_id": "invalid-uuid"},
        {
            "subject_id": str(SUBJECT_ID),
            "user_id": str(USER_ID)
        },
        {
            "subject_id": str(SUBJECT_ID),
            "plan_id": str(PLAN_ID)
        }
    ]
)
def test_invalid_create_schema(data):

    with pytest.raises(ValidationError):

        PlanSubjectCreate(**data)


# ==========================================================
# 3. ОТРИМАННЯ СПИСКУ ДИСЦИПЛІН ПЛАНУ
# ==========================================================

def test_service_list_plan_subjects(
    mock_service,
    mock_connection
):

    result = service.list_plan_subjects(
        user_id=USER_ID,
        plan_id=PLAN_ID,
        pagination=PaginationParams(
            limit=10,
            offset=0
        )
    )

    mock_service["plans"].get_plan_owner_id.assert_called_once_with(
        connection=mock_connection,
        plan_id=PLAN_ID
    )

    mock_service["repository"].list_plan_subjects.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        plan_id=PLAN_ID,
        limit=10,
        offset=0
    )

    assert result.total == 1
    assert result.limit == 10
    assert result.offset == 0

    assert result.items[0].id == SUBJECT_ID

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
    ].list_plan_subjects.return_value = ([], 0)

    result = service.list_plan_subjects(
        USER_ID,
        PLAN_ID,
        PaginationParams()
    )

    assert result.items == []
    assert result.total == 0



def test_service_list_plan_not_found(mock_service):

    mock_service[
        "plans"
    ].get_plan_owner_id.return_value = None

    with pytest.raises(
        NotFoundError,
        match="Study plan not found"
    ):

        service.list_plan_subjects(
            USER_ID,
            PLAN_ID,
            PaginationParams()
        )

    mock_service[
        "repository"
    ].list_plan_subjects.assert_not_called()


# ==========================================================
# 4. ДОДАВАННЯ ДИСЦИПЛІНИ
# ==========================================================

def test_service_add_subject(
    mock_service,
    mock_connection
):

    result = service.add_plan_subject(
        USER_ID,
        PLAN_ID,
        SUBJECT_ID
    )

    mock_service["transaction"].assert_called_once_with(
        USER_ID
    )

    mock_service["plans"].get_plan.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        plan_id=PLAN_ID
    )

    mock_service["subjects"].get_subject.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        subject_id=SUBJECT_ID
    )

    mock_service["repository"].add_plan_subject.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        plan_id=PLAN_ID,
        subject_id=SUBJECT_ID
    )

    assert result.id == SUBJECT_ID


def test_service_duplicate_subject(mock_service):

    mock_service[
        "repository"
    ].add_plan_subject.return_value = False

    with pytest.raises(
        ConflictError,
        match="Subject is already assigned"
    ):

        service.add_plan_subject(
            USER_ID,
            PLAN_ID,
            SUBJECT_ID
        )


@pytest.mark.parametrize(
    "operation",
    ["add_plan_subject", "delete_plan_subject"]
)
@pytest.mark.parametrize(
    "resource,error",
    [
        ("plans", "Study plan not found"),
        ("subjects", "Subject not found")
    ]
)
def test_service_missing_resource(
    mock_service,
    operation,
    resource,
    error
):

    if resource == "plans":

        mock_service[
            "plans"
        ].get_plan.return_value = None

    else:

        mock_service[
            "subjects"
        ].get_subject.return_value = None

    with pytest.raises(
        NotFoundError,
        match=error
    ):

        getattr(service, operation)(
            USER_ID,
            PLAN_ID,
            SUBJECT_ID
        )

    mock_service[
        "repository"
    ].add_plan_subject.assert_not_called()

    mock_service[
        "repository"
    ].delete_plan_subject.assert_not_called()

    mock_service[
        "repository"
    ].has_plan_subject_dependencies.assert_not_called()


# ==========================================================
# 5. ВИДАЛЕННЯ ЗВ'ЯЗКУ
# ==========================================================

def test_service_delete_subject(
    mock_service,
    mock_connection
):

    result = service.delete_plan_subject(
        USER_ID,
        PLAN_ID,
        SUBJECT_ID
    )

    mock_service["transaction"].assert_called_once_with(
        USER_ID
    )

    repository = mock_service["repository"]

    # Перевірка послідовності предметних операцій
    assert [
        call[0]
        for call in repository.method_calls
    ] == [
        "plan_subject_exists",
        "has_plan_subject_dependencies",
        "delete_plan_subject"
    ]

    for call in repository.method_calls:

        assert call.kwargs == {
            "connection": mock_connection,
            "user_id": USER_ID,
            "plan_id": PLAN_ID,
            "subject_id": SUBJECT_ID
        }

    assert result is None


def test_service_delete_missing_link(mock_service):

    repository = mock_service["repository"]

    repository.plan_subject_exists.return_value = False

    with pytest.raises(NotFoundError):

        service.delete_plan_subject(
            USER_ID,
            PLAN_ID,
            SUBJECT_ID
        )

    repository.has_plan_subject_dependencies.assert_not_called()

    repository.delete_plan_subject.assert_not_called()


def test_service_delete_with_dependencies(mock_service):

    repository = mock_service["repository"]

    repository.has_plan_subject_dependencies.return_value = True

    with pytest.raises(ConflictError):

        service.delete_plan_subject(
            USER_ID,
            PLAN_ID,
            SUBJECT_ID
        )

    repository.delete_plan_subject.assert_not_called()


def test_service_delete_not_completed(mock_service):

    mock_service[
        "repository"
    ].delete_plan_subject.return_value = False

    with pytest.raises(NotFoundError):

        service.delete_plan_subject(
            USER_ID,
            PLAN_ID,
            SUBJECT_ID
        )


def test_service_delete_foreign_key_conflict(
    mock_service,
    mock_connection
):

    mock_service[
        "repository"
    ].delete_plan_subject.side_effect = (
        ForeignKeyViolation("Test conflict")
    )

    with pytest.raises(ConflictError):

        service.delete_plan_subject(
            USER_ID,
            PLAN_ID,
            SUBJECT_ID
        )

    mock_connection.__exit__.assert_called_once()


# ==========================================================
# 6. ПЕРЕВІРКА REST API
# ==========================================================

@pytest.mark.parametrize(
    "method,path,target,status_code",
    [
        (
            "GET",
            PLAN_PATH,
            "list_plan_subjects",
            200
        ),
        (
            "POST",
            PLAN_PATH,
            "add_plan_subject",
            201
        ),
        (
            "DELETE",
            SUBJECT_PATH,
            "delete_plan_subject",
            204
        )
    ]
)
def test_api_success(
    authenticated_client,
    subject_record,
    method,
    path,
    target,
    status_code
):

    kwargs = {}

    if method == "GET":

        result = {
            "items": [subject_record],
            "total": 1,
            "limit": 50,
            "offset": 0
        }

    elif method == "POST":

        result = subject_record

        kwargs["json"] = {
            "subject_id": str(SUBJECT_ID)
        }

    else:

        result = None

    with patch(
        f"services.plan_subjects.{target}",
        return_value=result
    ) as operation:

        response = authenticated_client.request(
            method,
            path,
            **kwargs
        )

    assert response.status_code == status_code

    operation.assert_called_once()

    arguments = operation.call_args.kwargs

    assert arguments["user_id"] == USER_ID
    assert arguments["plan_id"] == PLAN_ID

    if method == "GET":

        assert response.json()["total"] == 1

        assert response.json()["items"][0]["id"] == (
            str(SUBJECT_ID)
        )

        assert arguments["pagination"] == PaginationParams()
        assert arguments["token"] == "test-token"

    else:

        assert arguments["subject_id"] == SUBJECT_ID

    if method == "POST":

        assert response.json()["id"] == str(SUBJECT_ID)

    elif method == "DELETE":

        assert response.content == b""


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
        PLAN_PATH,
        params=params
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "method,path,kwargs",
    [
        (
            "GET",
            "/plans/invalid/subjects",
            {}
        ),
        (
            "POST",
            PLAN_PATH,
            {"json": {"subject_id": "invalid"}}
        ),
        (
            "DELETE",
            f"{PLAN_PATH}/invalid",
            {}
        )
    ]
)
def test_api_invalid_uuid(
    authenticated_client,
    method,
    path,
    kwargs
):

    response = authenticated_client.request(
        method,
        path,
        **kwargs
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "method,path,target",
    [
        ("GET", PLAN_PATH, "list_plan_subjects"),
        ("POST", PLAN_PATH, "add_plan_subject"),
        ("DELETE", SUBJECT_PATH, "delete_plan_subject")
    ]
)
def test_api_not_found(
    authenticated_client,
    method,
    path,
    target
):

    kwargs = {}

    if method == "POST":

        kwargs["json"] = {
            "subject_id": str(SUBJECT_ID)
        }

    with patch(
        f"services.plan_subjects.{target}",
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

    assert response.json() == {
        "detail": "Resource not found"
    }


@pytest.mark.parametrize(
    "method,path,target",
    [
        ("POST", PLAN_PATH, "add_plan_subject"),
        ("DELETE", SUBJECT_PATH, "delete_plan_subject")
    ]
)
def test_api_conflict(
    authenticated_client,
    method,
    path,
    target
):

    kwargs = {}

    if method == "POST":

        kwargs["json"] = {
            "subject_id": str(SUBJECT_ID)
        }

    with patch(
        f"services.plan_subjects.{target}",
        side_effect=ConflictError("Test conflict")
    ):

        response = authenticated_client.request(
            method,
            path,
            **kwargs
        )

    assert response.status_code == 409


# ==========================================================
# 7. АВТЕНТИФІКАЦІЯ
# ==========================================================

@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", PLAN_PATH),
        ("POST", PLAN_PATH),
        ("DELETE", SUBJECT_PATH)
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
            "subject_id": str(SUBJECT_ID)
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
        PLAN_PATH,
        headers={
            "Authorization":
                "Bearer unverified-test-token"
        }
    )

    assert response.status_code == 401


# ==========================================================
# 8. ПЕРЕВІРКА OPENAPI
# ==========================================================

def test_plan_subjects_openapi(test_app):

    paths = test_app.openapi()["paths"]

    expected = {
        "/plans/{plan_id}/subjects": {
            "get",
            "post"
        },
        "/plans/{plan_id}/subjects/{subject_id}": {
            "delete"
        }
    }

    for path, methods in expected.items():

        assert set(paths[path]) == methods

        for operation in paths[path].values():

            assert operation["tags"] == [
                "Plan Subjects"
            ]

            assert "401" in operation["responses"]
            assert "404" in operation["responses"]
            assert "503" in operation["responses"]

            assert operation.get("security")
