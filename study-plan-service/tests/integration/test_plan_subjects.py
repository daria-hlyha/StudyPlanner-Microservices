
"""
Інтеграційні тести зв'язків навчальних планів
із дисциплінами Study Plan Service.

Перевірка реальних SQL-операцій, зв'язків M:N,
ізоляції користувачів та цілісності ресурсів.
"""

from uuid import UUID

import pytest

from database import get_connection


# ==========================================================
# 1. ДОПОМІЖНІ ФУНКЦІЇ
# ==========================================================

def create_plan(client, title="Навчальний план"):

    response = client.post(
        "/plans",
        json={
            "plan_type": "academic",
            "title": title
        }
    )

    assert response.status_code == 201, response.text

    return response.json()["id"]


def create_subject(client, name="Програмування"):

    response = client.post(
        "/subjects",
        json={
            "name": name
        }
    )

    assert response.status_code == 201, response.text

    return response.json()["id"]


def add_subject(client, plan_id, subject_id):

    response = client.post(
        f"/plans/{plan_id}/subjects",
        json={
            "subject_id": subject_id
        }
    )

    assert response.status_code == 201, response.text

    return response.json()


def link_exists(plan_id, subject_id):

    with get_connection() as connection:

        with connection.cursor() as cursor:

            cursor.execute("""
                SELECT EXISTS (

                    SELECT 1

                    FROM study_plan.study_plan_subjects

                    WHERE plan_id = %s
                      AND subject_id = %s

                )
            """, (
                UUID(plan_id),
                UUID(subject_id)
            ))

            return cursor.fetchone()[0]


# ==========================================================
# 2. СПІЛЬНІ ТЕСТОВІ ДАНІ
# ==========================================================

@pytest.fixture
def assigned_subject(authenticated_client):

    plan_id = create_plan(authenticated_client)

    subject_id = create_subject(authenticated_client)

    add_subject(
        authenticated_client,
        plan_id,
        subject_id
    )

    return plan_id, subject_id


# ==========================================================
# 3. СТВОРЕННЯ ТА ВИДАЛЕННЯ ЗВ'ЯЗКУ
# ==========================================================

def test_plan_subject_lifecycle(
    authenticated_client
):

    plan_id = create_plan(authenticated_client)

    subject_id = create_subject(authenticated_client)

    path = f"/plans/{plan_id}/subjects"

    # Початковий порожній список
    response = authenticated_client.get(path)

    assert response.status_code == 200

    assert response.json() == {
        "items": [],
        "total": 0,
        "limit": 50,
        "offset": 0
    }

    # Створення зв'язку
    subject = add_subject(
        authenticated_client,
        plan_id,
        subject_id
    )

    assert subject["id"] == subject_id

    assert subject["name"] == "Програмування"

    assert link_exists(plan_id, subject_id)

    # Отримання списку
    response = authenticated_client.get(path)

    assert response.status_code == 200
    assert response.json()["total"] == 1

    assert response.json()["items"] == [subject]

    # Перевірка структури навчального плану
    response = authenticated_client.get(
        f"/plans/{plan_id}/structure"
    )

    assert response.status_code == 200

    assert response.json()["subjects"] == [subject]

    # Видалення зв'язку
    response = authenticated_client.delete(
        f"{path}/{subject_id}"
    )

    assert response.status_code == 204
    assert response.content == b""

    assert not link_exists(plan_id, subject_id)

    # План і дисципліна залишаються
    assert authenticated_client.get(
        f"/plans/{plan_id}"
    ).status_code == 200

    assert authenticated_client.get(
        f"/subjects/{subject_id}"
    ).status_code == 200

    # Повторне видалення
    response = authenticated_client.delete(
        f"{path}/{subject_id}"
    )

    assert response.status_code == 404

    # Структура плану більше не містить дисципліну
    response = authenticated_client.get(
        f"/plans/{plan_id}/structure"
    )

    assert response.status_code == 200
    assert response.json()["subjects"] == []


# ==========================================================
# 4. ЗАХИСТ ВІД ДУБЛЮВАННЯ
# ==========================================================

def test_duplicate_plan_subject(
    authenticated_client,
    assigned_subject
):

    plan_id, subject_id = assigned_subject

    path = f"/plans/{plan_id}/subjects"

    response = authenticated_client.post(
        path,
        json={
            "subject_id": subject_id
        }
    )

    assert response.status_code == 409

    assert response.json() == {
        "detail":
            "Subject is already assigned "
            "to this study plan"
    }

    response = authenticated_client.get(path)

    assert response.status_code == 200
    assert response.json()["total"] == 1


