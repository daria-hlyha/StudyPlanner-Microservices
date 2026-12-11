
"""
Модульне тестування ACL-клієнта Study Plan Service.
"""

import json

from email.message import Message
from unittest.mock import MagicMock
from urllib.error import URLError, HTTPError
from urllib.parse import urlparse, parse_qs
from uuid import uuid4

import pytest

from acl_client import (
    AccessPermissions,
    validate_access_response,
    check_resource_access
)

from auth_client import MAX_RESPONSE_SIZE
from exceptions import ServiceUnavailableError


# ==========================================================
# 1. ПІДГОТОВКА ТЕСТОВИХ ДАНИХ
# ==========================================================

@pytest.fixture
def resource_id():
    return uuid4()


@pytest.fixture
def viewer_payload(resource_id, other_user_id):
    return {
        "resource_id": str(resource_id),
        "user_id": str(other_user_id),
        "has_access": True,
        "role": "viewer",
        "can_view": True,
        "can_comment": False,
        "can_edit": False
    }


@pytest.fixture
def mock_opener(monkeypatch, viewer_payload):

    opener = MagicMock()
    response = MagicMock()

    response.status = 200

    headers = Message()
    headers["Content-Type"] = "application/json"
    response.headers = headers

    response.read.return_value = json.dumps(
        viewer_payload
    ).encode("utf-8")

    opener.open.return_value.__enter__.return_value = response

    factory = MagicMock(return_value=opener)

    monkeypatch.setattr(
        "acl_client.build_opener",
        factory
    )

    return opener, response, factory


@pytest.fixture
def check_access(
    test_settings,
    resource_id,
    test_user_id,
    other_user_id
):
    def check():
        return check_resource_access(
            resource_id=resource_id,
            user_id=other_user_id,
            owner_id=test_user_id
        )

    return check


# ==========================================================
# 2. ПЕРЕВІРКА РОЛЕЙ
# ==========================================================

def test_owner_permissions(
    resource_id,
    test_user_id,
    mock_opener
):
    """Власник має всі права без додаткового HTTP-запиту."""

    opener, response, factory = mock_opener

    result = check_resource_access(
        resource_id=resource_id,
        user_id=test_user_id,
        owner_id=test_user_id
    )

    assert result == AccessPermissions(
        has_access=True,
        role="owner",
        can_view=True,
        can_comment=True,
        can_edit=True
    )

    factory.assert_not_called()


def test_viewer_permissions(
    viewer_payload,
    resource_id,
    test_user_id,
    other_user_id
):
    """Viewer має право лише на перегляд."""

    result = validate_access_response(
        viewer_payload,
        resource_id,
        other_user_id,
        test_user_id
    )

    assert result.has_access is True
    assert result.role == "viewer"
    assert result.can_view is True
    assert result.can_comment is False
    assert result.can_edit is False


def test_commenter_permissions(
    viewer_payload,
    resource_id,
    test_user_id,
    other_user_id
):
    """Commenter може переглядати та коментувати."""

    viewer_payload["role"] = "commenter"
    viewer_payload["can_comment"] = True

    result = validate_access_response(
        viewer_payload,
        resource_id,
        other_user_id,
        test_user_id
    )

    assert result.has_access is True
    assert result.role == "commenter"
    assert result.can_view is True
    assert result.can_comment is True
    assert result.can_edit is False


def test_no_access(
    viewer_payload,
    resource_id,
    test_user_id,
    other_user_id
):
    """Користувач без дозволу не отримує жодних прав."""

    viewer_payload.update({
        "role": None,
        "has_access": False,
        "can_view": False,
        "can_comment": False,
        "can_edit": False
    })

    result = validate_access_response(
        viewer_payload,
        resource_id,
        other_user_id,
        test_user_id
    )

    assert result.role is None
    assert result.has_access is False
    assert result.can_view is False
    assert result.can_comment is False
    assert result.can_edit is False


