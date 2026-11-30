
"""
Інтеграційні тести навчальних сесій Study Plan Service.

Перевірка PostgreSQL, успадкованого контексту,
часових інтервалів, фільтрації та цілісності даних.
"""

from datetime import datetime
from uuid import UUID

import pytest

from psycopg.errors import ForeignKeyViolation
from psycopg.rows import dict_row

from database import get_connection
from services import sessions as service


# ==========================================================
# 1. ДОПОМІЖНІ ФУНКЦІЇ
# ==========================================================

def post_resource(client, path, data):

    response = client.post(path, json=data)

    assert response.status_code == 201, response.text

    return response.json()


def session_data(**fields):

    return {
        "session_type": "defense_preparation",
        "title": "Підготовка до захисту",
        "start_at": "2026-12-15T18:00:00+02:00",
        "end_at": "2026-12-15T19:30:00+02:00",
        **fields
    }


def create_session(client, **fields):

    return post_resource(
        client,
        "/sessions",
        session_data(**fields)
    )


def fetch_one(query, parameters=()):

    with get_connection() as connection:

        with connection.cursor(
            row_factory=dict_row
        ) as cursor:

            cursor.execute(query, parameters)

            return cursor.fetchone()


def fetch_session(session_id):

    return fetch_one("""
        SELECT *
        FROM study_plan.study_sessions
        WHERE id = %s
    """, (UUID(session_id),))


def parse_datetime(value):

    return datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )


# ==========================================================
# 2. СПІЛЬНИЙ НАВЧАЛЬНИЙ КОНТЕКСТ
# ==========================================================

def create_context(client):

    plan = post_resource(
        client,
        "/plans",
        {
            "plan_type": "academic",
            "title": "Навчальний план"
        }
    )

    subject = post_resource(
        client,
        "/subjects",
        {"name": "Програмування"}
    )

    post_resource(
        client,
        f"/plans/{plan['id']}/subjects",
        {"subject_id": subject["id"]}
    )

    module = post_resource(
        client,
        "/modules",
        {
            "plan_id": plan["id"],
            "subject_id": subject["id"],
            "title": "Предметний модуль"
        }
    )

    task = post_resource(
        client,
        "/tasks",
        {
            "module_id": module["id"],
            "task_type": "practical_work",
            "title": "Практична робота №3"
        }
    )

    return {
        "plan_id": plan["id"],
        "subject_id": subject["id"],
        "module_id": module["id"],
        "task_id": task["id"]
    }


@pytest.fixture
def session_context(authenticated_client):

    return create_context(authenticated_client)


# ==========================================================
# 3. ПОВНИЙ ЦИКЛ CRUD
# ==========================================================

def test_session_crud(
    authenticated_client,
    test_user_id
):

    session = create_session(
        authenticated_client,
        description="Початковий опис"
    )

    session_id = session["id"]
    path = f"/sessions/{session_id}"

    assert session["user_id"] == str(test_user_id)

    assert session["direct_links"] == {
        "subject_id": None,
        "plan_id": None,
        "task_id": None
    }

    record = fetch_session(session_id)

    assert record["title"] == "Підготовка до захисту"
    assert record["description"] == "Початковий опис"

    response = authenticated_client.get(path)

    assert response.status_code == 200
    assert response.json() == session

    response = authenticated_client.patch(
        path,
        json={
            "title": "Підготовка до іспиту",
            "session_type": "exam_preparation",
            "description": None
        }
    )

    assert response.status_code == 200, response.text

    result = response.json()

    assert result["title"] == "Підготовка до іспиту"
    assert result["session_type"] == "exam_preparation"
    assert result["description"] is None
    assert result["created_at"] == session["created_at"]

    record = fetch_session(session_id)

    assert record["description"] is None
    assert record["session_type"] == "exam_preparation"

    response = authenticated_client.delete(path)

    assert response.status_code == 204
    assert response.content == b""

    assert fetch_session(session_id) is None

    assert authenticated_client.get(path).status_code == 404

    assert authenticated_client.delete(path).status_code == 404


