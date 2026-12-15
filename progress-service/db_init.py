import logging
import time

from database import get_connection


logger = logging.getLogger("progress-service")

# Поточна версія структури таблиць сервісу
SCHEMA_VERSION = 3


# Версія 2: UUID-ідентифікатори, 4 статуси, необов'язкові план і модуль
SCHEMA_V2_SQL = """
CREATE TABLE progress.tasks (
    task_id            UUID         PRIMARY KEY,
    user_id            UUID         NOT NULL,
    plan_id            UUID         NULL,
    module_id          UUID         NULL,
    subject_id         UUID         NULL,
    task_type          VARCHAR(50)  NULL,
    task_number        INTEGER      NULL,
    title              VARCHAR(255) NOT NULL,
    status             VARCHAR(20)  NOT NULL DEFAULT 'not_started',
    status_updated_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
    completed_at       TIMESTAMPTZ  NULL,
    created_at         TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at         TIMESTAMPTZ  NOT NULL DEFAULT now(),
    CONSTRAINT tasks_status_check
        CHECK (status IN ('not_started', 'in_progress', 'completed', 'postponed')),
    CONSTRAINT tasks_number_check
        CHECK (task_number IS NULL OR task_number > 0),
    CONSTRAINT tasks_completed_at_check
        CHECK ((status = 'completed') = (completed_at IS NOT NULL))
);

CREATE INDEX tasks_user_idx    ON progress.tasks (user_id);
CREATE INDEX tasks_plan_idx    ON progress.tasks (user_id, plan_id);
CREATE INDEX tasks_module_idx  ON progress.tasks (user_id, module_id);
CREATE INDEX tasks_status_idx  ON progress.tasks (user_id, status);

CREATE TABLE progress.status_history (
    history_id   BIGSERIAL    PRIMARY KEY,
    task_id      UUID         NOT NULL
                 REFERENCES progress.tasks (task_id) ON DELETE CASCADE,
    old_status   VARCHAR(20)  NULL,
    new_status   VARCHAR(20)  NOT NULL,
    changed_at   TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX status_history_task_idx ON progress.status_history (task_id);

CREATE TABLE progress.goals (
    goal_id       UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id       UUID         NOT NULL,
    title         VARCHAR(255) NOT NULL,
    plan_id       UUID         NULL,
    module_id     UUID         NULL,
    target_count  INTEGER      NOT NULL,
    start_date    DATE         NOT NULL DEFAULT CURRENT_DATE,
    end_date      DATE         NOT NULL,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
    CONSTRAINT goals_target_check CHECK (target_count > 0),
    CONSTRAINT goals_dates_check  CHECK (end_date >= start_date)
);

CREATE INDEX goals_user_idx ON progress.goals (user_id);
"""


# Версія 3 (ПЗ № 4): журнал оброблених подій RabbitMQ.
# Захищає від повторної обробки того самого повідомлення (ідемпотентність).
SCHEMA_V3_SQL = """
CREATE TABLE IF NOT EXISTS progress.processed_events (
    event_id      UUID         PRIMARY KEY,
    event_type    VARCHAR(100) NOT NULL,
    source        VARCHAR(100) NULL,
    processed_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
);
"""


def apply_schema(cursor) -> None:
    # Блокування, щоб структуру не змінювали одночасно два процеси
    cursor.execute("SELECT pg_advisory_xact_lock(732001)")
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS progress.schema_version (
            version     INTEGER     PRIMARY KEY,
            applied_at  TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)
    cursor.execute("SELECT COALESCE(MAX(version), 0) FROM progress.schema_version")
    current = cursor.fetchone()[0]

    if current >= SCHEMA_VERSION:
        return

    if current < 2:
        # Перехід на версію 2. Таблиці версії 1 містили лише тестові дані ПЗ № 3
        # з числовими ідентифікаторами, тому вони замінюються новою структурою.
        cursor.execute("""
            DROP TABLE IF EXISTS progress.status_history;
            DROP TABLE IF EXISTS progress.goals;
            DROP TABLE IF EXISTS progress.tasks;
        """)
        cursor.execute(SCHEMA_V2_SQL)

    if current < 3:
        # Перехід на версію 3 без втрати даних: лише нова таблиця
        cursor.execute(SCHEMA_V3_SQL)

    cursor.execute("INSERT INTO progress.schema_version (version) VALUES (%s)", (SCHEMA_VERSION,))
    logger.info("Progress schema upgraded to version %s", SCHEMA_VERSION)


# Створення таблиць під час запуску сервісу (з повторними спробами)
def init_db(attempts: int = 5, delay: int = 3) -> None:
    for attempt in range(1, attempts + 1):
        try:
            with get_connection() as connection:
                with connection.cursor() as cursor:
                    apply_schema(cursor)
            logger.info("Progress tables are ready")
            return
        except Exception as error:
            logger.warning("Database init attempt %s/%s failed: %s", attempt, attempts, error)
            time.sleep(delay)

    logger.error("Progress tables were not created")
