
"""
Автоматизовані тести навчальних занять Study Plan Service.

Перевірка схем, бізнес-логіки, часових інтервалів,
налаштувань типів занять та REST API.
"""

from datetime import datetime, timezone
from unittest.mock import MagicMock, patch
from uuid import UUID

import pytest

from pydantic import ValidationError
from psycopg.errors import ForeignKeyViolation

from dependencies import PaginationParams
from dictionaries import CLASS_TYPES, EDUCATION_FORMATS
from exceptions import (
    BadRequestError,
    ConflictError,
    NotFoundError
)

from schemas.classes import ClassCreate, ClassUpdate
from services import classes as service


# ==========================================================
# 1. ТЕСТОВІ ДАНІ
# ==========================================================

USER_ID = UUID("11111111-1111-4111-8111-111111111111")
SUBJECT_ID = UUID("44444444-4444-4444-8444-444444444444")
CLASS_ID = UUID("88888888-8888-4888-8888-888888888888")
OTHER_SUBJECT_ID = UUID("99999999-9999-4999-8999-999999999999")

ITEM_PATH = f"/classes/{CLASS_ID}"

START = datetime(
    2026, 12, 16, 8, 0,
    tzinfo=timezone.utc
)

END = datetime(
    2026, 12, 16, 9, 30,
    tzinfo=timezone.utc
)


def class_data(**fields):
    """Базові вхідні дані заняття."""

    return {
        "subject_id": SUBJECT_ID,
        "class_type": "practical",
        "education_format": "online",
        "class_number": 3,
        "start_at": START,
        "end_at": END,
        **fields
    }


