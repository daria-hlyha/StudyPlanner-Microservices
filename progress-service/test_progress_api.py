import json
import sys
import urllib.error
import urllib.request
from datetime import date, timedelta
from time import time
from uuid import uuid4

from rabbitmq import get_rabbitmq_connection
from test_tokens import logout, make_token, register_and_login


# Автоматизоване тестування REST API Progress Service.
# Запуск: docker compose exec progress-service python test_progress_api.py
BASE_URL = "http://localhost:8000"

# Справжні тестові користувачі та токени отримуються з Auth Service у setup()
USER_A = USER_B = TOKEN_A = TOKEN_B = None
DEFAULT = object()

PLAN = str(uuid4())
MODULE_1 = str(uuid4())
MODULE_2 = str(uuid4())
TASKS = [str(uuid4()) for _ in range(10)]
STANDALONE_TASK = str(uuid4())

passed = 0


def request(method, path, body=None, token=DEFAULT, raw_auth=None):
    if token is DEFAULT:
        token = TOKEN_A
    headers = {"Content-Type": "application/json"}
    if raw_auth is not None:
        headers["Authorization"] = raw_auth
    elif token is not None:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE_URL + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            raw = response.read()
            return response.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as error:
        raw = error.read()
        return error.code, (json.loads(raw) if raw else None)


def check(name, condition):
    global passed
    print(("OK    " if condition else "FAIL  ") + name)
    if not condition:
        raise AssertionError(name)
    passed += 1


def setup():
    global USER_A, USER_B, TOKEN_A, TOKEN_B
    USER_A, TOKEN_A = register_and_login("progress_test_a")
    USER_B, TOKEN_B = register_and_login("progress_test_b")
    print(f"Тестові користувачі Auth Service: A={USER_A}, B={USER_B}")


def cleanup():
    for token in (TOKEN_A, TOKEN_B):
        if token is None:
            continue
        _, tasks = request("GET", "/tasks?limit=100", token=token)
        for task in tasks or []:
            request("DELETE", f"/tasks/{task['task_id']}", token=token)
        _, goals = request("GET", "/goals", token=token)
        for goal in goals or []:
            request("DELETE", f"/goals/{goal['goal_id']}", token=token)


def test_authentication():
    path = "/tasks"
    now = int(time())
    cases = [
        ("без токена -> 401", dict(token=None)),
        ("неправильна схема -> 401", dict(raw_auth=f"Basic {TOKEN_A}")),
        ("некоректний формат токена -> 401", dict(token="not-a-jwt")),
        ("неправильний підпис -> 401", dict(token=make_token(USER_A, _secret="x" * 64))),
        ("недозволений алгоритм -> 401", dict(token=make_token(USER_A, _algorithm="HS512"))),
        ("прострочений токен -> 401", dict(token=make_token(USER_A, iat=now - 7200, exp=now - 3600))),
        ("неправильний видавець -> 401", dict(token=make_token(USER_A, iss="other"))),
        ("неправильна аудиторія -> 401", dict(token=make_token(USER_A, aud="other"))),
        ("тип токена не access -> 401", dict(token=make_token(USER_A, token_type="refresh"))),
        ("sub не UUID -> 401", dict(token=make_token("123"))),
        ("відсутнє поле jti -> 401", dict(token=make_token(USER_A, jti=None))),
        ("правильний підпис, але користувача немає в Auth Service -> 401",
         dict(token=make_token(str(uuid4())))),
    ]
    for name, kwargs in cases:
        code, body = request("GET", path, **kwargs)
        check(name, code == 401 and body == {"detail": "Not authenticated"})

    code, _ = request("GET", "/db-check", token=None)
    check("службовий маршрут /db-check доступний без токена", code == 200)

    code, body = request("GET", "/progress/me")
    check("справжній токен Auth Service приймається -> 200",
          code == 200 and body["user_id"] == USER_A)


