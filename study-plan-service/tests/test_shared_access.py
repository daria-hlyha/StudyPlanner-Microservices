
"""
Тестування отримання списку спільних
навчальних планів через Auth Service.
"""

import json

from email.message import Message
from unittest.mock import MagicMock
from urllib.error import HTTPError, URLError
from uuid import uuid4

import pytest

from acl_client import (
    SharedPlanAccess,
    validate_shared_access_response,
    list_shared_plan_access
)

from auth_client import MAX_RESPONSE_SIZE

from exceptions import (
    UnauthorizedError,
    ServiceUnavailableError
)


# ==========================================================
# 1. ТЕСТОВІ ДАНІ
# ==========================================================

@pytest.fixture
def shared_payload(test_user_id, other_user_id):

    return {
        "access_id": str(uuid4()),
        "resource_id": str(uuid4()),
        "resource_type": "study_plan",
        "owner_id": str(other_user_id),
        "user_id": str(test_user_id),
        "username": "test_user",
        "full_name": "Test User",
        "role": "viewer",
        "granted_at": "2026-12-11T12:00:00Z"
    }


@pytest.fixture
def mock_http(monkeypatch, shared_payload):

    response = MagicMock()

    response.status = 200
    response.headers = Message()
    response.headers["Content-Type"] = "application/json"

    response.read.return_value = json.dumps(
        [shared_payload]
    ).encode("utf-8")

    opener = MagicMock()

    opener.open.return_value.__enter__.return_value = response

    factory = MagicMock(
        return_value=opener
    )

    monkeypatch.setattr(
        "acl_client.build_opener",
        factory
    )

    return opener, response, factory


# ==========================================================
# 2. КОРЕКТНІ ВІДПОВІДІ AUTH SERVICE
# ==========================================================

def test_empty_shared_access(test_user_id):

    result = validate_shared_access_response(
        [],
        test_user_id
    )

    assert result == []


@pytest.mark.parametrize(
    "role",
    ["viewer", "commenter"]
)
def test_valid_shared_access(
    role,
    shared_payload,
    test_user_id
):

    shared_payload["role"] = role

    result = validate_shared_access_response(
        [shared_payload],
        test_user_id
    )

    assert len(result) == 1

    assert isinstance(
        result[0],
        SharedPlanAccess
    )

    assert result[0].role == role
    assert result[0].user_id == test_user_id

    assert str(result[0].resource_id) == (
        shared_payload["resource_id"]
    )

    assert str(result[0].owner_id) == (
        shared_payload["owner_id"]
    )

    assert str(result[0].access_id) == (
        shared_payload["access_id"]
    )


def test_multiple_shared_plans(
    shared_payload,
    test_user_id
):

    second_plan = {
        **shared_payload,
        "access_id": str(uuid4()),
        "resource_id": str(uuid4()),
        "role": "commenter"
    }

    result = validate_shared_access_response(
        [shared_payload, second_plan],
        test_user_id
    )

    assert len(result) == 2
    assert result[0].role == "viewer"
    assert result[1].role == "commenter"


def test_ignore_other_resource_types(
    shared_payload,
    test_user_id
):

    schedule = {
        **shared_payload,
        "access_id": str(uuid4()),
        "resource_id": str(uuid4()),
        "resource_type": "schedule"
    }

    result = validate_shared_access_response(
        [shared_payload, schedule],
        test_user_id
    )

    assert len(result) == 1

    assert str(result[0].resource_id) == (
        shared_payload["resource_id"]
    )


# ==========================================================
# 3. НЕКОРЕКТНА СТРУКТУРА ВІДПОВІДІ
# ==========================================================

@pytest.mark.parametrize(
    "payload",
    [None, {}, "invalid", 123, True]
)
def test_invalid_payload(
    payload,
    test_user_id
):

    with pytest.raises(ServiceUnavailableError):

        validate_shared_access_response(
            payload,
            test_user_id
        )


@pytest.mark.parametrize(
    "item",
    [None, [], "invalid", 123]
)
def test_invalid_list_item(
    item,
    test_user_id
):

    with pytest.raises(ServiceUnavailableError):

        validate_shared_access_response(
            [item],
            test_user_id
        )


@pytest.mark.parametrize(
    "field",
    [
        "access_id",
        "resource_id",
        "owner_id",
        "user_id",
        "resource_type",
        "role"
    ]
)
def test_missing_field(
    field,
    shared_payload,
    test_user_id
):

    del shared_payload[field]

    with pytest.raises(ServiceUnavailableError):

        validate_shared_access_response(
            [shared_payload],
            test_user_id
        )


@pytest.mark.parametrize(
    "field",
    [
        "access_id",
        "resource_id",
        "owner_id",
        "user_id"
    ]
)
def test_invalid_uuid(
    field,
    shared_payload,
    test_user_id
):

    shared_payload[field] = "invalid-uuid"

    with pytest.raises(ServiceUnavailableError):

        validate_shared_access_response(
            [shared_payload],
            test_user_id
        )


# ==========================================================
# 4. ПЕРЕВІРКИ БЕЗПЕКИ
# ==========================================================