# ==========================================================
# 4. ВАРІАНТИ НАВЧАЛЬНОГО КОНТЕКСТУ
# ==========================================================

@pytest.mark.parametrize(
    "mode",
    [
        "standalone",
        "subject",
        "plan",
        "plan_subject",
        "standalone_task",
        "direct_task",
        "module_task"
    ]
)
def test_session_context_variants(
    authenticated_client,
    session_context,
    mode
):

    ctx = session_context

    direct = {
        "subject_id": None,
        "plan_id": None,
        "task_id": None
    }

    expected_subject = None
    expected_plan = None

    if mode == "subject":

        direct["subject_id"] = ctx["subject_id"]
        expected_subject = ctx["subject_id"]

    elif mode == "plan":

        direct["plan_id"] = ctx["plan_id"]
        expected_plan = ctx["plan_id"]

    elif mode == "plan_subject":

        direct["plan_id"] = ctx["plan_id"]
        direct["subject_id"] = ctx["subject_id"]

        expected_plan = ctx["plan_id"]
        expected_subject = ctx["subject_id"]

    elif mode in ["standalone_task", "direct_task"]:

        task_data = {
            "task_type": "homework",
            "title": "Навчальне завдання"
        }

        if mode == "direct_task":

            task_data["plan_id"] = ctx["plan_id"]
            task_data["subject_id"] = ctx["subject_id"]

            expected_plan = ctx["plan_id"]
            expected_subject = ctx["subject_id"]

        task = post_resource(
            authenticated_client,
            "/tasks",
            task_data
        )

        direct["task_id"] = task["id"]

    elif mode == "module_task":

        direct["task_id"] = ctx["task_id"]

        expected_plan = ctx["plan_id"]
        expected_subject = ctx["subject_id"]

    session = create_session(
        authenticated_client,
        **direct
    )

    assert session["subject_id"] == expected_subject
    assert session["plan_id"] == expected_plan
    assert session["task_id"] == direct["task_id"]

    assert session["direct_links"] == direct

    # Перевірка фактичних записів PostgreSQL
    record = fetch_session(session["id"])

    for field, value in direct.items():

        assert record[field] == (
            UUID(value) if value is not None else None
        )

    # Узгодженість зі структурою навчального плану
    if expected_plan is not None:

        response = authenticated_client.get(
            f"/plans/{expected_plan}/structure"
        )

        assert response.status_code == 200

        item = next(
            value
            for value in response.json()["sessions"]
            if value["id"] == session["id"]
        )

        assert item["plan_id"] == expected_plan

        assert item["subject_id"] == expected_subject

        assert item["task_id"] == direct["task_id"]


# ==========================================================
# 5. НЕКОРЕКТНИЙ НАВЧАЛЬНИЙ КОНТЕКСТ
# ==========================================================

def test_invalid_session_context(
    authenticated_client,
    session_context
):

    ctx = session_context

    unassigned_subject = post_resource(
        authenticated_client,
        "/subjects",
        {"name": "Незалежна дисципліна"}
    )

    cases = [
        (
            {
                "task_id": ctx["task_id"],
                "plan_id": ctx["plan_id"]
            },
            400
        ),
        (
            {
                "task_id": ctx["task_id"],
                "subject_id": ctx["subject_id"]
            },
            400
        ),
        (
            {
                "plan_id": ctx["plan_id"],
                "subject_id": unassigned_subject["id"]
            },
            409
        )
    ]

    for fields, expected_status in cases:

        response = authenticated_client.post(
            "/sessions",
            json=session_data(**fields)
        )

        assert response.status_code == expected_status

    response = authenticated_client.get("/sessions")

    assert response.status_code == 200
    assert response.json()["total"] == 0


