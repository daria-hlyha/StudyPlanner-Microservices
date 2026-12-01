
"""
Інтеграційні тести типів навчальних занять.

Перевірка реальних операцій PostgreSQL,
обмежень кількості занять та власності ресурсів.
"""

from uuid import UUID

import pytest

from psycopg.rows import dict_row

from database import get_connection


# ==========================================================
# 1. ДОПОМІЖНІ ФУНКЦІЇ
# ==========================================================

def create_subject(
    client,
    name="Програмування"
):

    response = client.post(
        "/subjects",
        json={"name": name}
    )

    assert response.status_code == 201, response.text

    return response.json()["id"]


def create_class_type(
    client,
    subject_id,
    class_type="practical",
    total_classes=None
):

    response = client.post(
        f"/subjects/{subject_id}/class-types",
        json={
            "class_type": class_type,
            "total_classes": total_classes
        }
    )

    assert response.status_code == 201, response.text

    return response.json()


def fetch_class_type(
    subject_id,
    class_type
):
    """Отримання фактичного запису PostgreSQL."""

    with get_connection() as connection:

        with connection.cursor(
            row_factory=dict_row
        ) as cursor:

            cursor.execute("""
                SELECT
                    subject_id,
                    class_type,
                    total_classes

                FROM study_plan.subject_class_types

                WHERE subject_id = %s
                  AND class_type = %s
            """, (
                UUID(subject_id),
                class_type
            ))

            return cursor.fetchone()


def insert_scheduled_class(
    subject_id,
    class_type,
    class_number=None
):
    """Створення тестового навчального заняття."""

    with get_connection() as connection:

        with connection.cursor() as cursor:

            cursor.execute("""
                INSERT INTO study_plan.scheduled_classes (
                    subject_id,
                    class_type,
                    class_number,
                    start_at,
                    end_at
                )

                VALUES (%s, %s, %s, %s, %s)

                RETURNING id
            """, (
                UUID(subject_id),
                class_type,
                class_number,
                "2026-12-01T10:00:00Z",
                "2026-12-01T11:30:00Z"
            ))

            return cursor.fetchone()[0]


# ==========================================================
# 2. ПІДГОТОВКА ТЕСТОВИХ ДАНИХ
# ==========================================================

@pytest.fixture
def configured_subject(authenticated_client):

    subject_id = create_subject(
        authenticated_client
    )

    create_class_type(
        authenticated_client,
        subject_id,
        class_type="practical",
        total_classes=7
    )

    return subject_id


# ==========================================================
# 3. ПОВНИЙ ЦИКЛ CRUD
# ==========================================================

def test_class_type_crud(authenticated_client):

    subject_id = create_subject(
        authenticated_client
    )

    path = f"/subjects/{subject_id}/class-types"

    item_path = f"{path}/practical"

    # Початковий порожній список
    response = authenticated_client.get(path)

    assert response.status_code == 200

    assert response.json() == {
        "items": [],
        "total": 0,
        "limit": 50,
        "offset": 0
    }

    # CREATE
    created = create_class_type(
        authenticated_client,
        subject_id,
        "practical",
        7
    )

    assert created == {
        "subject_id": subject_id,
        "class_type": "practical",
        "total_classes": 7
    }

    record = fetch_class_type(
        subject_id,
        "practical"
    )

    assert record["total_classes"] == 7

    # READ
    response = authenticated_client.get(item_path)

    assert response.status_code == 200

    assert response.json() == created

    # UPDATE
    response = authenticated_client.patch(
        item_path,
        json={"total_classes": 10}
    )

    assert response.status_code == 200

    assert response.json()["total_classes"] == 10

    assert fetch_class_type(
        subject_id,
        "practical"
    )["total_classes"] == 10

    # Очищення кількості
    response = authenticated_client.patch(
        item_path,
        json={"total_classes": None}
    )

    assert response.status_code == 200

    assert response.json()["total_classes"] is None

    assert fetch_class_type(
        subject_id,
        "practical"
    )["total_classes"] is None

    # DELETE
    response = authenticated_client.delete(item_path)

    assert response.status_code == 204

    assert response.content == b""

    assert fetch_class_type(
        subject_id,
        "practical"
    ) is None

    assert authenticated_client.get(
        item_path
    ).status_code == 404

    assert authenticated_client.delete(
        item_path
    ).status_code == 404

    # Дисципліна повинна залишитися
    assert authenticated_client.get(
        f"/subjects/{subject_id}"
    ).status_code == 200


