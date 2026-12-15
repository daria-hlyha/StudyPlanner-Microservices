from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, HTTPException
from prometheus_fastapi_instrumentator import Instrumentator
from sqlalchemy import text
from sqlalchemy.orm import Session
from database import Base, SessionLocal, engine, get_db
from models import Role
from rabbitmq import get_rabbitmq_connection, start_rabbitmq_consumer
from routers import auth, roles, users

DEFAULT_ROLES = [
    ("owner", "Власник навчального плану: повний доступ до створення, редагування та керування доступом"),
    ("viewer", "Спостерігач: доступ лише для перегляду навчального плану та результатів виконання"),
    ("commenter", "Коментатор: перегляд навчальних планів і досягнень та додавання коментарів"),
]


def init_db():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        for role_name, description in DEFAULT_ROLES:
            exists = db.query(Role).filter(Role.name == role_name).first()
            if not exists:
                db.add(Role(name=role_name, description=description))
        db.commit()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    stop_event, consumer_thread = start_rabbitmq_consumer()
    try:
        yield
    finally:
        stop_event.set()
        consumer_thread.join(timeout=5.0)


app = FastAPI(
    title="Auth Service",
    description="Мікросервіс автентифікації, авторизації, профілів та ролей StudyPlanner",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/", tags=["Health"])
def home():
    return {"message": "Auth Service is running"}


@app.get("/db-check", tags=["Health"])
def db_check(db: Session = Depends(get_db)):
    try:
        result = db.execute(
            text("SELECT current_user, current_database(), current_schema()")
        ).fetchone()

        return {
            "status": "connected",
            "user": result[0],
            "database": result[1],
            "current_schema": result[2],
        }
    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Database connection error",
        )


@app.get("/rabbitmq-check", tags=["Health"])
def check_rabbitmq():
    try:
        connection = get_rabbitmq_connection()
        connection.close()
        return {"status": "connected"}
    except Exception:
        raise HTTPException(
            status_code=503,
            detail="RabbitMQ connection error",
        )


app.include_router(auth.router)
app.include_router(users.router)
app.include_router(roles.router)

Instrumentator().instrument(app).expose(app)