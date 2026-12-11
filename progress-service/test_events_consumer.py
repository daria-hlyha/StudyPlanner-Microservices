import json
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

import pika

from rabbitmq import get_rabbitmq_connection
from test_tokens import auth_request, register_and_login


# Тестування міжсервісної взаємодії через RabbitMQ (ПЗ № 4).
# Тест імітує Study Plan Service: публікує події в обмінник studyplanner.events
# і перевіряє, що Progress Service їх отримав і обробив.
# Запуск: docker compose exec progress-service python test_events_consumer.py
BASE_URL = "http://localhost:8000"
EXCHANGE = "studyplanner.events"

USER_A = USER_B = TOKEN_A = TOKEN_B = None
PLAN = str(uuid4())
MODULE_1 = str(uuid4())
MODULE_2 = str(uuid4())
TASKS = [str(uuid4()) for _ in range(5)]

passed = 0


def request(method, path, body=None, token=None):
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token or TOKEN_A}"}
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


def wait_until(condition, timeout=10.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if condition():
            return True
        time.sleep(0.3)
    return False


# Публікація події у форматі Study Plan Service
def publish(event_type, data, event_id=None, raw_body=None):
    event = {
        "event_id": event_id or str(uuid4()),
        "event_type": event_type,
        "event_version": 1,
        "occurred_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "source": "study-plan-service",
        "data": data,
    }
    connection = get_rabbitmq_connection()
    try:
        channel = connection.channel()
        channel.exchange_declare(exchange=EXCHANGE, exchange_type="topic", durable=True)
        channel.basic_publish(
            exchange=EXCHANGE,
            routing_key=event_type,
            body=raw_body if raw_body is not None else json.dumps(event).encode(),
            properties=pika.BasicProperties(content_type="application/json", delivery_mode=2),
        )
    finally:
        connection.close()
    return event["event_id"]


def task_data(task_id, module_id, number, title=None):
    return {
        "task_id": task_id, "user_id": USER_A, "plan_id": PLAN, "module_id": module_id,
        "subject_id": None, "task_type": "practical_work", "task_number": number,
        "title": title or f"Завдання з події {number}",
    }


def task_exists(task_id):
    return request("GET", f"/tasks/{task_id}")[0] == 200


def task_missing(task_id):
    return request("GET", f"/tasks/{task_id}")[0] == 404


def consumer_state():
    with urllib.request.urlopen(BASE_URL + "/consumer-check", timeout=10) as response:
        return json.loads(response.read())


def test_consumer_connected():
    check("споживач підключений до RabbitMQ (/consumer-check)",
          wait_until(lambda: consumer_state()["connected"], timeout=15))


def test_task_created():
    for i, task_id in enumerate(TASKS):
        publish("study_plan.task.created", task_data(task_id, MODULE_1 if i < 3 else MODULE_2, i + 1))

    check("study_plan.task.created -> завдання з'явилися в Progress Service",
          all(wait_until(lambda t=t: task_exists(t)) for t in TASKS))

    code, body = request("GET", f"/tasks/{TASKS[0]}")
    check("нове завдання має статус not_started", code == 200 and body["status"] == "not_started")

    code, body = request("GET", f"/tasks/{TASKS[0]}/history")
    check("історія містить запис про додавання", code == 200 and len(body) == 1)


def test_duplicate_event():
    event_id = publish("study_plan.task.updated", task_data(TASKS[1], MODULE_1, 2, "Нова назва"))
    check("study_plan.task.updated -> назву оновлено",
          wait_until(lambda: request("GET", f"/tasks/{TASKS[1]}")[1]["title"] == "Нова назва"))

    # Повторна доставка того самого повідомлення не повинна змінити дані
    publish("study_plan.task.updated", task_data(TASKS[1], MODULE_1, 2, "Не має застосуватися"),
            event_id=event_id)
    wait_until(lambda: consumer_state()["duplicates"] > 0, timeout=5)
    code, body = request("GET", f"/tasks/{TASKS[1]}")
    check("повторне повідомлення (той самий event_id) не оброблено вдруге",
          code == 200 and body["title"] == "Нова назва")


def test_update_keeps_status():
    request("PATCH", f"/tasks/{TASKS[2]}/status", {"status": "completed"})
    publish("study_plan.task.updated", task_data(TASKS[2], MODULE_1, 3, "Перейменоване завдання"))
    wait_until(lambda: request("GET", f"/tasks/{TASKS[2]}")[1]["title"] == "Перейменоване завдання")
    code, body = request("GET", f"/tasks/{TASKS[2]}")
    check("оновлення завдання зберігає статус completed",
          code == 200 and body["status"] == "completed" and body["completed_at"] is not None)


def test_invalid_message():
    before = consumer_state()["rejected"]
    publish("study_plan.task.created", None, raw_body=b"not a json")
    publish("study_plan.task.created", {"task_id": "123", "user_id": USER_A, "title": "x"})
    check("некоректні повідомлення відхилено без зупинки споживача",
          wait_until(lambda: consumer_state()["rejected"] >= before + 2)
          and consumer_state()["connected"])


def test_shared_access():
    code, body = request("GET", f"/progress/plans/{PLAN}", token=TOKEN_B)
    check("без доступу інший користувач не бачить прогрес плану",
          code == 200 and body["total_tasks"] == 0)

    code, _ = auth_request("POST", "/api/v1/roles/access", {
        "resource_id": PLAN, "resource_type": "study_plan",
        "target_user_id": USER_B, "role_name": "viewer",
    }, token=TOKEN_A)
    if code == 404:
        print("SKIP  спільний доступ: маршрут ролей Auth Service ще не підключено")
        return
    check("власник надав доступ viewer через Auth Service", code in (200, 201))

    code, body = request("GET", f"/progress/plans/{PLAN}", token=TOKEN_B)
    check("viewer бачить прогрес спільного плану", code == 200 and body["total_tasks"] == 5)

    code, body = request("GET", f"/tasks?plan_id={PLAN}", token=TOKEN_B)
    check("viewer бачить статуси завдань спільного плану", code == 200 and len(body) == 5)

    code, _ = request("PATCH", f"/tasks/{TASKS[0]}/status", {"status": "completed"}, token=TOKEN_B)
    check("viewer не може змінювати статус -> 404", code == 404)


def test_deletions():
    publish("study_plan.task.deleted", {"task_id": TASKS[0], "user_id": USER_A})
    check("study_plan.task.deleted -> завдання видалено", wait_until(lambda: task_missing(TASKS[0])))

    today = date.today()
    code, goal = request("POST", "/goals", {
        "title": "Ціль модуля", "plan_id": PLAN, "module_id": MODULE_2, "target_count": 2,
        "start_date": today.isoformat(), "end_date": (today + timedelta(days=7)).isoformat(),
    })
    publish("study_plan.module.deleted", {"module_id": MODULE_2, "plan_id": PLAN, "user_id": USER_A})
    check("study_plan.module.deleted -> завдання модуля видалено",
          wait_until(lambda: task_missing(TASKS[3]) and task_missing(TASKS[4])))
    check("цілі видаленого модуля також видалено",
          code == 201 and request("GET", f"/goals/{goal['goal_id']}")[0] == 404)

    publish("study_plan.plan.deleted", {
        "plan_id": PLAN, "user_id": USER_A, "resource_id": PLAN, "resource_type": "study_plan",
    })
    check("study_plan.plan.deleted -> усі завдання плану видалено",
          wait_until(lambda: task_missing(TASKS[1]) and task_missing(TASKS[2])))


def cleanup():
    if TOKEN_A is None:
        return
    for task_id in TASKS:
        request("DELETE", f"/tasks/{task_id}")
    _, goals = request("GET", "/goals")
    for goal in goals or []:
        request("DELETE", f"/goals/{goal['goal_id']}")


def main():
    global USER_A, USER_B, TOKEN_A, TOKEN_B
    try:
        USER_A, TOKEN_A = register_and_login("events_test_a")
        USER_B, TOKEN_B = register_and_login("events_test_b")
        test_consumer_connected()
        test_task_created()
        test_duplicate_event()
        test_update_keeps_status()
        test_invalid_message()
        test_shared_access()
        test_deletions()
        print(f"RabbitMQ events test: PASSED ({passed} checks)")
    except (AssertionError, RuntimeError) as error:
        print("RabbitMQ events test: FAILED", error)
        sys.exit(1)
    finally:
        cleanup()


if __name__ == "__main__":
    main()
