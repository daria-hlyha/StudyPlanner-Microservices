
"""
Автоматизовані тести навчальних дисциплін
Study Plan Service.

Модуль перевіряє Pydantic-схеми, бізнес-логіку,
REST API, права власності та обробку винятків.
"""

from datetime import datetime, timezone
from unittest.mock import MagicMock, patch
from uuid import UUID

import pytest

from psycopg.errors import ForeignKeyViolation
from pydantic import ValidationError

from dependencies import PaginationParams

from exceptions import (
    BadRequestError,
    ConflictError,
    NotFoundError
)

from schemas.subjects import (
    SubjectCreate,
    SubjectUpdate
)

from services import subjects as service


# ==========================================================
# 1. ТЕСТОВІ ДАНІ
# ==========================================================

USER_ID = UUID(
    "11111111-1111-4111-8111-111111111111"
)

OTHER_USER_ID = UUID(
    "22222222-2222-4222-8222-222222222222"
)

SUBJECT_ID = UUID(
    "33333333-3333-4333-8333-333333333333"
)

SUBJECT_PATH = f"/subjects/{SUBJECT_ID}"


@pytest.fixture
def subject_data():
    """Коректні вхідні дані навчальної дисципліни."""

    return {
        "name": "Мікросервісна архітектура",
        "short_name": "МАтР",
        "description": "Навчальна дисципліна",
        "academic_year": "2026/2027",
        "semester": 7,
        "assessment_type": "exam"
    }


@pytest.fixture
def subject_record(subject_data):
    """Імітація запису, отриманого з PostgreSQL."""

    timestamp = datetime(
        2026, 11, 28, 12, 0,
        tzinfo=timezone.utc
    )

    return {
        "id": SUBJECT_ID,
        "user_id": USER_ID,
        **subject_data,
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
# 2. ПЕРЕВІРКА СХЕМ СТВОРЕННЯ
# ==========================================================

def test_create_schema_minimal():
    """Створення дисципліни лише з обов'язковою назвою."""

    result = SubjectCreate(
        name="Математика"
    )

    assert result.name == "Математика"
    assert result.short_name is None
    assert result.description is None
    assert result.academic_year is None
    assert result.semester is None
    assert result.assessment_type is None


def test_create_schema_full(subject_data):
    """Створення дисципліни з усіма полями."""

    result = SubjectCreate(**subject_data)

    assert result.model_dump() == subject_data


def test_create_schema_strip_names():
    """Видалення крайніх пробілів у назвах."""

    result = SubjectCreate(
        name="  Математика  ",
        short_name="  МАТ  "
    )

    assert result.name == "Математика"
    assert result.short_name == "МАТ"


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"name": ""},
        {"name": "   "},
        {"name": None},
        {"name": "A" * 256},
        {"name": "Test", "short_name": ""},
        {"name": "Test", "short_name": "A" * 51},
        {"name": "Test", "academic_year": "2026"},
        {"name": "Test", "academic_year": "2026/2028"},
        {"name": "Test", "academic_year": "2027/2026"},
        {"name": "Test", "academic_year": "2026-2027"},
        {"name": "Test", "semester": 0},
        {"name": "Test", "semester": -1},
        {"name": "Test", "semester": 32768},
        {"name": "Test", "semester": "7"},
        {"name": "Test", "semester": True},
        {"name": "Test", "assessment_type": "unknown"},
        {"name": "Test", "user_id": str(OTHER_USER_ID)},
        {"name": "Test", "id": str(SUBJECT_ID)},
        {"name": "Test", "created_at": "2026-11-28"}
    ]
)
def test_invalid_create_schema(data):
    """Відхилення некоректних вхідних даних."""

    with pytest.raises(ValidationError):

        SubjectCreate(**data)


@pytest.mark.parametrize(
    "assessment_type",
    [
        "credit",
        "exam",
        "graded_credit",
        "other"
    ]
)
def test_allowed_assessment_types(assessment_type):
    """Перевірка дозволених типів підсумкового контролю."""

    result = SubjectCreate(
        name="Test",
        assessment_type=assessment_type
    )

    assert result.assessment_type == assessment_type


