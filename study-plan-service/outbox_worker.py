
"""
Фоновий обробник Transactional Outbox.

Забезпечує послідовну публікацію вихідних
інтеграційних подій та повторні спроби доставки.
"""

import logging
import threading

from database import get_connection

from integration_events import to_json

from publisher import publish_event

from repositories import event_outbox as repository


logger = logging.getLogger(__name__)


# ==========================================================
# 1. НАЛАШТУВАННЯ ОБРОБНИКА
# ==========================================================

POLL_INTERVAL = 1.0

RETRY_DELAY = 5

SHUTDOWN_TIMEOUT = 5.0


# ==========================================================
# 2. ФОРМУВАННЯ ПОВІДОМЛЕННЯ З OUTBOX
# ==========================================================

def build_outbox_message(row: dict) -> dict:

    """Відновлення повідомлення зі збереженої події."""

    return {
        "event_id": str(row["event_id"]),

        "event_type": row["event_type"],

        "event_version": row["event_version"],

        "occurred_at": to_json(
            row["occurred_at"]
        ),

        "source": row["source"],

        "data": row["data"]
    }


# ==========================================================
# 3. ОБРОБКА ОДНІЄЇ ПОДІЇ
# ==========================================================

def process_next_event() -> str:

    """Публікація наступної неопублікованої події."""

    with get_connection() as connection:

        # Отримання та блокування наступного запису
        row = repository.get_next_pending_event(
            connection
        )

        # Усі події вже опубліковані
        if row is None:

            return "empty"

        # Час повторної спроби ще не настав
        if not row["ready_for_delivery"]:

            return "waiting"

        event_id = row["event_id"]

        try:

            # Відновлення початкового повідомлення
            event = build_outbox_message(row)

            # Публікація з підтвердженням брокера
            publish_event(event)

        except Exception as error:

            # Зберігаємо тип помилки без конфіденційних даних
            error_name = type(error).__name__

            repository.mark_failed(
                connection=connection,
                event_id=event_id,
                error=error_name,
                retry_delay=RETRY_DELAY
            )

            logger.warning(
                "Outbox event %s publication failed: %s",
                event_id,
                error_name
            )

            return "failed"

        # Позначення підтвердженої публікації
        repository.mark_published(
            connection=connection,
            event_id=event_id
        )

    return "published"


# ==========================================================
# 4. ФОНОВИЙ ОБРОБНИК
# ==========================================================

class OutboxWorker:

    """Фоновий потік публікації інтеграційних подій."""

    def __init__(self):

        self._stop = threading.Event()

        self._thread = threading.Thread(
            target=self._run,
            name="study-plan-outbox-worker",
            daemon=True
        )

    # ------------------------------------------------------
    # 4.1. Запуск обробника
    # ------------------------------------------------------

    def start(self) -> None:

        self._thread.start()

        logger.info("Outbox worker started")

    # ------------------------------------------------------
    # 4.2. Зупинка обробника
    # ------------------------------------------------------

    def stop(self) -> None:

        self._stop.set()

        self._thread.join(
            timeout=SHUTDOWN_TIMEOUT
        )

        if self._thread.is_alive():

            logger.warning(
                "Outbox worker shutdown is pending"
            )

        else:

            logger.info("Outbox worker stopped")

    # ------------------------------------------------------
    # 4.3. Основний цикл роботи
    # ------------------------------------------------------

    def _run(self) -> None:

        while not self._stop.is_set():

            try:

                result = process_next_event()

                # Якщо подію опубліковано,
                # одразу обробляємо наступну
                if result == "published":

                    continue

                # Якщо публікація не вдалася
                if result == "failed":

                    self._stop.wait(RETRY_DELAY)

                else:

                    # Черга порожня або подія
                    # очікує повторної спроби
                    self._stop.wait(POLL_INTERVAL)

            except Exception as error:

                logger.warning(
                    "Outbox worker error: %s",
                    type(error).__name__
                )

                self._stop.wait(RETRY_DELAY)

    # ------------------------------------------------------
    # 4.4. Перевірка стану обробника
    # ------------------------------------------------------

    @property
    def is_running(self) -> bool:

        return (
            self._thread.is_alive()
            and not self._stop.is_set()
        )