def test_tasks_and_statuses():
    for i, task_id in enumerate(TASKS):
        code, body = request("POST", "/tasks", {
            "task_id": task_id,
            "plan_id": PLAN,
            "module_id": MODULE_1 if i < 4 else (MODULE_2 if i < 8 else None),
            "task_type": "practical_work",
            "task_number": i + 1,
            "title": f"Тестове завдання {i + 1}",
        })
        check(f"створення завдання {i + 1} -> 201, статус not_started",
              code == 201 and body["status"] == "not_started" and body["user_id"] == USER_A)

    code, body = request("POST", "/tasks", {"task_id": STANDALONE_TASK, "title": "Без плану"})
    check("завдання без плану і модуля -> 201", code == 201 and body["plan_id"] is None)

    code, _ = request("POST", "/tasks", {"task_id": TASKS[0], "title": "Дублікат"})
    check("повторне створення -> 409", code == 409)

    code, _ = request("POST", "/tasks", {"task_id": "123", "title": "x"})
    check("task_id не UUID -> 422", code == 422)

    code, body = request("GET", f"/progress/plans/{uuid4()}")
    check("план без завдань -> 0 %", code == 200 and body["progress_percent"] == 0)

    # 5 завершено (4 з модуля 1 і 1 з модуля 2), 1 у процесі, 1 відкладено
    for task_id in TASKS[:5]:
        code, body = request("PATCH", f"/tasks/{task_id}/status", {"status": "completed"})
        check("статус -> completed, completed_at встановлено",
              code == 200 and body["task"]["completed_at"] is not None)
    request("PATCH", f"/tasks/{TASKS[5]}/status", {"status": "in_progress"})
    code, body = request("PATCH", f"/tasks/{TASKS[6]}/status", {"status": "postponed"})
    check("статус -> postponed", code == 200 and body["task"]["status_label"] == "Відкладено")

    code, _ = request("PATCH", f"/tasks/{TASKS[7]}/status", {"status": "done"})
    check("неприпустимий статус -> 422", code == 422)

    code, _ = request("PATCH", f"/tasks/{uuid4()}/status", {"status": "completed"})
    check("неіснуюче завдання -> 404", code == 404)

    # Повторне відкриття завершеного завдання
    code, body = request("PATCH", f"/tasks/{TASKS[4]}/status", {"status": "in_progress"})
    check("повторне відкриття: completed_at очищено", code == 200
          and body["task"]["completed_at"] is None)
    request("PATCH", f"/tasks/{TASKS[4]}/status", {"status": "completed"})

    code, body = request("GET", f"/tasks/{TASKS[4]}/history")
    check("історія містить 4 записи", code == 200 and len(body) == 4)

    code, body = request("GET", "/tasks?status=completed")
    check("фільтр status=completed -> 5 завдань", code == 200 and len(body) == 5)

    code, body = request("GET", f"/tasks?module_id={MODULE_1}")
    check("фільтр module_id -> 4 завдання", code == 200 and len(body) == 4)

    code, body = request("PATCH", f"/tasks/{TASKS[9]}", {"title": "Нова назва", "module_id": MODULE_2})
    check("оновлення завдання (назва, модуль)", code == 200 and body["title"] == "Нова назва"
          and body["module_id"] == MODULE_2)


def test_progress_and_goals():
    # План: 10 завдань (з модулями і без), 5 завершено -> 50 %
    code, body = request("GET", f"/progress/plans/{PLAN}")
    check("прогрес плану = 50 % (10 завдань, без подвійного підрахунку)", code == 200
          and body["total_tasks"] == 10 and body["completed"] == 5
          and body["progress_percent"] == 50.0)

    code, body = request("GET", f"/progress/modules/{MODULE_1}")
    check("прогрес модуля 1 = 100 %", code == 200 and body["progress_percent"] == 100.0)

    code, body = request("GET", f"/progress/plans/{PLAN}/modules")
    check("прогрес за модулями плану: 2 модулі", code == 200 and len(body) == 2)

    today = date.today()
    code, goal = request("POST", "/goals", {
        "title": "Виконати 10 завдань за тиждень",
        "plan_id": PLAN,
        "target_count": 10,
        "start_date": today.isoformat(),
        "end_date": (today + timedelta(days=7)).isoformat(),
    })
    check("створення цілі -> 201, досягнення 50 %", code == 201
          and goal["achievement_percent"] == 50.0 and goal["goal_status"] == "in_progress")

    code, body = request("PATCH", f"/goals/{goal['goal_id']}", {"target_count": 5})
    check("оновлення цілі -> досягнута (100 %)", code == 200
          and body["achievement_percent"] == 100.0 and body["goal_status"] == "achieved")

    code, _ = request("POST", "/goals", {
        "title": "Помилкові дати", "target_count": 5,
        "start_date": "2026-12-31", "end_date": "2026-01-01",
    })
    check("ціль з помилковими датами -> 422", code == 422)

    code, body = request("GET", "/progress/me")
    check("загальний прогрес користувача", code == 200
          and body["overall"]["total_tasks"] == 11 and body["goals_achieved"] == 1)

    return goal["goal_id"]