# ==========================================================
# 5. ЗВ'ЯЗОК БАГАТО ДО БАГАТЬОХ
# ==========================================================

def test_many_to_many_relationship(
    authenticated_client
):

    first_plan = create_plan(
        authenticated_client,
        "Перший план"
    )

    second_plan = create_plan(
        authenticated_client,
        "Другий план"
    )

    first_subject = create_subject(
        authenticated_client,
        "Програмування"
    )

    second_subject = create_subject(
        authenticated_client,
        "Бази даних"
    )

    add_subject(
        authenticated_client,
        first_plan,
        first_subject
    )

    add_subject(
        authenticated_client,
        first_plan,
        second_subject
    )

    add_subject(
        authenticated_client,
        second_plan,
        first_subject
    )

    assert link_exists(first_plan, first_subject)
    assert link_exists(first_plan, second_subject)
    assert link_exists(second_plan, first_subject)

    # Видалення лише одного зв'язку
    response = authenticated_client.delete(
        f"/plans/{first_plan}/subjects/{first_subject}"
    )

    assert response.status_code == 204

    assert not link_exists(first_plan, first_subject)

    # Інші зв'язки зберігаються
    assert link_exists(first_plan, second_subject)
    assert link_exists(second_plan, first_subject)


# ==========================================================
# 6. СОРТУВАННЯ ТА ПАГІНАЦІЯ
# ==========================================================

