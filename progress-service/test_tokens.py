import os
import sys
from time import time
from uuid import uuid4

from jose import jwt


# Створення тестових JWT для локальної перевірки Progress Service
# до завершення Auth Service (лише ізольоване тестове середовище).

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


# Запуск: docker compose exec progress-service python test_tokens.py
# Виводить тестовий токен для кнопки Authorize у Swagger UI.
if __name__ == "__main__":
    user = sys.argv[1] if len(sys.argv) > 1 else str(uuid4())
    print("user_id:", user)
    print("token:", make_token(user))