@pytest.fixture
def class_record():

    return {
        "id": CLASS_ID,
        **class_data(),
        "teacher": "Викладач",
        "classroom": None,
        "meeting_url": "https://example.com/lesson",
        "description": "Практичне заняття",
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
def mock_service(mock_connection, class_record):

    with (
        patch(
            "services.classes.write_transaction",
            return_value=mock_connection
        ) as transaction,

        patch(
            "services.classes.get_connection",
            return_value=mock_connection
        ),

        patch(
            "services.classes.subjects_repository"
        ) as subjects,

        patch(
            "services.classes.class_types_repository"
        ) as class_types,

        patch(
            "services.classes.repository"
        ) as repository
    ):

        subjects.get_subject.return_value = {
            "id": SUBJECT_ID,
            "user_id": USER_ID
        }

        class_types.get_subject_class_type.return_value = {
            "subject_id": SUBJECT_ID,
            "class_type": "practical",
            "total_classes": 7
        }

        class_types.create_subject_class_type.return_value = {
            "subject_id": SUBJECT_ID,
            "class_type": "practical",
            "total_classes": None
        }

        repository.create_class.return_value = class_record
        repository.get_class.return_value = class_record
        repository.update_class.return_value = class_record

        repository.list_classes.return_value = (
            [class_record], 1
        )

        repository.has_class_events.return_value = False
        repository.delete_class.return_value = True

        yield {
            "transaction": transaction,
            "subjects": subjects,
            "class_types": class_types,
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

    result = ClassCreate(
        **class_data(class_type=class_type)
    )

    assert result.class_type == class_type


@pytest.mark.parametrize(
    "education_format",
    [None, *EDUCATION_FORMATS]
)
def test_allowed_education_formats(education_format):

    result = ClassCreate(
        **class_data(
            education_format=education_format
        )
    )

    assert result.education_format == education_format


@pytest.mark.parametrize(
    "number",
    [None, 1, 7, 32767]
)
def test_valid_class_number(number):

    result = ClassCreate(
        **class_data(class_number=number)
    )

    assert result.class_number == number


@pytest.mark.parametrize(
    "number",
    [0, -1, 32768, 1.5, "5", True]
)
def test_invalid_class_number(number):

    with pytest.raises(ValidationError):
        ClassCreate(
            **class_data(class_number=number)
        )

    with pytest.raises(ValidationError):
        ClassUpdate(class_number=number)


@pytest.mark.parametrize(
    "url",
    [
        None,
        "https://example.com/lesson",
        "http://example.com/lesson"
    ]
)
def test_valid_meeting_url(url):

    result = ClassCreate(
        **class_data(meeting_url=url)
    )

    assert result.meeting_url == url


@pytest.mark.parametrize(
    "url",
    [
        "",
        "not-a-url",
        "ftp://example.com",
        "javascript:alert(1)",
        "https://",
        "https://example.com/" + "a" * 2100
    ]
)
def test_invalid_meeting_url(url):

    with pytest.raises(ValidationError):
        ClassCreate(
            **class_data(meeting_url=url)
        )


@pytest.mark.parametrize(
    "fields",
    [
        {"subject_id": None},
        {"subject_id": "invalid"},
        {"class_type": "unknown"},
        {"education_format": "unknown"},
        {"start_at": None},
        {"end_at": None},
        {"start_at": "2026-12-16T10:00:00"},
        {"end_at": "2026-12-16T11:30:00"},
        {"teacher": " "},
        {"teacher": "A" * 256},
        {"classroom": "A" * 101},
        {"user_id": USER_ID},
        {"plan_id": USER_ID}
    ]
)
def test_invalid_create_schema(fields):

    with pytest.raises(ValidationError):
        ClassCreate(**class_data(**fields))


@pytest.mark.parametrize(
    "field",
    ["subject_id", "class_type", "start_at", "end_at"]
)
def test_required_update_fields(field):

    with pytest.raises(ValidationError):
        ClassUpdate(**{field: None})


@pytest.mark.parametrize(
    "field",
    [
        "class_number",
        "education_format",
        "teacher",
        "classroom",
        "meeting_url",
        "description"
    ]
)
def test_nullable_update_fields(field):

    result = ClassUpdate(**{field: None})

    assert result.model_dump(
        exclude_unset=True
    ) == {field: None}


def test_strip_text_fields():

    result = ClassCreate(
        **class_data(
            teacher="  Викладач  ",
            classroom="  305  "
        )
    )

    assert result.teacher == "Викладач"
    assert result.classroom == "305"


# ==========================================================
# 3. НАЛАШТУВАННЯ ТИПІВ ЗАНЯТЬ
# ==========================================================

def test_existing_configuration(
    mock_service,
    mock_connection
):

    service.validate_class_context(
        mock_connection,
        USER_ID,
        class_data()
    )

    mock_service[
        "class_types"
    ].create_subject_class_type.assert_not_called()


def test_automatic_configuration(
    mock_service,
    mock_connection
):

    class_types = mock_service["class_types"]

    class_types.get_subject_class_type.return_value = None

    service.validate_class_context(
        mock_connection,
        USER_ID,
        class_data()
    )

    class_types.create_subject_class_type.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        subject_id=SUBJECT_ID,
        class_type="practical",
        total_classes=None
    )


def test_configuration_conflict_retry(
    mock_service,
    mock_connection
):

    class_types = mock_service["class_types"]

    class_types.get_subject_class_type.side_effect = [
        None,
        {"total_classes": 7}
    ]

    class_types.create_subject_class_type.return_value = None

    service.validate_class_context(
        mock_connection,
        USER_ID,
        class_data()
    )

    assert class_types.get_subject_class_type.call_count == 2


def test_configuration_unavailable(
    mock_service,
    mock_connection
):

    class_types = mock_service["class_types"]

    class_types.get_subject_class_type.return_value = None
    class_types.create_subject_class_type.return_value = None

    with pytest.raises(ConflictError):

        service.validate_class_context(
            mock_connection,
            USER_ID,
            class_data()
        )


@pytest.mark.parametrize(
    "number,total",
    [
        (None, 7),
        (1, 7),
        (7, 7),
        (20, None)
    ]
)
def test_valid_number_configuration(
    mock_service,
    mock_connection,
    number,
    total
):

    mock_service[
        "class_types"
    ].get_subject_class_type.return_value = {
        "total_classes": total
    }

    service.validate_class_context(
        mock_connection,
        USER_ID,
        class_data(class_number=number)
    )


def test_number_exceeds_total(
    mock_service,
    mock_connection
):

    with pytest.raises(
        ConflictError,
        match="Class number cannot exceed"
    ):

        service.validate_class_context(
            mock_connection,
            USER_ID,
            class_data(class_number=8)
        )


def test_subject_not_found(
    mock_service,
    mock_connection
):

    mock_service["subjects"].get_subject.return_value = None

    with pytest.raises(NotFoundError):

        service.validate_class_context(
            mock_connection,
            USER_ID,
            class_data()
        )

    mock_service[
        "class_types"
    ].get_subject_class_type.assert_not_called()


# ==========================================================
# 4. СТВОРЕННЯ ТА ЧАСОВІ ІНТЕРВАЛИ
# ==========================================================

def test_create_class_utc(
    mock_service,
    mock_connection
):

    data = ClassCreate(
        **class_data(
            start_at="2026-12-16T10:00:00+02:00",
            end_at="2026-12-16T11:30:00+02:00"
        )
    )

    result = service.create_class(USER_ID, data)

    mock_service["transaction"].assert_called_once_with(
        USER_ID
    )

    arguments = mock_service[
        "repository"
    ].create_class.call_args.kwargs

    assert arguments["connection"] == mock_connection
    assert arguments["user_id"] == USER_ID

    values = arguments["data"]

    assert values["start_at"] == START
    assert values["end_at"] == END

    assert values["start_at"].utcoffset().total_seconds() == 0
    assert values["end_at"].utcoffset().total_seconds() == 0

    assert result.id == CLASS_ID


@pytest.mark.parametrize(
    "end_at",
    [
        START,
        datetime(
            2026, 12, 16, 7, 0,
            tzinfo=timezone.utc
        )
    ]
)
def test_invalid_create_interval(end_at):

    data = ClassCreate(
        **class_data(end_at=end_at)
    )

    with patch(
        "services.classes.write_transaction"
    ) as transaction:

        with pytest.raises(BadRequestError):
            service.create_class(USER_ID, data)

        transaction.assert_not_called()


def test_same_instant_different_offsets():

    data = ClassCreate(
        **class_data(
            start_at="2026-12-16T10:00:00+02:00",
            end_at="2026-12-16T08:00:00Z"
        )
    )

    with pytest.raises(BadRequestError):
        service.create_class(USER_ID, data)


# ==========================================================
# 5. ОТРИМАННЯ ЗАНЯТЬ
# ==========================================================

def test_list_classes(
    mock_service,
    mock_connection
):

    result = service.list_classes(
        user_id=USER_ID,
        pagination=PaginationParams(
            limit=10,
            offset=0
        ),
        subject_id=SUBJECT_ID,
        class_type="practical",
        education_format="online",
        date_from=START,
        date_to=END,
        search="Викладач"
    )

    mock_service["repository"].list_classes.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        limit=10,
        offset=0,
        subject_id=SUBJECT_ID,
        class_type="practical",
        education_format="online",
        date_from=START,
        date_to=END,
        search="Викладач"
    )

    assert result.total == 1
    assert result.items[0].id == CLASS_ID

    cursor = (
        mock_connection.cursor.return_value
        .__enter__.return_value
    )

    query = cursor.execute.call_args.args[0]

    assert "REPEATABLE READ" in query
    assert "READ ONLY" in query


