
"""
Publisher інтеграційних подій Study Plan Service.

Забезпечує публікацію повідомлень у RabbitMQ
з підтвердженням отримання брокером.
"""

import json
import logging

import pika

from rabbitmq import get_rabbitmq_connection

from integration_events import (
    EVENTS_EXCHANGE,
    declare_exchange,
    to_json
)


logger = logging.getLogger(__name__)


# ==========================================================
# 1. ПУБЛІКАЦІЯ ІНТЕГРАЦІЙНОЇ ПОДІЇ
# ==========================================================

def publish_event(event: dict) -> None:

    """Публікація події з підтвердженням RabbitMQ."""

    connection = None

    try:

        connection = get_rabbitmq_connection()

        channel = connection.channel()

        # Створення спільного обмінника
        declare_exchange(channel)

        # Увімкнення підтверджень публікації
        channel.confirm_delivery()

        # Формування JSON-повідомлення
        body = json.dumps(
            to_json(event),
            ensure_ascii=False,
            allow_nan=False
        ).encode("utf-8")

        # Публікація повідомлення
        channel.basic_publish(
            exchange=EVENTS_EXCHANGE,

            routing_key=event["event_type"],

            body=body,

            properties=pika.BasicProperties(
                content_type="application/json",

                content_encoding="utf-8",

                delivery_mode=2,

                message_id=str(event["event_id"]),

                type=event["event_type"]
            ),

            mandatory=True
        )

        logger.info(
            "Published event %s (event_id=%s)",
            event["event_type"],
            event["event_id"]
        )

    finally:

        if connection is not None and connection.is_open:

            try:

                connection.close()

            except Exception as error:

                logger.warning(
                    "RabbitMQ connection close failed: %s",
                    type(error).__name__
                )