# ==========================================================
# 4. ЗАХИСТ ВІД ДУБЛЮВАННЯ
# ==========================================================

def test_duplicate_class_type(
    authenticated_client,
    configured_subject
):

    subject_id = configured_subject

    path = f"/subjects/{subject_id}/class-types"

    response = authenticated_client.post(
        path,
        json={
            "class_type": "practical",
            "total_classes": 10
        }
    )

    assert response.status_code == 409

    assert response.json() == {
        "detail":
            "Class type is already configured "
            "for this subject"
    }

    assert fetch_class_type(
        subject_id,
        "practical"
    )["total_classes"] == 7

    response = authenticated_client.get(path)

    assert response.status_code == 200

    assert response.json()["total"] == 1


# ==========================================================
# 5. НЕЗАЛЕЖНІСТЬ НАЛАШТУВАНЬ ДИСЦИПЛІН
# ==========================================================

def test_same_class_type_for_different_subjects(
    authenticated_client
):

    first = create_subject(
        authenticated_client,
        "Програмування"
    )

    second = create_subject(
        authenticated_client,
        "Бази даних"
    )

    create_class_type(
        authenticated_client,
        first,
        "lecture",
        16
    )

    create_class_type(
        authenticated_client,
        second,
        "lecture",
        10
    )

    response = authenticated_client.patch(
        f"/subjects/{first}/class-types/lecture",
        json={"total_classes": 20}
    )

    assert response.status_code == 200

    assert fetch_class_type(
        first,
        "lecture"
    )["total_classes"] == 20

    assert fetch_class_type(
        second,
        "lecture"
    )["total_classes"] == 10


# ==========================================================
# 6. СОРТУВАННЯ ТА ПАГІНАЦІЯ
# ==========================================================

def test_class_type_pagination(authenticated_client):

    subject_id = create_subject(
        authenticated_client
    )

    for class_type in [
        "practical",
        "lecture",
        "exam"
    ]:

        create_class_type(
            authenticated_client,
            subject_id,
            class_type
        )

    path = f"/subjects/{subject_id}/class-types"

    expected = [
        "exam",
        "lecture",
        "practical"
    ]

    for offset, class_type in enumerate(expected):

        response = authenticated_client.get(
            path,
            params={
                "limit": 1,
                "offset": offset
            }
        )

        assert response.status_code == 200

        result = response.json()

        assert result["total"] == 3
        assert result["limit"] == 1
        assert result["offset"] == offset

        assert len(result["items"]) == 1

        assert result["items"][0]["class_type"] == (
            class_type
        )

    response = authenticated_client.get(
        path,
        params={
            "limit": 1,
            "offset": 3
        }
    )

    assert response.status_code == 200

    assert response.json()["total"] == 3

    assert response.json()["items"] == []


# ==========================================================
# 7. ІЗОЛЯЦІЯ КОРИСТУВАЧІВ
# ==========================================================

def test_class_type_owner_isolation(
    client_factory,
    test_user_id,
    other_user_id
):

    first_client = client_factory(test_user_id)

    second_client = client_factory(other_user_id)

    first = create_subject(
        first_client,
        "Дисципліна A"
    )

    second = create_subject(
        second_client,
        "Дисципліна B"
    )

    create_class_type(
        first_client,
        first,
        "practical",
        7
    )

    create_class_type(
        second_client,
        second,
        "practical",
        5
    )

    path = f"/subjects/{first}/class-types"

    item_path = f"{path}/practical"

    # Заборона отримання чужого списку
    assert second_client.get(
        path
    ).status_code == 404

    # Заборона отримання чужого налаштування
    assert second_client.get(
        item_path
    ).status_code == 404

    # Заборона створення налаштування
    # для чужої дисципліни
    assert second_client.post(
        path,
        json={"class_type": "lecture"}
    ).status_code == 404

    # Заборона стороннього оновлення
    assert second_client.patch(
        item_path,
        json={"total_classes": 20}
    ).status_code == 404

    # Заборона стороннього видалення
    assert second_client.delete(
        item_path
    ).status_code == 404

    assert fetch_class_type(
        first,
        "practical"
    )["total_classes"] == 7

    assert fetch_class_type(
        second,
        "practical"
    )["total_classes"] == 5

    assert fetch_class_type(
        first,
        "lecture"
    ) is None


