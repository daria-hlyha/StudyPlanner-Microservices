import os
from time import time
from typing import Annotated
from uuid import RFC_4122, UUID

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import jwt
from jose.exceptions import JOSEError

from auth_client import verify_token_with_auth_service


# Перевірка JWT відповідно до спільного контракту автентифікації StudyPlanner
# (study-plan-service/docs/authentication-contract.md)

REQUIRED_CLAIMS = ("sub", "iss", "aud", "iat", "exp", "jti", "token_type")

bearer_scheme = HTTPBearer(auto_error=False)


def unauthorized() -> HTTPException:
    return HTTPException(
        status_code=401,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )


# Параметри JWT зі змінних середовища
def get_jwt_settings() -> dict:
    secret = os.getenv("JWT_SECRET_KEY", "")
    if not secret:
        raise HTTPException(status_code=503, detail="Authentication is not configured")
    return {
        "secret": secret,
        "algorithm": os.getenv("JWT_ALGORITHM", "HS256"),
        "issuer": os.getenv("JWT_ISSUER", "studyplanner-auth"),
        "audience": os.getenv("JWT_AUDIENCE", "studyplanner-api"),
        "max_lifetime": int(os.getenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "60")) * 60,
    }


# Перевірка UUID версії 4 у стандартному текстовому вигляді
def parse_uuid4(value: object) -> UUID:
    if not isinstance(value, str):
        raise unauthorized()
    try:
        identifier = UUID(value)
    except ValueError:
        raise unauthorized() from None
    if identifier.version != 4 or identifier.variant != RFC_4122 or str(identifier) != value:
        raise unauthorized()
    return identifier


# Перевірка часових параметрів токена
def check_token_time(claims: dict, max_lifetime: int) -> None:
    issued_at, expires_at = claims["iat"], claims["exp"]
    if type(issued_at) is not int or type(expires_at) is not int:
        raise unauthorized()

    now = int(time())
    if issued_at < 0 or issued_at > now:
        raise unauthorized()
    if expires_at <= now or expires_at <= issued_at:
        raise unauthorized()
    if expires_at - issued_at > max_lifetime:
        raise unauthorized()

    if "nbf" in claims:
        not_before = claims["nbf"]
        if type(not_before) is not int or not_before < 0 or not_before > now or not_before >= expires_at:
            raise unauthorized()


# Локальна перевірка JWT: повертає UUID користувача та jti токена
def verify_access_token(token: str) -> tuple[UUID, UUID]:
    settings = get_jwt_settings()

    try:
        header = jwt.get_unverified_header(token)
    except JOSEError:
        raise unauthorized() from None

    # Алгоритм визначається конфігурацією, а не заголовком токена
    if header.get("alg") != settings["algorithm"]:
        raise unauthorized()

    try:
        claims = jwt.decode(
            token,
            settings["secret"],
            algorithms=[settings["algorithm"]],
            audience=settings["audience"],
            issuer=settings["issuer"],
            options={"require_iat": True, "require_exp": True, "require_sub": True,
                     "require_jti": True, "require_aud": True, "require_iss": True},
        )
    except JOSEError:
        raise unauthorized() from None

    if any(claim not in claims for claim in REQUIRED_CLAIMS):
        raise unauthorized()
    if claims["token_type"] != "access":
        raise unauthorized()

    check_token_time(claims, settings["max_lifetime"])
    token_id = parse_uuid4(claims["jti"])
    return parse_uuid4(claims["sub"]), token_id


# Залежність FastAPI: ідентифікатор поточного користувача
def get_current_user_id(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> UUID:
    if credentials is None or not credentials.credentials:
        raise unauthorized()
    if credentials.scheme.lower() != "bearer":
        raise unauthorized()
    token = credentials.credentials

    # 1) Локальна криптографічна перевірка підпису та полів токена
    user_id, token_id = verify_access_token(token)

    # 2) Перевірка відкликання токена та активності користувача в Auth Service
    verify_token_with_auth_service(token, user_id, token_id, unauthorized)

    return user_id


CurrentUserId = Annotated[UUID, Depends(get_current_user_id)]