def test_isolation(goal_id):
    code, _ = request("GET", f"/tasks/{TASKS[0]}", token=TOKEN_B)
    check("інший користувач не бачить чуже завдання -> 404", code == 404)

    code, _ = request("PATCH", f"/tasks/{TASKS[0]}/status", {"status": "postponed"}, token=TOKEN_B)
    check("інший користувач не змінює чужий статус -> 404", code == 404)

    code, body = request("GET", "/tasks", token=TOKEN_B)
    check("список іншого користувача порожній", code == 200 and body == [])

    code, body = request("GET", f"/progress/plans/{PLAN}", token=TOKEN_B)
    check("чужий план не впливає на прогрес -> 0 завдань", code == 200 and body["total_tasks"] == 0)

    code, _ = request("GET", f"/goals/{goal_id}", token=TOKEN_B)
    check("інший користувач не бачить чужу ціль -> 404", code == 404)


def test_event_format():
    connection = get_rabbitmq_connection()
    try:
        channel = connection.channel()
        channel.exchange_declare(exchange="studyplanner.events", exchange_type="topic", durable=True)
        queue = channel.queue_declare(queue="", exclusive=True).method.queue
        channel.queue_bind(exchange="studyplanner.events", queue=queue,
                           routing_key="progress.task.status_changed")

        request("PATCH", f"/tasks/{TASKS[7]}/status", {"status": "in_progress"})

        message = None
        for _ in range(20):
            _, _, body = channel.basic_get(queue=queue, auto_ack=True)
            if body:
                message = json.loads(body)
                break
            connection.sleep(0.25)

        check("подія progress.task.status_changed опублікована в studyplanner.events", message is not None)
        check("формат події: event_id, event_type, event_version, occurred_at, source, data",
              set(message) == {"event_id", "event_type", "event_version",
                               "occurred_at", "source", "data"}
              and message["event_type"] == "progress.task.status_changed"
              and message["source"] == "progress-service"
              and message["data"]["task_id"] == TASKS[7]
              and message["data"]["new_status"] == "in_progress")
    finally:
        connection.close()


# Відкликаний токен: після виходу користувача (logout в Auth Service)
# Progress Service має перестати приймати його токен.
def test_revoked_token():
    user_c, token_c = register_and_login("progress_test_c")
    code, _ = request("GET", "/progress/me", token=token_c)
    check("токен до виходу з облікового запису -> 200", code == 200)

    check("вихід з облікового запису в Auth Service", logout(token_c) == 200)

    code, body = request("GET", "/progress/me", token=token_c)
    check("відкликаний токен після logout -> 401",
          code == 401 and body == {"detail": "Not authenticated"})


def main():
    try:
        setup()
        test_authentication()
        test_tasks_and_statuses()
        goal_id = test_progress_and_goals()
        test_isolation(goal_id)
        test_event_format()
        test_revoked_token()
        print(f"Progress API test: PASSED ({passed} checks)")
    except (AssertionError, RuntimeError) as error:
        print("Progress API test: FAILED", error)
        sys.exit(1)
    finally:
        cleanup()


if __name__ == "__main__":
    main()