# ==========================================================
# 3. ПЕРЕВІРКА СХЕМ ОНОВЛЕННЯ
# ==========================================================

def test_partial_update_schema():
    """Оновлення лише явно переданого поля."""

    result = SubjectUpdate(
        name="Нова назва"
    )

    assert result.model_dump(
        exclude_unset=True
    ) == {
        "name": "Нова назва"
    }


@pytest.mark.parametrize(
    "field",
    [
        "short_name",
        "description",
        "academic_year",
        "semester",
        "assessment_type"
    ]
)
def test_nullable_update_fields(field):
    """Очищення необов'язкових полів через NULL."""

    result = SubjectUpdate(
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
        {"name": None},
        {"name": ""},
        {"name": "   "},
        {"name": "A" * 256},
        {"short_name": ""},
        {"academic_year": "2026/2029"},
        {"semester": 0},
        {"assessment_type": "invalid"},
        {"user_id": str(OTHER_USER_ID)}
    ]
)
def test_invalid_update_schema(data):
    """Відхилення некоректних полів оновлення."""

    with pytest.raises(ValidationError):

        SubjectUpdate(**data)


# ==========================================================
# 4. ПЕРЕВІРКА БІЗНЕС-ЛОГІКИ
# ==========================================================

def test_service_create_subject(
    subject_data,
    subject_record,
    mock_connection
):
    """Перевірка створення дисципліни через сервіс."""

    data = SubjectCreate(**subject_data)

    with (
        patch(
            "services.subjects.write_transaction",
            return_value=mock_connection
        ) as transaction,

        patch(
            "services.subjects.repository.create_subject",
            return_value=subject_record
        ) as repository
    ):

        result = service.create_subject(
            USER_ID,
            data
        )

    transaction.assert_called_once_with(USER_ID)

    repository.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        data=subject_data
    )

    assert result.id == SUBJECT_ID
    assert result.user_id == USER_ID


def test_service_list_subjects(
    subject_record,
    mock_connection
):
    """Перевірка пагінації та передавання фільтрів."""

    with (
        patch(
            "services.subjects.get_connection",
            return_value=mock_connection
        ),

        patch(
            "services.subjects.repository.list_subjects",
            return_value=([subject_record], 1)
        ) as repository
    ):

        result = service.list_subjects(
            user_id=USER_ID,
            pagination=PaginationParams(
                limit=10,
                offset=0
            ),
            search="Мікросервісна",
            academic_year="2026/2027",
            semester=7,
            assessment_type="exam"
        )

    repository.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        limit=10,
        offset=0,
        search="Мікросервісна",
        academic_year="2026/2027",
        semester=7,
        assessment_type="exam"
    )

    cursor = (
        mock_connection.cursor.return_value
        .__enter__.return_value
    )

    query = cursor.execute.call_args.args[0]

    assert "REPEATABLE READ" in query
    assert "READ ONLY" in query

    assert result.total == 1
    assert result.limit == 10
    assert result.offset == 0
    assert result.items[0].id == SUBJECT_ID


def test_service_empty_list(mock_connection):
    """Перевірка порожнього списку дисциплін."""

    with (
        patch(
            "services.subjects.get_connection",
            return_value=mock_connection
        ),

        patch(
            "services.subjects.repository.list_subjects",
            return_value=([], 0)
        )
    ):

        result = service.list_subjects(
            USER_ID,
            PaginationParams()
        )

    assert result.items == []
    assert result.total == 0


def test_service_get_subject(
    subject_record,
    mock_connection
):
    """Перевірка отримання дисципліни за UUID."""

    with (
        patch(
            "services.subjects.get_connection",
            return_value=mock_connection
        ),

        patch(
            "services.subjects.repository.get_subject",
            return_value=subject_record
        ) as repository
    ):

        result = service.get_subject(
            USER_ID,
            SUBJECT_ID
        )

    repository.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        subject_id=SUBJECT_ID
    )

    assert result.id == SUBJECT_ID