# ==========================================================
# 6. ЧАСОВІ ПОЯСИ ТА ІНТЕРВАЛИ
# ==========================================================

def test_timezone_normalization(authenticated_client):

    session = create_session(
        authenticated_client,
        start_at="2026-12-15T18:00:00+02:00",
        end_at="2026-12-15T19:30:00+02:00"
    )

    expected_start = parse_datetime(
        "2026-12-15T16:00:00Z"
    )

    expected_end = parse_datetime(
        "2026-12-15T17:30:00Z"
    )

    assert parse_datetime(
        session["start_at"]
    ) == expected_start

    assert parse_datetime(
        session["end_at"]
    ) == expected_end

    record = fetch_session(session["id"])

    assert record["start_at"] == expected_start
    assert record["end_at"] == expected_end

    assert (
        record["end_at"] - record["start_at"]
    ).total_seconds() == 5400


@pytest.mark.parametrize(
    "start_at,end_at,expected_status",
    [
        (
            "2026-12-15T18:00:00Z",
            "2026-12-15T17:00:00Z",
            400
        ),
        (
            "2026-12-15T18:00:00Z",
            "2026-12-15T18:00:00Z",
            400
        ),
        (
            "2026-12-15T18:00:00+02:00",
            "2026-12-15T16:00:00Z",
            400
        ),
        (
            "2026-12-15T18:00:00",
            "2026-12-15T19:30:00Z",
            422
        )
    ]
)
def test_invalid_time_interval(
    authenticated_client,
    start_at,
    end_at,
    expected_status
):

    response = authenticated_client.post(
        "/sessions",
        json=session_data(
            start_at=start_at,
            end_at=end_at
        )
    )

    assert response.status_code == expected_status

    response = authenticated_client.get("/sessions")

    assert response.status_code == 200
    assert response.json()["total"] == 0


def test_partial_time_update(authenticated_client):

    session = create_session(authenticated_client)

    path = f"/sessions/{session['id']}"

    response = authenticated_client.patch(
        path,
        json={"start_at": session["end_at"]}
    )

    assert response.status_code == 400

    assert authenticated_client.get(
        path
    ).json() == session

    response = authenticated_client.patch(
        path,
        json={
            "start_at": "2026-12-15T18:30:00+02:00"
        }
    )

    assert response.status_code == 200

    result = response.json()

    assert parse_datetime(
        result["start_at"]
    ) == parse_datetime(
        "2026-12-15T16:30:00Z"
    )

    assert result["end_at"] == session["end_at"]


def test_session_across_midnight(authenticated_client):

    session = create_session(
        authenticated_client,
        start_at="2026-12-15T23:30:00+02:00",
        end_at="2026-12-16T00:30:00+02:00"
    )

    record = fetch_session(session["id"])

    assert (
        record["end_at"] - record["start_at"]
    ).total_seconds() == 3600


# ==========================================================
# 7. ЧАСОВІ МЕЖІ ТА ПАГІНАЦІЯ
# ==========================================================

def test_session_time_overlap_filters(
    authenticated_client
):

    intervals = [
        ("09:00", "10:00"),
        ("09:30", "10:30"),
        ("10:30", "11:30"),
        ("11:30", "12:30"),
        ("12:00", "13:00")
    ]

    sessions = []

    for start, end in intervals:

        session = create_session(
            authenticated_client,
            start_at=f"2026-12-15T{start}:00Z",
            end_at=f"2026-12-15T{end}:00Z"
        )

        sessions.append(session)

    params = {
        "date_from": "2026-12-15T10:00:00Z",
        "date_to": "2026-12-15T12:00:00Z"
    }

    response = authenticated_client.get(
        "/sessions",
        params=params
    )

    assert response.status_code == 200

    result = response.json()

    assert result["total"] == 3

    assert [
        item["id"]
        for item in result["items"]
    ] == [
        sessions[1]["id"],
        sessions[2]["id"],
        sessions[3]["id"]
    ]

    response = authenticated_client.get(
        "/sessions",
        params={
            **params,
            "limit": 1,
            "offset": 1
        }
    )

    assert response.status_code == 200

    assert response.json()["total"] == 3

    assert response.json()["items"][0]["id"] == (
        sessions[2]["id"]
    )

    # Одностороння нижня межа
    response = authenticated_client.get(
        "/sessions",
        params={"date_from": params["date_from"]}
    )

    assert response.status_code == 200
    assert response.json()["total"] == 4

    # Одностороння верхня межа
    response = authenticated_client.get(
        "/sessions",
        params={"date_to": params["date_to"]}
    )

    assert response.status_code == 200
    assert response.json()["total"] == 4

    # Однакові межі утворюють некоректний інтервал
    response = authenticated_client.get(
        "/sessions",
        params={
            "date_from": params["date_from"],
            "date_to": params["date_from"]
        }
    )

    assert response.status_code == 400