def test_invalid_list_interval():

    with patch(
        "services.classes.get_connection"
    ) as connection:

        with pytest.raises(BadRequestError):

            service.list_classes(
                USER_ID,
                PaginationParams(),
                date_from=END,
                date_to=START
            )

        connection.assert_not_called()


def test_get_class(mock_service):

    result = service.get_class(
        USER_ID,
        CLASS_ID
    )

    assert result.id == CLASS_ID
    assert result.subject_id == SUBJECT_ID


# ==========================================================
# 6. ЧАСТКОВЕ ОНОВЛЕННЯ
# ==========================================================

def test_update_description(
    mock_service,
    mock_connection,
    class_record
):

    repository = mock_service["repository"]

    repository.update_class.return_value = {
        **class_record,
        "description": None
    }

    result = service.update_class(
        USER_ID,
        CLASS_ID,
        ClassUpdate(description=None)
    )

    repository.update_class.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        class_id=CLASS_ID,
        data={"description": None}
    )

    assert result.description is None


def test_update_time_with_dependencies(
    mock_service,
    class_record
):

    repository = mock_service["repository"]

    repository.has_class_events.return_value = True

    new_start = datetime(
        2026, 12, 16, 8, 30,
        tzinfo=timezone.utc
    )

    repository.update_class.return_value = {
        **class_record,
        "start_at": new_start
    }

    result = service.update_class(
        USER_ID,
        CLASS_ID,
        ClassUpdate(start_at=new_start)
    )

    repository.has_class_events.assert_not_called()

    assert result.start_at == new_start


def test_partial_update_invalid_interval(mock_service):

    with pytest.raises(BadRequestError):

        service.update_class(
            USER_ID,
            CLASS_ID,
            ClassUpdate(start_at=END)
        )

    mock_service[
        "repository"
    ].update_class.assert_not_called()


def test_update_class_number_conflict(mock_service):

    with pytest.raises(ConflictError):

        service.update_class(
            USER_ID,
            CLASS_ID,
            ClassUpdate(class_number=8)
        )

    mock_service[
        "repository"
    ].update_class.assert_not_called()


def test_change_subject_with_events(mock_service):

    repository = mock_service["repository"]

    repository.has_class_events.return_value = True

    with pytest.raises(ConflictError):

        service.update_class(
            USER_ID,
            CLASS_ID,
            ClassUpdate(subject_id=OTHER_SUBJECT_ID)
        )

    repository.has_class_events.assert_called_once()
    repository.update_class.assert_not_called()