def test_service_subject_not_found(mock_connection):
    """Відхилення запиту відсутнього ресурсу."""

    with (
        patch(
            "services.subjects.get_connection",
            return_value=mock_connection
        ),

        patch(
            "services.subjects.repository.get_subject",
            return_value=None
        )
    ):

        with pytest.raises(
            NotFoundError,
            match="Subject not found"
        ):

            service.get_subject(
                USER_ID,
                SUBJECT_ID
            )


def test_service_update_subject(
    subject_record,
    mock_connection
):
    """Перевірка часткового оновлення."""

    updated_record = {
        **subject_record,
        "description": None
    }

    with (
        patch(
            "services.subjects.write_transaction",
            return_value=mock_connection
        ) as transaction,

        patch(
            "services.subjects.repository.update_subject",
            return_value=updated_record
        ) as repository
    ):

        result = service.update_subject(
            USER_ID,
            SUBJECT_ID,
            SubjectUpdate(description=None)
        )

    transaction.assert_called_once_with(USER_ID)

    repository.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        subject_id=SUBJECT_ID,
        data={"description": None}
    )

    assert result.description is None
    assert result.name == subject_record["name"]


def test_service_empty_update():
    """Порожній PATCH не повинен відкривати транзакцію."""

    with patch(
        "services.subjects.write_transaction"
    ) as transaction:

        with pytest.raises(BadRequestError):

            service.update_subject(
                USER_ID,
                SUBJECT_ID,
                SubjectUpdate()
            )

    transaction.assert_not_called()


def test_service_update_not_found(mock_connection):
    """Відхилення оновлення відсутнього ресурсу."""

    with (
        patch(
            "services.subjects.write_transaction",
            return_value=mock_connection
        ),

        patch(
            "services.subjects.repository.update_subject",
            return_value=None
        )
    ):

        with pytest.raises(NotFoundError):

            service.update_subject(
                USER_ID,
                SUBJECT_ID,
                SubjectUpdate(name="New name")
            )


def test_service_delete_subject(mock_connection):
    """Перевірка успішного видалення дисципліни."""

    with (
        patch(
            "services.subjects.write_transaction",
            return_value=mock_connection
        ) as transaction,

        patch(
            "services.subjects.repository.delete_subject",
            return_value=True
        ) as repository
    ):

        result = service.delete_subject(
            USER_ID,
            SUBJECT_ID
        )

    transaction.assert_called_once_with(USER_ID)

    repository.assert_called_once_with(
        connection=mock_connection,
        user_id=USER_ID,
        subject_id=SUBJECT_ID
    )

    assert result is None


def test_service_delete_not_found(mock_connection):
    """Відхилення видалення відсутньої дисципліни."""

    with (
        patch(
            "services.subjects.write_transaction",
            return_value=mock_connection
        ),

        patch(
            "services.subjects.repository.delete_subject",
            return_value=False
        )
    ):

        with pytest.raises(NotFoundError):

            service.delete_subject(
                USER_ID,
                SUBJECT_ID
            )


def test_service_delete_conflict(mock_connection):
    """Перетворення порушення зовнішнього ключа на конфлікт."""

    with (
        patch(
            "services.subjects.write_transaction",
            return_value=mock_connection
        ),

        patch(
            "services.subjects.repository.delete_subject",
            side_effect=ForeignKeyViolation(
                "Test foreign key violation"
            )
        )
    ):

        with pytest.raises(ConflictError):

            service.delete_subject(
                USER_ID,
                SUBJECT_ID
            )

    mock_connection.__exit__.assert_called_once()


# ==========================================================
# 5. ПЕРЕВІРКА REST API
# ==========================================================

def test_api_create_subject(
    authenticated_client,
    subject_data,
    subject_record
):
    """Перевірка POST /subjects."""

    with patch(
        "services.subjects.repository.create_subject",
        return_value=subject_record
    ) as repository:

        with patch(
            "services.subjects.write_transaction"
        ):

            response = authenticated_client.post(
                "/subjects",
                json=subject_data
            )

    assert response.status_code == 201

    assert response.json()["id"] == str(SUBJECT_ID)
    assert response.json()["user_id"] == str(USER_ID)

    assert repository.call_args.kwargs["user_id"] == USER_ID