# ==========================================================
# 8. ВІДСУТНІ РЕСУРСИ
# ==========================================================

def test_missing_resources(authenticated_client):

    missing = (
        "99999999-9999-4999-8999-999999999999"
    )

    path = f"/subjects/{missing}/class-types"

    assert authenticated_client.get(
        path
    ).status_code == 404

    assert authenticated_client.post(
        path,
        json={"class_type": "lecture"}
    ).status_code == 404

    subject_id = create_subject(
        authenticated_client
    )

    item_path = (
        f"/subjects/{subject_id}/class-types/lecture"
    )

    assert authenticated_client.get(
        item_path
    ).status_code == 404

    assert authenticated_client.patch(
        item_path,
        json={"total_classes": 5}
    ).status_code == 404

    assert authenticated_client.delete(
        item_path
    ).status_code == 404


# ==========================================================
# 9. ПЕРЕВІРКА НАЙБІЛЬШОГО НОМЕРА ЗАНЯТТЯ
# ==========================================================

def test_total_classes_number_constraint(
    authenticated_client,
    configured_subject
):

    subject_id = configured_subject

    for number in [1, 2, 5]:

        insert_scheduled_class(
            subject_id,
            "practical",
            number
        )

    path = (
        f"/subjects/{subject_id}/class-types/practical"
    )

    # Існує три записи, але найбільший номер — 5
    response = authenticated_client.patch(
        path,
        json={"total_classes": 4}
    )

    assert response.status_code == 409

    assert response.json() == {
        "detail":
            "Total classes cannot be less "
            "than the highest scheduled class number"
    }

    # Після конфлікту дані не повинні змінитися
    assert fetch_class_type(
        subject_id,
        "practical"
    )["total_classes"] == 7

    # Значення, рівне найбільшому номеру, допустиме
    response = authenticated_client.patch(
        path,
        json={"total_classes": 5}
    )

    assert response.status_code == 200

    assert response.json()["total_classes"] == 5

    # Збільшення кількості
    response = authenticated_client.patch(
        path,
        json={"total_classes": 10}
    )

    assert response.status_code == 200

    assert response.json()["total_classes"] == 10

    # Встановлення невизначеної кількості
    response = authenticated_client.patch(
        path,
        json={"total_classes": None}
    )

    assert response.status_code == 200

    assert response.json()["total_classes"] is None

    # Повторне встановлення надто малої кількості
    response = authenticated_client.patch(
        path,
        json={"total_classes": 3}
    )

    assert response.status_code == 409

    assert fetch_class_type(
        subject_id,
        "practical"
    )["total_classes"] is None


# ==========================================================
# 10. ЗАНЯТТЯ БЕЗ НОМЕРА
# ==========================================================

def test_unnumbered_classes(
    authenticated_client,
    configured_subject
):

    subject_id = configured_subject

    insert_scheduled_class(
        subject_id,
        "practical",
        None
    )

    path = (
        f"/subjects/{subject_id}/class-types/practical"
    )

    # Заняття без номера не впливає на MAX()
    response = authenticated_client.patch(
        path,
        json={"total_classes": 1}
    )

    assert response.status_code == 200

    assert response.json()["total_classes"] == 1

    # Але наявність заняття блокує видалення
    response = authenticated_client.delete(path)

    assert response.status_code == 409

    assert fetch_class_type(
        subject_id,
        "practical"
    ) is not None


# ==========================================================
# 11. ЗАХИСТ ЗАЛЕЖНИХ ЗАНЯТЬ
# ==========================================================