# ==========================================================
# 3. ВАЛІДАЦІЯ ВІДПОВІДЕЙ AUTH SERVICE
# ==========================================================

@pytest.mark.parametrize(
    "payload",
    [None, [], "invalid", 123, True]
)
def test_invalid_payload(
    payload,
    resource_id,
    test_user_id,
    other_user_id
):
    """Відповідь повинна бути JSON-об'єктом."""

    with pytest.raises(ServiceUnavailableError):
        validate_access_response(
            payload,
            resource_id,
            other_user_id,
            test_user_id
        )


def test_wrong_resource_id(
    viewer_payload,
    resource_id,
    test_user_id,
    other_user_id
):
    """Ідентифікатор ресурсу повинен збігатися."""

    viewer_payload["resource_id"] = str(uuid4())

    with pytest.raises(ServiceUnavailableError):
        validate_access_response(
            viewer_payload,
            resource_id,
            other_user_id,
            test_user_id
        )


def test_wrong_user_id(
    viewer_payload,
    resource_id,
    test_user_id,
    other_user_id
):
    """Ідентифікатор користувача повинен збігатися."""

    viewer_payload["user_id"] = str(uuid4())

    with pytest.raises(ServiceUnavailableError):
        validate_access_response(
            viewer_payload,
            resource_id,
            other_user_id,
            test_user_id
        )


@pytest.mark.parametrize(
    "role",
    ["admin", "editor", "", 123, []]
)
def test_unknown_role(
    role,
    viewer_payload,
    resource_id,
    test_user_id,
    other_user_id
):
    """Непідтримувані ролі відхиляються."""

    viewer_payload["role"] = role

    with pytest.raises(ServiceUnavailableError):
        validate_access_response(
            viewer_payload,
            resource_id,
            other_user_id,
            test_user_id
        )


def test_fake_owner(
    viewer_payload,
    resource_id,
    test_user_id,
    other_user_id
):
    """Сторонній користувач не може отримати роль owner."""

    viewer_payload.update({
        "role": "owner",
        "has_access": True,
        "can_view": True,
        "can_comment": True,
        "can_edit": True
    })

    with pytest.raises(ServiceUnavailableError):
        validate_access_response(
            viewer_payload,
            resource_id,
            other_user_id,
            test_user_id
        )


@pytest.mark.parametrize(
    "field",
    [
        "has_access",
        "can_view",
        "can_comment",
        "can_edit"
    ]
)
def test_missing_permission(
    field,
    viewer_payload,
    resource_id,
    test_user_id,
    other_user_id
):
    """Усі поля прав доступу повинні бути присутні."""

    del viewer_payload[field]

    with pytest.raises(ServiceUnavailableError):
        validate_access_response(
            viewer_payload,
            resource_id,
            other_user_id,
            test_user_id
        )


@pytest.mark.parametrize(
    "value",
    [1, 0, "true", "false", None]
)
def test_invalid_permission_type(
    value,
    viewer_payload,
    resource_id,
    test_user_id,
    other_user_id
):
    """Права доступу повинні мати логічний тип."""

    viewer_payload["can_view"] = value

    with pytest.raises(ServiceUnavailableError):
        validate_access_response(
            viewer_payload,
            resource_id,
            other_user_id,
            test_user_id
        )


@pytest.mark.parametrize(
    "field",
    [
        "has_access",
        "can_view",
        "can_comment",
        "can_edit"
    ]
)
def test_inconsistent_permissions(
    field,
    viewer_payload,
    resource_id,
    test_user_id,
    other_user_id
):
    """Права повинні відповідати визначеній ролі."""

    viewer_payload[field] = not viewer_payload[field]

    with pytest.raises(ServiceUnavailableError):
        validate_access_response(
            viewer_payload,
            resource_id,
            other_user_id,
            test_user_id
        )