def test_api_list_subjects(
    authenticated_client,
    subject_record
):
    """Перевірка GET /subjects."""

    with patch(
        "services.subjects.list_subjects",
        return_value={
            "items": [subject_record],
            "total": 1,
            "limit": 10,
            "offset": 0
        }
    ) as list_subjects:

        response = authenticated_client.get(
            "/subjects",
            params={
                "search": "МАтР",
                "academic_year": "2026/2027",
                "semester": 7,
                "assessment_type": "exam",
                "limit": 10
            }
        )

    assert response.status_code == 200

    assert response.json()["total"] == 1
    assert response.json()["limit"] == 10
    assert len(response.json()["items"]) == 1

    list_subjects.assert_called_once_with(
        user_id=USER_ID,
        pagination=PaginationParams(
            limit=10,
            offset=0
        ),
        search="МАтР",
        academic_year="2026/2027",
        semester=7,
        assessment_type="exam"
    )


def test_api_get_subject(
    authenticated_client,
    subject_record
):
    """Перевірка GET /subjects/{subject_id}."""

    with patch(
        "services.subjects.get_subject",
        return_value=subject_record
    ) as get_subject:

        response = authenticated_client.get(
            SUBJECT_PATH
        )

    assert response.status_code == 200

    assert response.json()["id"] == str(SUBJECT_ID)

    get_subject.assert_called_once_with(
        user_id=USER_ID,
        subject_id=SUBJECT_ID
    )


def test_api_update_subject(
    authenticated_client,
    subject_record
):
    """Перевірка PATCH /subjects/{subject_id}."""

    updated_record = {
        **subject_record,
        "description": None
    }

    with patch(
        "services.subjects.update_subject",
        return_value=updated_record
    ) as update_subject:

        response = authenticated_client.patch(
            SUBJECT_PATH,
            json={
                "description": None
            }
        )

    assert response.status_code == 200

    assert response.json()["description"] is None

    arguments = update_subject.call_args.kwargs

    assert arguments["user_id"] == USER_ID
    assert arguments["subject_id"] == SUBJECT_ID

    assert arguments["data"].model_dump(
        exclude_unset=True
    ) == {
        "description": None
    }


def test_api_delete_subject(authenticated_client):
    """Перевірка DELETE /subjects/{subject_id}."""

    with patch(
        "services.subjects.delete_subject",
        return_value=None
    ) as delete_subject:

        response = authenticated_client.delete(
            SUBJECT_PATH
        )

    assert response.status_code == 204
    assert response.content == b""

    delete_subject.assert_called_once_with(
        user_id=USER_ID,
        subject_id=SUBJECT_ID
    )


# ==========================================================
# 6. ПЕРЕВІРКА HTTP-ПОМИЛОК
# ==========================================================

def test_api_invalid_create(authenticated_client):
    """Некоректне створення дисципліни."""

    with patch(
        "services.subjects.create_subject"
    ) as create_subject:

        response = authenticated_client.post(
            "/subjects",
            json={"name": ""}
        )

    assert response.status_code == 422

    create_subject.assert_not_called()


def test_api_invalid_update(authenticated_client):
    """Заборона очищення обов'язкової назви."""

    with patch(
        "services.subjects.update_subject"
    ) as update_subject:

        response = authenticated_client.patch(
            SUBJECT_PATH,
            json={"name": None}
        )

    assert response.status_code == 422

    update_subject.assert_not_called()


def test_api_empty_update(authenticated_client):
    """Порожнє часткове оновлення."""

    response = authenticated_client.patch(
        SUBJECT_PATH,
        json={}
    )

    assert response.status_code == 400

    assert response.json() == {
        "detail": "No fields provided for update"
    }


def test_api_invalid_uuid(authenticated_client):
    """Відхилення некоректного ідентифікатора."""

    response = authenticated_client.get(
        "/subjects/invalid-uuid"
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": 101},
        {"offset": -1},
        {"semester": 0},
        {"semester": 32768},
        {"academic_year": "2026/2029"},
        {"assessment_type": "unknown"},
        {"search": ""},
        {"search": "A" * 256}
    ]
)
def test_api_invalid_filters(
    authenticated_client,
    params
):
    """Відхилення некоректних параметрів списку."""

    with patch(
        "services.subjects.list_subjects"
    ) as list_subjects:

        response = authenticated_client.get(
            "/subjects",
            params=params
        )

    assert response.status_code == 422

    list_subjects.assert_not_called()


