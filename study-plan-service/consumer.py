
"""
Consumer інтеграційних подій Study Plan Service.

Забезпечує отримання повідомлень RabbitMQ,
підтвердження обробки та повторне підключення.
"""

import logging
import threading

from rabbitmq import get_rabbitmq_connection

from integration_events import (
    EVENTS_EXCHANGE,
    QUEUE_NAME,
    INCOMING_EVENT_TYPES,
    declare_exchange
)

from event_handlers import (
    InvalidEvent,
    process_message
)


logger = logging.getLogger(__name__)


# ==========================================================
# 1. НАЛАШТУВАННЯ CONSUMER
# ==========================================================

RECONNECT_DELAY = 5.0

SHUTDOWN_TIMEOUT = 5.0

PREFETCH_COUNT = 1


# ==========================================================
# 2. СТВОРЕННЯ ЧЕРГИ
# ==========================================================

def setup_queue(channel) -> None:

    """Створення черги та підписок на події."""

    declare_exchange(channel)

    channel.queue_declare(
        queue=QUEUE_NAME,
        durable=True
    )

    for routing_key in INCOMING_EVENT_TYPES:

        channel.queue_bind(
            queue=QUEUE_NAME,

            exchange=EVENTS_EXCHANGE,

            routing_key=routing_key
        )


# ==========================================================
# 3. CONSUMER ІНТЕГРАЦІЙНИХ ПОВІДОМЛЕНЬ
# ==========================================================

class EventConsumer:

    """Фоновий споживач повідомлень RabbitMQ."""

    def __init__(self):

        self._stop = threading.Event()

        self._lock = threading.Lock()

        self._state = {
            "connected": False,

            "processed": 0,

            "duplicates": 0,

            "rejected": 0,

            "last_error": None
        }

        self._thread = threading.Thread(
            target=self._run,

            name="study-plan-rabbitmq-consumer",

            daemon=True
        )

    # ------------------------------------------------------
    # 3.1. Отримання стану Consumer
    # ------------------------------------------------------

    def get_state(self) -> dict:

        with self._lock:

            return dict(self._state)

    # ------------------------------------------------------
    # 3.2. Оновлення стану
    # ------------------------------------------------------

    def _set_state(self, **values) -> None:

        with self._lock:

            self._state.update(values)

    # ------------------------------------------------------
    # 3.3. Збільшення лічильника
    # ------------------------------------------------------

    def _increment(self, field: str) -> None:

        with self._lock:

            self._state[field] += 1

    # ------------------------------------------------------
    # 3.4. Обробка повідомлення
    # ------------------------------------------------------

    def on_message(
        self,
        channel,
        method,
        properties,
        body: bytes
    ) -> None:

        try:

            result = process_message(
                body=body,

                routing_key=method.routing_key
            )

        except InvalidEvent as error:

            self._increment("rejected")

            logger.warning(
                "Rejected event %s: %s",
                method.routing_key,
                error
            )

            # Некоректне повідомлення
            # не повертається до черги
            channel.basic_nack(
                delivery_tag=method.delivery_tag,

                requeue=False
            )

            return

        except Exception as error:

            error_name = type(error).__name__

            self._set_state(
                last_error=error_name
            )

            logger.warning(
                "Event processing failed: %s",
                error_name
            )

            # Тимчасова помилка:
            # повідомлення буде доставлено повторно
            channel.basic_nack(
                delivery_tag=method.delivery_tag,

                requeue=True
            )

            # Завершення поточного циклу підключення
            raise

        # Підтвердження після успішної транзакції
        channel.basic_ack(
            delivery_tag=method.delivery_tag
        )

        if result == "duplicate":

            self._increment("duplicates")

        elif result == "processed":

            self._increment("processed")

        self._set_state(last_error=None)

        logger.info(
            "Received event %s: %s",

            method.routing_key,

            result
        )

    # ------------------------------------------------------
    # 3.5. Запуск Consumer
    # ------------------------------------------------------

    def start(self) -> None:

        self._thread.start()

        logger.info("Event consumer started")

    # ------------------------------------------------------
    # 3.6. Зупинка Consumer
    # ------------------------------------------------------

    def stop(self) -> None:

        self._stop.set()

        self._thread.join(
            timeout=SHUTDOWN_TIMEOUT
        )

        if self._thread.is_alive():

            logger.warning(
                "Consumer shutdown is pending"
            )

        else:

            logger.info("Event consumer stopped")

    # ------------------------------------------------------
    # 3.7. Основний цикл Consumer
    # ------------------------------------------------------

    def _run(self) -> None:

        while not self._stop.is_set():

            connection = None

            try:

                connection = get_rabbitmq_connection()

                channel = connection.channel()

                setup_queue(channel)

                channel.basic_qos(
                    prefetch_count=PREFETCH_COUNT
                )

                channel.basic_consume(
                    queue=QUEUE_NAME,

                    on_message_callback=self.on_message,

                    auto_ack=False
                )

                self._set_state(
                    connected=True,

                    last_error=None
                )

                logger.info(
                    "Consuming RabbitMQ queue: %s",
                    QUEUE_NAME
                )

                while (
                    not self._stop.is_set()
                    and connection.is_open
                    and channel.is_open
                ):

                    connection.process_data_events(
                        time_limit=1.0
                    )

            except Exception as error:

                if not self._stop.is_set():

                    error_name = type(error).__name__

                    self._set_state(
                        last_error=error_name
                    )

                    logger.warning(
                        "Consumer connection failed: %s",

                        error_name
                    )

            finally:

                self._set_state(
                    connected=False
                )

                if (
                    connection is not None
                    and connection.is_open
                ):

                    try:

                        connection.close()

                    except Exception as error:

                        logger.warning(
                            "Consumer connection close failed: %s",

                            type(error).__name__
                        )

            # Повторне підключення після помилки
            self._stop.wait(RECONNECT_DELAY)

    # ------------------------------------------------------
    # 3.8. Перевірка стану потоку
    # ------------------------------------------------------

    @property
    def is_running(self) -> bool:

        return (
            self._thread.is_alive()
            and not self._stop.is_set()
        )
