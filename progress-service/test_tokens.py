import json
import os
import sys
import urllib.error
import urllib.request
from time import time
from uuid import uuid4

from jose import jwt


# Допоміжні функції для тестування автентифікації Progress Service
# (використовуються лише в ізольованих тестах, не в робочому API).

AUTH_URL = os.getenv("AUTH_SERVICE_URL", "http://auth-service:8000").rstrip("/")


# Штучний токен для негативних перевірок (неправильний підпис, термін дії тощо).
# Auth Service такий токен не підтвердить, тому для робочих запитів
# використовуються справжні токени, отримані через register_and_login().
def make_token(user_id: str, _secret: str | None = None,
               _algorithm: str | None = None, **overrides) -> str:
    now = int(time())
    claims = {
        "sub": user_id,
        "iss": os.getenv("JWT_ISSUER", "studyplanner-auth"),
        "aud": os.getenv("JWT_AUDIENCE", "studyplanner-api"),
        "iat": now,
        "exp": now + 60 * 60,
        "jti": str(uuid4()),
        "token_type": "access",
    }
    claims.update(overrides)
    # Значення None означає, що поле потрібно прибрати з токена
    claims = {key: value for key, value in claims.items() if value is not None}

    secret = _secret or os.environ["JWT_SECRET_KEY"]
    algorithm = _algorithm or os.getenv("JWT_ALGORITHM", "HS256")
    return jwt.encode(claims, secret, algorithm=algorithm)


def auth_request(method: str, path: str, body=None, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(AUTH_URL + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            raw = response.read()
            return response.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as error:
        raw = error.read()
        try:
            return error.code, json.loads(raw)
        except ValueError:
            return error.code, raw.decode(errors="replace")


# Реєстрація тестового користувача в Auth Service та отримання справжнього JWT.
# Повертає (user_id, access_token).
def register_and_login(prefix: str = "progress_test") -> tuple[str, str]:
    suffix = uuid4().hex[:10]
    username = f"{prefix}_{suffix}"
    password = f"Pt_{uuid4().hex[:12]}!9"

    code, body = auth_request("POST", "/api/v1/auth/register", {
        "username": username,
        "email": f"{username}@studyplanner.com",
        "password": password,
        "full_name": "Progress Test User",
        "institution_or_group": "ITShI-23-4",
    })
    if code != 201:
        raise RuntimeError(f"Auth register failed: {code} {body}")

    code, body = auth_request("POST", "/api/v1/auth/login",
                              {"login": username, "password": password})
    if code != 200:
        raise RuntimeError(f"Auth login failed: {code} {body}")

    token = body["access_token"]
    code, info = auth_request("GET", "/api/v1/auth/verify", token=token)
    if code != 200:
        raise RuntimeError(f"Auth verify failed: {code} {info}")
    return info["user_id"], token


def logout(token: str) -> int:
    code, _ = auth_request("POST", "/api/v1/auth/logout", token=token)
    return code


# Запуск: docker compose exec progress-service python test_tokens.py
# Створює тестового користувача в Auth Service і виводить його токен
# для кнопки Authorize у Swagger UI.
if __name__ == "__main__":
    try:
        user, token = register_and_login("swagger_demo")
    except Exception as error:
        print("Error:", error)
        sys.exit(1)
    print("user_id:", user)
    print("token:", token)