@pytest.mark.parametrize(
    "method,target",
    [
        ("GET", "get_subject"),
        ("PATCH", "update_subject"),
        ("DELETE", "delete_subject")
    ]
)
def test_api_subject_not_found(
    authenticated_client,
    method,
    target
):
    """Відхилення операцій з відсутньою дисципліною."""

    kwargs = {}

    if method == "PATCH":

        kwargs["json"] = {
            "name": "New name"
        }

    with patch(
        f"services.subjects.{target}",
        side_effect=NotFoundError(
            "Subject not found"
        )
    ):

        response = authenticated_client.request(
            method,
            SUBJECT_PATH,
            **kwargs
        )

    assert response.status_code == 404

    assert response.json() == {
        "detail": "Subject not found"
    }


def test_api_delete_conflict(authenticated_client):
    """Перевірка HTTP 409 для пов'язаної дисципліни."""

    with patch(
        "services.subjects.delete_subject",
        side_effect=ConflictError(
            "Subject has related resources"
        )
    ):

        response = authenticated_client.delete(
            SUBJECT_PATH
        )

    assert response.status_code == 409


# ==========================================================
# 7. ПЕРЕВІРКА АВТЕНТИФІКАЦІЇ
# ==========================================================

@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "/subjects"),
        ("POST", "/subjects"),
        ("GET", SUBJECT_PATH),
        ("PATCH", SUBJECT_PATH),
        ("DELETE", SUBJECT_PATH)
    ]
)
def test_api_requires_authentication(
    api_client,
    method,
    path
):
    """Усі предметні маршрути потребують автентифікації."""

    kwargs = {}

    if method in ("POST", "PATCH"):

        kwargs["json"] = {
            "name": "Test"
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
    """Неперевірений JWT не надає доступу."""

    response = api_client.get(
        "/subjects",
        headers={
            "Authorization": "Bearer unverified-test-token"
        }
    )

    assert response.status_code == 401


# ==========================================================
# 8. ПЕРЕВІРКА ІЗОЛЯЦІЇ КОРИСТУВАЧІВ
# ==========================================================

def test_independent_user_clients(
    client_factory,
    subject_record,
    mock_connection
):
    """Перевірка передавання різних UUID власників."""

    first_client = client_factory(USER_ID)

    second_client = client_factory(OTHER_USER_ID)

    def find_subject(
        connection,
        user_id,
        subject_id
    ):

        if (
            user_id == USER_ID
            and subject_id == SUBJECT_ID
        ):
            return subject_record

        return None

    with (
        patch(
            "services.subjects.get_connection",
            return_value=mock_connection
        ),

        patch(
            "services.subjects.repository.get_subject",
            side_effect=find_subject
        ) as repository
    ):

        first_response = first_client.get(
            SUBJECT_PATH
        )

        second_response = second_client.get(
            SUBJECT_PATH
        )

        repeated_response = first_client.get(
            SUBJECT_PATH
        )

    assert first_response.status_code == 200

    assert second_response.status_code == 404

    assert repeated_response.status_code == 200

    received_user_ids = [
        call.kwargs["user_id"]
        for call in repository.call_args_list
    ]

    assert received_user_ids == [
        USER_ID,
        OTHER_USER_ID,
        USER_ID
    ]


# ==========================================================
# 9. ПЕРЕВІРКА OPENAPI
# ==========================================================

def test_subjects_openapi(test_app):
    """Перевірка реєстрації п'яти предметних маршрутів."""

    paths = test_app.openapi()["paths"]

    assert set(paths["/subjects"]) == {
        "get",
        "post"
    }

    assert set(paths["/subjects/{subject_id}"]) == {
        "get",
        "patch",
        "delete"
    }

    for path in [
        "/subjects",
        "/subjects/{subject_id}"
    ]:

        for operation in paths[path].values():

            assert operation["tags"] == ["Subjects"]

            assert "401" in operation["responses"]

            assert "503" in operation["responses"]

            assert operation.get("security")