# ==========================================================
# 8. ПОШУК ТА ФІЛЬТРАЦІЯ ЗА КОНТЕКСТОМ
# ==========================================================

def test_session_context_filters(
    authenticated_client,
    session_context
):

    ctx = session_context

    first = create_session(
        authenticated_client,
        title="Python Theory",
        task_id=ctx["task_id"],
        start_at="2026-12-15T08:00:00Z",
        end_at="2026-12-15T09:00:00Z"
    )

    second = create_session(
        authenticated_client,
        title="Практична підготовка",
        description="Python Practice",
        task_id=ctx["task_id"],
        start_at="2026-12-15T10:00:00Z",
        end_at="2026-12-15T11:00:00Z"
    )

    direct_session = create_session(
        authenticated_client,
        title="Python Direct",
        plan_id=ctx["plan_id"],
        subject_id=ctx["subject_id"]
    )

    create_session(
        authenticated_client,
        title="Python Reading",
        task_id=ctx["task_id"],
        session_type="reading"
    )

    create_session(
        authenticated_client,
        title="Python Standalone"
    )

    params = {
        "plan_id": ctx["plan_id"],
        "subject_id": ctx["subject_id"],
        "task_id": ctx["task_id"],
        "module_id": ctx["module_id"],
        "session_type": "defense_preparation",
        "search": "pYtHoN"
    }

    response = authenticated_client.get(
        "/sessions",
        params=params
    )

    assert response.status_code == 200

    result = response.json()

    assert result["total"] == 2

    assert [
        item["id"]
        for item in result["items"]
    ] == [
        first["id"],
        second["id"]
    ]

    # Фільтрація за планом враховує
    # прямі та успадковані зв'язки
    response = authenticated_client.get(
        "/sessions",
        params={
            "plan_id": ctx["plan_id"]
        }
    )

    assert response.status_code == 200
    assert response.json()["total"] == 4

    assert direct_session["id"] in [
        item["id"]
        for item in response.json()["items"]
    ]

    response = authenticated_client.get(
        "/sessions",
        params={
            "module_id": ctx["module_id"]
        }
    )

    assert response.status_code == 200
    assert response.json()["total"] == 3


# ==========================================================
# 9. ЗМІНА НАВЧАЛЬНОГО КОНТЕКСТУ
# ==========================================================