def test_wrong_user(
    shared_payload,
    test_user_id
):

    shared_payload["user_id"] = str(uuid4())

    with pytest.raises(ServiceUnavailableError):

        validate_shared_access_response(
            [shared_payload],
            test_user_id
        )


def test_own_plan_in_shared_list(
    shared_payload,
    test_user_id
):

    shared_payload["owner_id"] = str(test_user_id)

    with pytest.raises(ServiceUnavailableError):

        validate_shared_access_response(
            [shared_payload],
            test_user_id
        )


@pytest.mark.parametrize(
    "role",
    ["owner", "admin", "editor", "", None]
)
def test_invalid_shared_role(
    role,
    shared_payload,
    test_user_id
):

    shared_payload["role"] = role

    with pytest.raises(ServiceUnavailableError):

        validate_shared_access_response(
            [shared_payload],
            test_user_id
        )


def test_duplicate_resource(
    shared_payload,
    test_user_id
):

    duplicate = {
        **shared_payload,
        "access_id": str(uuid4())
    }

    with pytest.raises(ServiceUnavailableError):

        validate_shared_access_response(
            [shared_payload, duplicate],
            test_user_id
        )


# ==========================================================
# 5. HTTP-ВЗАЄМОДІЯ З AUTH SERVICE
# ==========================================================

def test_successful_http_request(
    test_settings,
    test_user_id,
    shared_payload,
    mock_http
):

    opener, response, factory = mock_http

    result = list_shared_plan_access(
        token="test-token",
        user_id=test_user_id
    )

    assert len(result) == 1

    assert result[0].role == "viewer"

    request = opener.open.call_args.args[0]

    assert request.full_url == (
        f"{test_settings.auth_service_url}"
        "/api/v1/roles/access/my"
    )

    assert request.get_method() == "GET"

    assert request.get_header("Authorization") == (
        "Bearer test-token"
    )

    assert request.get_header("Accept") == (
        "application/json"
    )

    assert opener.open.call_args.kwargs["timeout"] == (
        test_settings.auth_service_timeout
    )

    response.read.assert_called_once_with(
        MAX_RESPONSE_SIZE + 1
    )


def test_missing_token(
    test_user_id,
    mock_http
):

    opener, response, factory = mock_http

    with pytest.raises(UnauthorizedError):

        list_shared_plan_access(
            token="",
            user_id=test_user_id
        )

    factory.assert_not_called()


@pytest.mark.parametrize(
    "status_code",
    [401, 403]
)
def test_unauthorized_http_response(
    status_code,
    test_settings,
    test_user_id,
    mock_http
):

    opener, response, factory = mock_http

    opener.open.side_effect = HTTPError(
        url="http://auth-service/api/v1/roles/access/my",
        code=status_code,
        msg="Unauthorized",
        hdrs=None,
        fp=None
    )

    with pytest.raises(UnauthorizedError):

        list_shared_plan_access(
            "test-token",
            test_user_id
        )


@pytest.mark.parametrize(
    "status_code",
    [301, 404, 500, 503]
)
def test_http_error(
    status_code,
    test_settings,
    test_user_id,
    mock_http
):

    opener, response, factory = mock_http

    opener.open.side_effect = HTTPError(
        url="http://auth-service/api/v1/roles/access/my",
        code=status_code,
        msg="HTTP error",
        hdrs=None,
        fp=None
    )

    with pytest.raises(ServiceUnavailableError):

        list_shared_plan_access(
            "test-token",
            test_user_id
        )


@pytest.mark.parametrize(
    "error",
    [
        URLError("Connection refused"),
        TimeoutError("Timeout"),
        OSError("Network error")
    ]
)
def test_network_error(
    error,
    test_settings,
    test_user_id,
    mock_http
):

    opener, response, factory = mock_http

    opener.open.side_effect = error

    with pytest.raises(ServiceUnavailableError):

        list_shared_plan_access(
            "test-token",
            test_user_id
        )


# ==========================================================
# 6. НЕКОРЕКТНІ HTTP-ВІДПОВІДІ
# ==========================================================

def test_invalid_json(
    test_settings,
    test_user_id,
    mock_http
):

    opener, response, factory = mock_http

    response.read.return_value = b"invalid json"

    with pytest.raises(ServiceUnavailableError):

        list_shared_plan_access(
            "test-token",
            test_user_id
        )


def test_invalid_content_type(
    test_settings,
    test_user_id,
    mock_http
):

    opener, response, factory = mock_http

    response.headers.replace_header(
        "Content-Type",
        "text/html"
    )

    with pytest.raises(ServiceUnavailableError):

        list_shared_plan_access(
            "test-token",
            test_user_id
        )


def test_response_too_large(
    test_settings,
    test_user_id,
    mock_http
):

    opener, response, factory = mock_http

    response.read.return_value = (
        b"x" * (MAX_RESPONSE_SIZE + 1)
    )

    with pytest.raises(ServiceUnavailableError):

        list_shared_plan_access(
            "test-token",
            test_user_id
        )


def test_unexpected_response_status(
    test_settings,
    test_user_id,
    mock_http
):

    opener, response, factory = mock_http

    response.status = 201

    with pytest.raises(ServiceUnavailableError):

        list_shared_plan_access(
            "test-token",
            test_user_id
        )
