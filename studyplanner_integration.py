"""Local StudyPlanner HTTP integration smoke test. Python standard library only."""
import json
import secrets
import sys
import subprocess
import time
from datetime import date, timedelta
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from http.client import RemoteDisconnected

A, S, P = ("http://127.0.0.1:" + str(p) for p in (8000, 8001, 8002))
passed = 0
run = secrets.token_hex(6)
password = secrets.token_urlsafe(24)


def check(label, condition):
    global passed
    if not condition:
        raise RuntimeError(label)
    passed += 1
    print(f"PASS {passed:02d} | {label}", flush=True)


def call(method, base, path, expected, token=None, body=None, label=None):
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    if body is not None:
        headers["Content-Type"] = "application/json"
    req = Request(base + path, data=None if body is None else json.dumps(body).encode(),
                  headers=headers, method=method)
    try:
        with urlopen(req, timeout=20) as resp:
            status, raw = resp.status, resp.read()
    except HTTPError as exc:
        status, raw = exc.code, exc.read()
    except URLError as exc:
        raise RuntimeError(f"{method} {path}: connection failed: {exc.reason}") from None
    allowed = (expected,) if isinstance(expected, int) else expected
    check(f"{label or method + ' ' + path}: HTTP {status}, expected {allowed}", status in allowed)
    return json.loads(raw) if raw and 200 <= status < 300 else None


def account(suffix):
    name = f"pz3_{run}_{suffix}"
    user = call("POST", A, "/api/v1/auth/register", 201, body={"username": name, "email": name + "@example.com", "password": password})
    token = call("POST", A, "/api/v1/auth/login", 200, body={"login": name, "password": password})["access_token"]
    return user["user_id"], token, name


def main():
    print(f"StudyPlanner integration | run {run}")
    print("[1] Auth and identity")
    uid, t, name = account("a")
    uid2, other, _ = account("b")
    check("Distinct user IDs", uid != uid2)
    call("POST", A, "/api/v1/auth/login", (400, 401, 403), body={"login": name, "password": "incorrect-password"}, label="Wrong password rejected")
    v = call("GET", A, "/api/v1/auth/verify", 200, t)
    check("Verified identity and token ID", v["valid"] is True and v["user_id"] == uid and bool(v["jti"]))
    me = call("GET", A, "/api/v1/users/me", 200, t)
    check("Profile belongs to current user", me["user_id"] == uid)
    print("[2] Study Plan")
    d = call("GET", S, "/dictionaries", 200)
    def code(key):
        return d[key][0]["code"]
    call("GET", S, "/plans", 401, label="Study Plan without token")
    call("GET", P, "/tasks", 401, label="Progress without token")
    subject = call("POST", S, "/subjects", 201, t, {"name": f"Integration subject {run}"})
    plan = call("POST", S, "/plans", 201, t, {"title": f"Integration plan {run}", "plan_type": code("plan_type")})
    sid, pid = subject["id"], plan["id"]
    check("Study Plan ownership", subject["user_id"] == uid and plan["user_id"] == uid)
    call("POST", S, f"/plans/{pid}/subjects", 201, t, {"subject_id": sid})
    module = call("POST", S, "/modules", 201, t, {"plan_id": pid, "subject_id": sid, "title": "Integration module"})
    mid = module["id"]
    task = call("POST", S, "/tasks", 201, t, {"module_id": mid,"task_type": "practical_work", "title": "Integration task"})
    tid = task["id"]
    structure = call("GET", S, f"/plans/{pid}/structure", 200, t)
    check("Plan structure contains linked resources", structure["plan"]["id"] == pid and bool(structure["subjects"]) and bool(structure["modules"]) and bool(structure["tasks"]))
    updated = call("PATCH", S, f"/tasks/{tid}", 200, t, {"title": "Integration task updated"})
    check("Task update persisted in response", updated["title"] == "Integration task updated")
    print("[3] Progress (explicit HTTP registration, not RabbitMQ)")
    tracked = call("POST", P, "/tasks", 201, t, {"task_id": tid, "plan_id": pid, "module_id": mid, "subject_id": sid, "task_type": task["task_type"], "title": updated["title"]})
    check("Same task UUID and user across services", tracked["task_id"] == tid and tracked["user_id"] == uid)
    goal = call("POST", P, "/goals", 201, t, {"title": "Complete integration task", "plan_id": pid, "target_count": 1, "start_date": (date.today()-timedelta(days=1)).isoformat(), "end_date": (date.today()+timedelta(days=7)).isoformat()})
    gid = goal["goal_id"]
    call("PATCH", P, f"/tasks/{tid}/status", 200, t, {"status": "in_progress"})
    result = call("PATCH", P, f"/tasks/{tid}/status", 200, t, {"status": "completed"})
    check("Completed status saved", result["task"]["status"] == "completed")
    for path in (f"/progress/plans/{pid}", f"/progress/modules/{mid}"):
        progress = call("GET", P, path, 200, t)
        check("Progress: 1 of 1, 100%", progress["total_tasks"] == 1 and progress["completed"] == 1 and progress["progress_percent"] == 100)
    history = call("GET", P, f"/tasks/{tid}/history", 200, t)
    check("Status history contains both transitions", {"in_progress", "completed"} <= {x["new_status"] for x in history})
    goal = call("GET", P, f"/goals/{gid}", 200, t)
    check("Goal achieved", goal["completed_count"] == 1 and goal["achievement_percent"] == 100 and goal["goal_status"] == "achieved")
    print("[4] Access isolation")
    call("GET", S, f"/plans/{pid}", 404, other)
    call("GET", P, f"/tasks/{tid}", 404, other)
    call("GET", P, f"/goals/{gid}", 404, other)
    print("[5] Delete only resources created in this run")
    for base, path in [(P,f"/goals/{gid}"),(P,f"/tasks/{tid}"),(S,f"/tasks/{tid}"),(S,f"/modules/{mid}"),(S,f"/plans/{pid}/subjects/{sid}"),(S,f"/plans/{pid}"),(S,f"/subjects/{sid}")]:
        call("DELETE", base, path, 204, t)
    call("GET", S, f"/plans/{pid}", 404, t)
    call("GET", P, f"/tasks/{tid}", 404, t)
    print("[6] Token revocation")
    call("POST", A, "/api/v1/auth/logout", 200, t)
    call("GET", A, "/api/v1/auth/verify", (401,403), t)
    call("GET", S, "/plans", 401, t)
    call("GET", P, "/tasks", 401, t)
    call("POST", A, "/api/v1/auth/logout", 200, other)
    print(f"RESULT: {passed} checks passed; 0 failed")