# ==========================================================
# 4. ПЕРЕВІРКА HTTP-ЗАПИТІВ
# ==========================================================

def test_successful_http_request(
    mock_opener,
    check_access,
    test_settings,
    resource_id,
    test_user_id,
    other_user_id
):
    """Перевірка адреси та параметрів запиту."""

    opener, response, factory = mock_opener

    result = check_access()

    assert result.role == "viewer"
    assert result.can_view is True

    opener.open.assert_called_once()

    request = opener.open.call_args.args[0]
    arguments = opener.open.call_args.kwargs

    parsed_url = urlparse(request.full_url)

    assert request.full_url.startswith(
        test_settings.auth_service_url + "/"
    )

    assert parsed_url.path == (
        "/api/v1/roles/access/check"
    )

    assert parse_qs(parsed_url.query) == {
        "resource_id": [str(resource_id)],
        "user_id": [str(other_user_id)],
        "owner_id": [str(test_user_id)]
    }

    assert request.get_method() == "GET"

    assert request.get_header("Accept") == (
        "application/json"
    )

    assert arguments["timeout"] == (
        test_settings.auth_service_timeout
    )

    response.read.assert_called_once_with(
        MAX_RESPONSE_SIZE + 1
    )


def test_http_access_denied(
    mock_opener,
    check_access,
    viewer_payload
):
    """Обробка відповіді про відсутність доступу."""

    opener, response, factory = mock_opener

    viewer_payload.update({
        "role": None,
        "has_access": False,
        "can_view": False,
        "can_comment": False,
        "can_edit": False
    })

    response.read.return_value = json.dumps(
        viewer_payload
    ).encode("utf-8")

    result = check_access()

    assert result.has_access is False
    assert result.can_view is False


# ==========================================================
# 5. ОБРОБКА ПОМИЛОК
# ==========================================================

@pytest.mark.parametrize(
    "status",
    [301, 401, 403, 404, 500, 503]
)
def test_http_error(
    status,
    mock_opener,
    check_access
):
    """HTTP-помилки не повинні надавати доступ."""

    opener, response, factory = mock_opener

    opener.open.side_effect = HTTPError(
        url="http://auth-service:8000",
        code=status,
        msg="Test HTTP error",
        hdrs=None,
        fp=None
    )

    with pytest.raises(ServiceUnavailableError):
        check_access()


@pytest.mark.parametrize(
    "error",
    [
        URLError("Connection refused"),
        TimeoutError("Request timeout"),
        OSError("Network error")
    ]
)
def test_network_error(
    error,
    mock_opener,
    check_access
):
    """Недоступність Auth Service обробляється безпечно."""

    opener, response, factory = mock_opener

    opener.open.side_effect = error

    with pytest.raises(ServiceUnavailableError):
        check_access()


def test_invalid_json(
    mock_opener,
    check_access
):
    """Некоректний JSON відхиляється."""

    opener, response, factory = mock_opener

    response.read.return_value = b"invalid json"

    with pytest.raises(ServiceUnavailableError):
        check_access()


def test_invalid_content_type(
    mock_opener,
    check_access
):
    """Відповідь повинна мати формат application/json."""

    opener, response, factory = mock_opener

    headers = Message()
    headers["Content-Type"] = "text/html"

    response.headers = headers

    with pytest.raises(ServiceUnavailableError):
        check_access()


def test_response_too_large(
    mock_opener,
    check_access
):
    """Завелика HTTP-відповідь відхиляється."""

    opener, response, factory = mock_opener

    response.read.return_value = (
        b"x" * (MAX_RESPONSE_SIZE + 1)
    )

    with pytest.raises(ServiceUnavailableError):
        check_access()


def test_unexpected_response_status(
    mock_opener,
    check_access
):
    """Клієнт приймає лише HTTP 200."""

    opener, response, factory = mock_opener

    response.status = 201

    with pytest.raises(ServiceUnavailableError):
        check_access()