def test_session_context_update(
    authenticated_client,
    session_context
):

    ctx = session_context

    session = create_session(
        authenticated_client,
        plan_id=ctx["plan_id"],
        subject_id=ctx["subject_id"]
    )

    path = f"/sessions/{session['id']}"

    # Не можна додати завдання, не очистивши прямі зв'язки
    response = authenticated_client.patch(
        path,
        json={"task_id": ctx["task_id"]}
    )

    assert response.status_code == 400

    assert authenticated_client.get(
        path
    ).json() == session

    # Перенесення сесії до завдання
    response = authenticated_client.patch(
        path,
        json={
            "plan_id": None,
            "subject_id": None,
            "task_id": ctx["task_id"]
        }
    )

    assert response.status_code == 200

    result = response.json()

    assert result["direct_links"] == {
        "plan_id": None,
        "subject_id": None,
        "task_id": ctx["task_id"]
    }

    assert result["plan_id"] == ctx["plan_id"]
    assert result["subject_id"] == ctx["subject_id"]

    # Повернення до прямого навчального контексту
    response = authenticated_client.patch(
        path,
        json={
            "task_id": None,
            "plan_id": ctx["plan_id"],
            "subject_id": ctx["subject_id"]
        }
    )

    assert response.status_code == 200

    assert response.json()["direct_links"] == {
        "task_id": None,
        "plan_id": ctx["plan_id"],
        "subject_id": ctx["subject_id"]
    }

    # Перетворення на самостійну сесію
    response = authenticated_client.patch(
        path,
        json={
            "plan_id": None,
            "subject_id": None
        }
    )

    assert response.status_code == 200

    result = response.json()

    assert result["plan_id"] is None
    assert result["subject_id"] is None
    assert result["task_id"] is None


# ==========================================================
# 10. НЕЗАЛЕЖНІСТЬ ЧАСОВИХ ІНТЕРВАЛІВ
# ==========================================================

def test_overlapping_sessions_allowed(
    authenticated_client
):

    first = create_session(authenticated_client)

    second = create_session(authenticated_client)

    assert first["id"] != second["id"]

    assert first["start_at"] == second["start_at"]

    assert first["end_at"] == second["end_at"]


# ==========================================================
# 11. ІЗОЛЯЦІЯ КОРИСТУВАЧІВ
# ==========================================================

def test_session_owner_isolation(
    client_factory,
    test_user_id,
    other_user_id
):

    first = client_factory(test_user_id)
    second = client_factory(other_user_id)

    ctx = create_context(first)

    session = create_session(
        first,
        task_id=ctx["task_id"]
    )

    path = f"/sessions/{session['id']}"

    assert second.get(path).status_code == 404

    assert second.patch(
        path,
        json={"title": "Стороння зміна"}
    ).status_code == 404

    assert second.delete(path).status_code == 404

    assert second.get(
        "/sessions"
    ).json()["total"] == 0

    for field in [
        "plan_id",
        "subject_id",
        "task_id"
    ]:

        response = second.post(
            "/sessions",
            json=session_data(
                **{field: ctx[field]}
            )
        )

        assert response.status_code == 404

    for field in [
        "plan_id",
        "subject_id",
        "task_id",
        "module_id"
    ]:

        response = second.get(
            "/sessions",
            params={field: ctx[field]}
        )

        assert response.status_code == 404

    # Заборона прив'язування власної сесії
    # до чужого завдання
    own_session = create_session(second)

    response = second.patch(
        f"/sessions/{own_session['id']}",
        json={"task_id": ctx["task_id"]}
    )

    assert response.status_code == 404

    assert first.get(path).json() == session


# ==========================================================
# 12. БЕЗПЕЧНЕ ВИДАЛЕННЯ СЕСІЇ
# ==========================================================

def test_delete_session_preserves_resources(
    authenticated_client,
    session_context
):

    ctx = session_context

    session = create_session(
        authenticated_client,
        task_id=ctx["task_id"]
    )

    task_before = authenticated_client.get(
        f"/tasks/{ctx['task_id']}"
    ).json()

    response = authenticated_client.delete(
        f"/sessions/{session['id']}"
    )

    assert response.status_code == 204

    assert fetch_session(session["id"]) is None

    # Завдання повинно залишитися незмінним
    response = authenticated_client.get(
        f"/tasks/{ctx['task_id']}"
    )

    assert response.status_code == 200
    assert response.json() == task_before

    assert authenticated_client.get(
        f"/modules/{ctx['module_id']}"
    ).status_code == 200

    assert authenticated_client.get(
        f"/subjects/{ctx['subject_id']}"
    ).status_code == 200

    response = authenticated_client.get(
        f"/plans/{ctx['plan_id']}/structure"
    )

    assert response.status_code == 200

    structure = response.json()

    assert structure["sessions"] == []

    assert any(
        item["id"] == ctx["task_id"]
        for item in structure["tasks"]
    )