def test_change_subject_without_events(
    mock_service,
    class_record
):

    repository = mock_service["repository"]

    repository.update_class.return_value = {
        **class_record,
        "subject_id": OTHER_SUBJECT_ID
    }

    result = service.update_class(
        USER_ID,
        CLASS_ID,
        ClassUpdate(subject_id=OTHER_SUBJECT_ID)
    )

    assert result.subject_id == OTHER_SUBJECT_ID

    repository.has_class_events.assert_called_once()
    repository.update_class.assert_called_once()


def test_empty_update():

    with patch(
        "services.classes.write_transaction"
    ) as transaction:

        with pytest.raises(BadRequestError):

            service.update_class(
                USER_ID,
                CLASS_ID,
                ClassUpdate()
            )

        transaction.assert_not_called()


@pytest.mark.parametrize(
    "operation",
    ["get_class", "update_class", "delete_class"]
)
def test_class_not_found(mock_service, operation):

    repository = mock_service["repository"]

    repository.get_class.return_value = None

    args = [USER_ID, CLASS_ID]

    if operation == "update_class":
        args.append(ClassUpdate(description="Test"))

    with pytest.raises(NotFoundError):
        getattr(service, operation)(*args)

    repository.detach_class_events.assert_not_called()


# ==========================================================
# 7. БЕЗПЕЧНЕ ВИДАЛЕННЯ
# ==========================================================

def test_safe_delete_order(
    mock_service,
    mock_connection
):

    repository = mock_service["repository"]

    service.delete_class(
        USER_ID,
        CLASS_ID
    )

    assert [
        call[0]
        for call in repository.method_calls
    ] == [
        "get_class",
        "detach_class_events",
        "delete_class"
    ]

    repository.detach_class_events.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        class_id=CLASS_ID
    )


@pytest.mark.parametrize(
    "operation",
    ["create_class", "update_class", "delete_class"]
)
def test_foreign_key_conflict(mock_service, operation):

    repository = mock_service["repository"]

    getattr(
        repository,
        operation
    ).side_effect = ForeignKeyViolation("Test conflict")

    if operation == "create_class":

        args = [USER_ID, ClassCreate(**class_data())]

    elif operation == "update_class":

        args = [
            USER_ID,
            CLASS_ID,
            ClassUpdate(description="Test")
        ]

    else:

        args = [USER_ID, CLASS_ID]

    with pytest.raises(ConflictError):
        getattr(service, operation)(*args)


# ==========================================================
# 8. REST API
# ==========================================================

API_CASES = [
    (
        "POST",
        "/classes",
        "create_class",
        201,
        {
            "subject_id": str(SUBJECT_ID),
            "class_type": "practical",
            "start_at": START.isoformat(),
            "end_at": END.isoformat()
        }
    ),
    ("GET", "/classes", "list_classes", 200, None),
    ("GET", ITEM_PATH, "get_class", 200, None),
    (
        "PATCH",
        ITEM_PATH,
        "update_class",
        200,
        {"description": "Updated"}
    ),
    ("DELETE", ITEM_PATH, "delete_class", 204, None)
]


@pytest.mark.parametrize(
    "method,path,target,code,data",
    API_CASES
)
def test_api_success(
    authenticated_client,
    class_record,
    method,
    path,
    target,
    code,
    data
):

    result = class_record

    if target == "list_classes":

        result = {
            "items": [class_record],
            "total": 1,
            "limit": 50,
            "offset": 0
        }

    elif target == "delete_class":

        result = None

    kwargs = {"json": data} if data is not None else {}

    with patch(
        f"services.classes.{target}",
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

    if path == ITEM_PATH:
        assert operation.call_args.kwargs["class_id"] == CLASS_ID

    if method == "DELETE":

        assert response.content == b""

    elif target == "list_classes":

        assert response.json()["total"] == 1

    else:

        assert response.json()["id"] == str(CLASS_ID)


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": 101},
        {"offset": -1},
        {"subject_id": "invalid"},
        {"class_type": "unknown"},
        {"education_format": "unknown"},
        {"date_from": "invalid"},
        {"date_from": "2026-12-16T10:00:00"},
        {"search": ""}
    ]
)
def test_api_invalid_filters(
    authenticated_client,
    params
):

    response = authenticated_client.get(
        "/classes",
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
        "services.classes.delete_class",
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
        "/classes",
        headers={
            "Authorization": "Bearer unverified-test-token"
        }
    )

    assert response.status_code == 503


def test_classes_openapi(test_app):

    paths = test_app.openapi()["paths"]

    expected = {
        "/classes": {"get", "post"},
        "/classes/{class_id}": {
            "get", "patch", "delete"
        }
    }

    for path, methods in expected.items():

        assert set(paths[path]) == methods

        for operation in paths[path].values():

            assert operation["tags"] == ["Classes"]

            assert "401" in operation["responses"]
            assert "503" in operation["responses"]

            assert operation.get("security")