def test_delete_class_type_with_dependencies(
    authenticated_client,
    configured_subject
):

    subject_id = configured_subject

    class_id = insert_scheduled_class(
        subject_id,
        "practical",
        5
    )

    path = (
        f"/subjects/{subject_id}/class-types/practical"
    )

    response = authenticated_client.delete(path)

    assert response.status_code == 409

    assert response.json() == {
        "detail":
            "Class type cannot be deleted "
            "because it has scheduled classes"
    }

    assert fetch_class_type(
        subject_id,
        "practical"
    )["total_classes"] == 7

    with get_connection() as connection:

        with connection.cursor() as cursor:

            cursor.execute("""
                SELECT id
                FROM study_plan.scheduled_classes
                WHERE id = %s
            """, (class_id,))

            assert cursor.fetchone()[0] == class_id

            # Видалення тестового залежного заняття
            cursor.execute("""
                DELETE FROM study_plan.scheduled_classes
                WHERE id = %s
            """, (class_id,))

    # Після усунення залежності видалення дозволено
    response = authenticated_client.delete(path)

    assert response.status_code == 204

    assert fetch_class_type(
        subject_id,
        "practical"
    ) is None


# ==========================================================
# 12. НЕЗАЛЕЖНІ ТИПИ ТА ДИСЦИПЛІНИ
# ==========================================================

def test_unrelated_classes_do_not_block_operations(
    authenticated_client,
    configured_subject
):

    first_subject = configured_subject

    second_subject = create_subject(
        authenticated_client,
        "Інша дисципліна"
    )

    create_class_type(
        authenticated_client,
        first_subject,
        "lecture",
        16
    )

    create_class_type(
        authenticated_client,
        second_subject,
        "practical",
        10
    )

    # Заняття іншого типу тієї самої дисципліни
    lecture_id = insert_scheduled_class(
        first_subject,
        "lecture",
        12
    )

    # Заняття того самого типу іншої дисципліни
    practical_id = insert_scheduled_class(
        second_subject,
        "practical",
        9
    )

    path = (
        f"/subjects/{first_subject}/class-types/practical"
    )

    # Незалежні заняття не обмежують кількість
    response = authenticated_client.patch(
        path,
        json={"total_classes": 1}
    )

    assert response.status_code == 200

    # Незалежні заняття не блокують видалення
    response = authenticated_client.delete(path)

    assert response.status_code == 204

    assert fetch_class_type(
        first_subject,
        "practical"
    ) is None

    assert fetch_class_type(
        first_subject,
        "lecture"
    )["total_classes"] == 16

    assert fetch_class_type(
        second_subject,
        "practical"
    )["total_classes"] == 10

    with get_connection() as connection:

        with connection.cursor() as cursor:

            for class_id in [
                lecture_id,
                practical_id
            ]:

                cursor.execute("""
                    SELECT id
                    FROM study_plan.scheduled_classes
                    WHERE id = %s
                """, (class_id,))

                assert cursor.fetchone()[0] == class_id


# ==========================================================
# 13. ВИДАЛЕННЯ ДИСЦИПЛІНИ
# ==========================================================

def test_subject_delete_cascades_class_types(
    authenticated_client,
    configured_subject
):

    subject_id = configured_subject

    create_class_type(
        authenticated_client,
        subject_id,
        "lecture",
        16
    )

    response = authenticated_client.delete(
        f"/subjects/{subject_id}"
    )

    assert response.status_code == 204

    # Налаштування видаляються через ON DELETE CASCADE
    assert fetch_class_type(
        subject_id,
        "practical"
    ) is None

    assert fetch_class_type(
        subject_id,
        "lecture"
    ) is None


def test_subject_delete_with_scheduled_classes(
    authenticated_client,
    configured_subject
):
    subject_id = configured_subject
    class_id = insert_scheduled_class(subject_id, "practical", 1)
    other_subject = create_subject(authenticated_client, "Інша дисципліна")
    create_class_type(authenticated_client, other_subject, "practical", 7)
    other_class = insert_scheduled_class(other_subject, "practical", 1)

    response = authenticated_client.delete(f"/subjects/{subject_id}")
    assert response.status_code == 204, response.text
    assert authenticated_client.get(f"/subjects/{subject_id}").status_code == 404
    assert authenticated_client.get(f"/classes/{class_id}").status_code == 404
    assert fetch_class_type(subject_id, "practical") is None
    assert authenticated_client.get(f"/subjects/{other_subject}").status_code == 200
    assert authenticated_client.get(f"/classes/{other_class}").status_code == 200
    assert fetch_class_type(other_subject, "practical")["total_classes"] == 7
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) FROM study_plan.scheduled_classes WHERE id = %s", (class_id,))
            assert cursor.fetchone()[0] == 0