def test_plan_subject_pagination(
    authenticated_client
):

    plan_id = create_plan(authenticated_client)

    subjects = {}

    # Створення записів у невідсортованому порядку
    for name in ["Python C", "Python A", "Python B"]:

        subject_id = create_subject(
            authenticated_client,
            name
        )

        add_subject(
            authenticated_client,
            plan_id,
            subject_id
        )

        subjects[name] = subject_id

    path = f"/plans/{plan_id}/subjects"

    for offset, name in enumerate([
        "Python A",
        "Python B",
        "Python C"
    ]):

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

        assert result["items"][0]["id"] == (
            subjects[name]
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

def test_plan_subject_owner_isolation(
    client_factory,
    test_user_id,
    other_user_id
):

    first_client = client_factory(test_user_id)

    second_client = client_factory(other_user_id)

    first_plan = create_plan(
        first_client,
        "План A"
    )

    second_plan = create_plan(
        second_client,
        "План B"
    )

    first_subject = create_subject(
        first_client,
        "Дисципліна A"
    )

    second_subject = create_subject(
        second_client,
        "Дисципліна B"
    )

    add_subject(
        first_client,
        first_plan,
        first_subject
    )

    add_subject(
        second_client,
        second_plan,
        second_subject
    )

    # Заборона перегляду чужого плану
    response = second_client.get(
        f"/plans/{first_plan}/subjects"
    )

    assert response.status_code == 404

    # Заборона додавання чужої дисципліни
    response = first_client.post(
        f"/plans/{first_plan}/subjects",
        json={
            "subject_id": second_subject
        }
    )

    assert response.status_code == 404

    # Заборона додавання власної дисципліни до чужого плану
    response = first_client.post(
        f"/plans/{second_plan}/subjects",
        json={
            "subject_id": first_subject
        }
    )

    assert response.status_code == 404

    # Заборона видалення чужого зв'язку
    response = second_client.delete(
        f"/plans/{first_plan}/subjects/{first_subject}"
    )

    assert response.status_code == 404

    # Перевірка фактичного стану БД
    assert link_exists(first_plan, first_subject)

    assert link_exists(second_plan, second_subject)

    assert not link_exists(first_plan, second_subject)

    assert not link_exists(second_plan, first_subject)


# ==========================================================
# 8. ВІДСУТНІ РЕСУРСИ
# ==========================================================

def test_missing_resources(authenticated_client):

    plan_id = create_plan(authenticated_client)

    subject_id = create_subject(authenticated_client)

    missing_id = (
        "99999999-9999-4999-8999-999999999999"
    )

    response = authenticated_client.get(
        f"/plans/{missing_id}/subjects"
    )

    assert response.status_code == 404

    response = authenticated_client.post(
        f"/plans/{missing_id}/subjects",
        json={
            "subject_id": subject_id
        }
    )

    assert response.status_code == 404

    response = authenticated_client.post(
        f"/plans/{plan_id}/subjects",
        json={
            "subject_id": missing_id
        }
    )

    assert response.status_code == 404

    # Дисципліна існує, але не додана до плану
    response = authenticated_client.delete(
        f"/plans/{plan_id}/subjects/{subject_id}"
    )

    assert response.status_code == 404


# ==========================================================
# 9. ПІДГОТОВКА ЗАЛЕЖНИХ РЕСУРСІВ
# ==========================================================

def insert_dependency(
    cursor,
    dependency,
    user_id,
    plan_id,
    subject_id
):
    """Створення залежного ресурсу для перевірки HTTP 409."""

    if dependency == "module":

        cursor.execute("""
            INSERT INTO study_plan.study_modules (
                plan_id,
                subject_id,
                title,
                position
            )
            VALUES (%s, %s, %s, %s)
        """, (
            plan_id,
            subject_id,
            "Предметний модуль",
            1
        ))

    elif dependency == "direct_task":

        cursor.execute("""
            INSERT INTO study_plan.study_tasks (
                user_id,
                plan_id,
                subject_id,
                task_type,
                title
            )
            VALUES (%s, %s, %s, %s, %s)
        """, (
            user_id,
            plan_id,
            subject_id,
            "practical_work",
            "Практична робота"
        ))

    elif dependency == "general_module_task":

        # Загальний модуль не має власної дисципліни
        cursor.execute("""
            INSERT INTO study_plan.study_modules (
                plan_id,
                title,
                position
            )
            VALUES (%s, %s, %s)
            RETURNING id
        """, (
            plan_id,
            "Загальний модуль",
            1
        ))

        module_id = cursor.fetchone()[0]

        # Дисципліна визначається самим завданням
        cursor.execute("""
            INSERT INTO study_plan.study_tasks (
                user_id,
                module_id,
                subject_id,
                task_type,
                title
            )
            VALUES (%s, %s, %s, %s, %s)
        """, (
            user_id,
            module_id,
            subject_id,
            "homework",
            "Предметне завдання загального модуля"
        ))

    elif dependency == "direct_session":

        cursor.execute("""
            INSERT INTO study_plan.study_sessions (
                user_id,
                plan_id,
                subject_id,
                session_type,
                title,
                start_at,
                end_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (
            user_id,
            plan_id,
            subject_id,
            "self_study",
            "Самостійна підготовка",
            "2026-12-01T10:00:00Z",
            "2026-12-01T11:00:00Z"
        ))

    elif dependency == "direct_event":

        cursor.execute("""
            INSERT INTO study_plan.important_events (
                user_id,
                plan_id,
                subject_id,
                event_type,
                title,
                event_date
            )
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (
            user_id,
            plan_id,
            subject_id,
            "deadline",
            "Термін здачі роботи",
            "2026-12-15"
        ))

    elif dependency in (
        "class_event",
        "task_class_event"
    ):

        # Заняття належить дисципліні
        cursor.execute("""
            INSERT INTO study_plan.subject_class_types (
                subject_id,
                class_type
            )
            VALUES (%s, %s)
        """, (
            subject_id,
            "practical"
        ))

        cursor.execute("""
            INSERT INTO study_plan.scheduled_classes (
                subject_id,
                class_type,
                start_at,
                end_at
            )
            VALUES (%s, %s, %s, %s)
            RETURNING id
        """, (
            subject_id,
            "practical",
            "2026-12-16T10:00:00Z",
            "2026-12-16T11:30:00Z"
        ))

        class_id = cursor.fetchone()[0]

        if dependency == "class_event":

            # План визначається подією,
            # дисципліна успадковується від заняття
            cursor.execute("""
                INSERT INTO study_plan.important_events (
                    user_id,
                    plan_id,
                    class_id,
                    event_type,
                    title
                )
                VALUES (%s, %s, %s, %s, %s)
            """, (
                user_id,
                plan_id,
                class_id,
                "defense",
                "Захист роботи"
            ))

        else:

            # Завдання має план, але не має дисципліни
            cursor.execute("""
                INSERT INTO study_plan.study_tasks (
                    user_id,
                    plan_id,
                    task_type,
                    title
                )
                VALUES (%s, %s, %s, %s)
                RETURNING id
            """, (
                user_id,
                plan_id,
                "practical_work",
                "Загальне завдання"
            ))

            task_id = cursor.fetchone()[0]

            # Подія успадковує план від завдання,
            # а дисципліну від навчального заняття
            cursor.execute("""
                INSERT INTO study_plan.important_events (
                    user_id,
                    task_id,
                    class_id,
                    event_type,
                    title
                )
                VALUES (%s, %s, %s, %s, %s)
            """, (
                user_id,
                task_id,
                class_id,
                "defense",
                "Захист загального завдання"
            ))

    else:

        raise ValueError(
            f"Unknown dependency: {dependency}"
        )


# ==========================================================
# 10. ЗАХИСТ ЗАЛЕЖНИХ РЕСУРСІВ
# ==========================================================

@pytest.mark.parametrize(
    "dependency",
    [
        "module",
        "direct_task",
        "general_module_task",
        "direct_session",
        "direct_event",
        "class_event",
        "task_class_event"
    ]
)
def test_remove_subject_with_dependencies(
    authenticated_client,
    assigned_subject,
    test_user_id,
    dependency
):

    plan_id, subject_id = assigned_subject

    # Створення фактичної залежності в PostgreSQL
    with get_connection() as connection:

        with connection.cursor() as cursor:

            insert_dependency(
                cursor,
                dependency,
                test_user_id,
                UUID(plan_id),
                UUID(subject_id)
            )

    structure_path = (
        f"/plans/{plan_id}/structure"
    )

    response = authenticated_client.get(
        structure_path
    )

    assert response.status_code == 200

    before = response.json()

    # Спроба видалення зв'язку із залежностями
    response = authenticated_client.delete(
        f"/plans/{plan_id}/subjects/{subject_id}"
    )

    assert response.status_code == 409

    assert response.json() == {
        "detail":
            "Subject cannot be removed "
            "because it has related "
            "resources in this study plan"
    }

    # Зв'язок повинен залишитися
    assert link_exists(plan_id, subject_id)

    # Структура плану не повинна змінитися
    response = authenticated_client.get(
        structure_path
    )

    assert response.status_code == 200

    assert response.json() == before


# ==========================================================
# 11. НЕЗАЛЕЖНІ НАВЧАЛЬНІ РЕСУРСИ
# ==========================================================

def test_unrelated_resources_do_not_block_removal(
    authenticated_client,
    assigned_subject,
    test_user_id
):

    plan_id, subject_id = assigned_subject

    another_plan_id = create_plan(
        authenticated_client,
        "Інший навчальний план"
    )

    add_subject(
        authenticated_client,
        another_plan_id,
        subject_id
    )

    with get_connection() as connection:

        with connection.cursor() as cursor:

            # Завдання дисципліни в іншому плані
            cursor.execute("""
                INSERT INTO study_plan.study_tasks (
                    user_id,
                    plan_id,
                    subject_id,
                    task_type,
                    title
                )
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id
            """, (
                test_user_id,
                UUID(another_plan_id),
                UUID(subject_id),
                "homework",
                "Завдання іншого плану"
            ))

            task_id = cursor.fetchone()[0]

            # Самостійне заняття дисципліни
            cursor.execute("""
                INSERT INTO study_plan.subject_class_types (
                    subject_id,
                    class_type
                )
                VALUES (%s, %s)
            """, (
                UUID(subject_id),
                "lecture"
            ))

            cursor.execute("""
                INSERT INTO study_plan.scheduled_classes (
                    subject_id,
                    class_type,
                    start_at,
                    end_at
                )
                VALUES (%s, %s, %s, %s)
                RETURNING id
            """, (
                UUID(subject_id),
                "lecture",
                "2026-12-01T10:00:00Z",
                "2026-12-01T11:30:00Z"
            ))

            class_id = cursor.fetchone()[0]

    # Ресурси іншого плану не повинні блокувати
    # видалення зв'язку з поточним планом
    response = authenticated_client.delete(
        f"/plans/{plan_id}/subjects/{subject_id}"
    )

    assert response.status_code == 204

    assert not link_exists(plan_id, subject_id)

    assert link_exists(another_plan_id, subject_id)

    # Перевірка збереження незалежних ресурсів
    with get_connection() as connection:

        with connection.cursor() as cursor:

            cursor.execute("""
                SELECT id
                FROM study_plan.study_tasks
                WHERE id = %s
            """, (task_id,))

            assert cursor.fetchone()[0] == task_id

            cursor.execute("""
                SELECT id
                FROM study_plan.scheduled_classes
                WHERE id = %s
            """, (class_id,))

            assert cursor.fetchone()[0] == class_id