def test_auth_unavailable():
    print(f"StudyPlanner | Auth availability test | run {run}")

    print("\n[1] Auth Service available")

    uid, token, _ = account("availability")

    call("GET", A, "/api/v1/auth/verify", 200, token)
    call("GET", S, "/plans", 200, token,
         label="Study Plan before Auth shutdown")

    call("GET", P, "/tasks", 200, token,
         label="Progress before Auth shutdown")

    print("\n[2] Auth Service unavailable")

    try:
        subprocess.run(
            ["docker", "compose", "stop", "auth-service"],
            check=True
        )

        results = []

        for base, path, name in [
            (S, "/plans", "Study Plan Service"),
            (P, "/tasks", "Progress Service")
        ]:
            try:
                call(
                    "GET", base, path, 503, token,
                    label=f"{name}: Auth unavailable"
                )
            except RuntimeError as exc:
                results.append(str(exc))
                print(f"FAIL | {exc}")

        if results:
            raise RuntimeError("; ".join(results))

    finally:
        print("\n[3] Restoring Auth Service")

        subprocess.run(
            ["docker", "compose", "start", "auth-service"],
            check=True
        )

        for attempt in range(30):
            try:
                with urlopen(A + "/db-check", timeout=3) as response:
                    if response.status == 200:
                        print("Auth Service is available")
                        break

            except (URLError, TimeoutError, RemoteDisconnected, ConnectionError):
                pass

            time.sleep(2)

        else:
            raise RuntimeError("Auth Service recovery timeout")

    print("\n[4] Access after recovery")

    call("GET", A, "/api/v1/auth/verify", 200, token)

    call("GET", S, "/plans", 200, token,
         label="Study Plan after Auth recovery")

    call("GET", P, "/tasks", 200, token,
         label="Progress after Auth recovery")

    call("POST", A, "/api/v1/auth/logout", 200, token)

    print(f"\nRESULT: {passed} checks passed; 0 failed")


if __name__ == "__main__":
    try:
        if len(sys.argv) == 1:
            main()

        elif sys.argv[1:] == ["--auth-unavailable"]:
            test_auth_unavailable()

        else:
            raise RuntimeError("Unknown test mode")

    except Exception as exc:
        print(f"FAIL | {exc}", file=sys.stderr)
        print(
            f"RESULT: {passed} checks passed; "
            f"test failed. Run: {run}",
            file=sys.stderr
        )
        sys.exit(1)