# ==========================================================
# 13. ВЗАЄМОДІЯ З КОМПОНЕНТОМ TASKS
# ==========================================================

def test_task_delete_preserves_session(
    authenticated_client,
    session_context
):

    ctx = session_context

    session = create_session(
        authenticated_client,
        task_id=ctx["task_id"]
    )

    response = authenticated_client.delete(
        f"/tasks/{ctx['task_id']}"
    )

    assert response.status_code == 204

    response = authenticated_client.get(
        f"/sessions/{session['id']}"
    )

    assert response.status_code == 200

    result = response.json()

    assert result["task_id"] is None

    assert result["plan_id"] == ctx["plan_id"]

    assert result["subject_id"] == ctx["subject_id"]

    assert result["direct_links"] == {
        "task_id": None,
        "plan_id": ctx["plan_id"],
        "subject_id": ctx["subject_id"]
    }

    assert result["title"] == session["title"]

    assert result["start_at"] == session["start_at"]

    assert result["end_at"] == session["end_at"]


def test_module_delete_preserves_session_context(
    authenticated_client,
    session_context
):

    ctx = session_context

    session = create_session(
        authenticated_client,
        task_id=ctx["task_id"]
    )

    response = authenticated_client.delete(
        f"/modules/{ctx['module_id']}"
    )

    assert response.status_code == 204

    response = authenticated_client.get(
        f"/sessions/{session['id']}"
    )

    assert response.status_code == 200

    result = response.json()

    assert result["task_id"] == ctx["task_id"]

    assert result["plan_id"] == ctx["plan_id"]

    assert result["subject_id"] == ctx["subject_id"]

    assert result["direct_links"] == session["direct_links"]

    assert result["start_at"] == session["start_at"]

    assert result["end_at"] == session["end_at"]


# ==========================================================
# 14. АТОМАРНІСТЬ ОНОВЛЕННЯ
# ==========================================================

def test_session_update_rollback(
    authenticated_client,
    monkeypatch
):

    session = create_session(authenticated_client)

    before = fetch_session(session["id"])

    original_update = service.repository.update_session

    def fail_after_update(*args, **kwargs):

        # Спочатку виконуємо реальну SQL-операцію
        original_update(*args, **kwargs)

        # Імітуємо конфлікт до завершення транзакції
        raise ForeignKeyViolation(
            "Test update conflict"
        )

    monkeypatch.setattr(
        service.repository,
        "update_session",
        fail_after_update
    )

    response = authenticated_client.patch(
        f"/sessions/{session['id']}",
        json={
            "title": "Зміна, яку потрібно відкочувати"
        }
    )

    assert response.status_code == 409

    after = fetch_session(session["id"])

    assert after == before


# ==========================================================
# 15. АТОМАРНІСТЬ ВИДАЛЕННЯ
# ==========================================================

def test_session_delete_rollback(
    authenticated_client,
    monkeypatch
):

    session = create_session(authenticated_client)

    before = fetch_session(session["id"])

    original_delete = service.repository.delete_session

    def fail_after_delete(*args, **kwargs):

        deleted = original_delete(*args, **kwargs)

        assert deleted is True

        raise ForeignKeyViolation(
            "Test deletion conflict"
        )

    monkeypatch.setattr(
        service.repository,
        "delete_session",
        fail_after_delete
    )

    response = authenticated_client.delete(
        f"/sessions/{session['id']}"
    )

    assert response.status_code == 409

    assert fetch_session(session["id"]) == before

    response = authenticated_client.get(
        f"/sessions/{session['id']}"
    )

    assert response.status_code == 200
