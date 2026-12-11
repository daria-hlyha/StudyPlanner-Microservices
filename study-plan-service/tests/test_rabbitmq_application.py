
"""
Автоматизовані тести підключення RabbitMQ
до FastAPI-застосунку Study Plan Service.
"""

from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from config import get_settings


# ==========================================================
# 1. КОНФІГУРАЦІЯ ФОНОВИХ КОМПОНЕНТІВ
# ==========================================================

def test_workers_disabled_by_default(test_settings):

    assert test_settings.rabbitmq_workers_enabled is False


def test_workers_enabled(
    test_settings,
    monkeypatch
):

    monkeypatch.setenv(
        "RABBITMQ_WORKERS_ENABLED",
        "true"
    )

    get_settings.cache_clear()

    try:

        assert (
            get_settings().rabbitmq_workers_enabled
            is True
        )

    finally:

        get_settings.cache_clear()


# ==========================================================
# 2. ЖИТТЄВИЙ ЦИКЛ FASTAPI
# ==========================================================

def test_disabled_workers_are_not_started(test_app):

    with (
        patch("main.EventConsumer") as consumer,

        patch("main.OutboxWorker") as worker
    ):

        with TestClient(test_app) as client:

            assert client.get("/").status_code == 200

            assert test_app.state.event_consumer is None

            assert test_app.state.outbox_worker is None

    consumer.assert_not_called()

    worker.assert_not_called()


def test_enabled_workers_lifespan(test_app):

    settings = get_settings().model_copy(
        update={
            "rabbitmq_workers_enabled": True
        }
    )

    with (
        patch(
            "main.get_settings",
            return_value=settings
        ),

        patch("main.EventConsumer") as consumer,

        patch("main.OutboxWorker") as worker
    ):

        with TestClient(test_app) as client:

            assert client.get("/").status_code == 200

            consumer.return_value.start.assert_called_once()

            worker.return_value.start.assert_called_once()

            assert (
                test_app.state.event_consumer
                is consumer.return_value
            )

            assert (
                test_app.state.outbox_worker
                is worker.return_value
            )

            consumer.return_value.stop.assert_not_called()

            worker.return_value.stop.assert_not_called()

        worker.return_value.stop.assert_called_once()

        consumer.return_value.stop.assert_called_once()


def test_worker_shutdown_order(test_app):

    settings = get_settings().model_copy(
        update={
            "rabbitmq_workers_enabled": True
        }
    )

    order = []

    with (
        patch(
            "main.get_settings",
            return_value=settings
        ),

        patch("main.EventConsumer") as consumer,

        patch("main.OutboxWorker") as worker
    ):

        worker.return_value.stop.side_effect = (
            lambda: order.append("worker")
        )

        consumer.return_value.stop.side_effect = (
            lambda: order.append("consumer")
        )

        with TestClient(test_app):

            pass

    assert order == ["worker", "consumer"]


# ==========================================================
# 3. REST API /consumer-check
# ==========================================================

def test_consumer_check_disabled(api_client):

    response = api_client.get(
        "/consumer-check"
    )

    assert response.status_code == 200

    assert response.json() == {
        "enabled": False,
        "running": False,
        "connected": False,
        "processed": 0,
        "duplicates": 0,
        "rejected": 0,
        "last_error": None
    }


def test_consumer_check_enabled(
    test_app,
    api_client
):

    consumer = MagicMock()

    consumer.is_running = True

    consumer.get_state.return_value = {
        "connected": True,
        "processed": 5,
        "duplicates": 2,
        "rejected": 1,
        "last_error": None
    }

    test_app.state.event_consumer = consumer

    response = api_client.get(
        "/consumer-check"
    )

    assert response.status_code == 200

    assert response.json() == {
        "enabled": True,
        "running": True,
        "connected": True,
        "processed": 5,
        "duplicates": 2,
        "rejected": 1,
        "last_error": None
    }


def test_consumer_check_disconnected(
    test_app,
    api_client
):

    consumer = MagicMock()

    consumer.is_running = True

    consumer.get_state.return_value = {
        "connected": False,
        "processed": 3,
        "duplicates": 0,
        "rejected": 0,
        "last_error": "RuntimeError"
    }

    test_app.state.event_consumer = consumer

    response = api_client.get(
        "/consumer-check"
    )

    assert response.status_code == 200

    assert response.json()["connected"] is False

    assert response.json()["last_error"] == "RuntimeError"


# ==========================================================
# 4. REST API /outbox-check
# ==========================================================

def test_outbox_check_disabled(api_client):

    statistics = {
        "total": 10,
        "pending": 2,
        "published": 8,
        "failed": 1,
        "failed_attempts": 3
    }

    with (
        patch("main.get_connection"),

        patch(
            "main.outbox_repository.get_outbox_statistics",
            return_value=statistics
        )
    ):

        response = api_client.get(
            "/outbox-check"
        )

    assert response.status_code == 200

    assert response.json() == {
        "enabled": False,
        "running": False,
        **statistics
    }


def test_outbox_check_enabled(
    test_app,
    api_client
):

    worker = MagicMock()

    worker.is_running = True

    test_app.state.outbox_worker = worker

    statistics = {
        "total": 10,
        "pending": 0,
        "published": 10,
        "failed": 0,
        "failed_attempts": 0
    }

    with (
        patch("main.get_connection"),

        patch(
            "main.outbox_repository.get_outbox_statistics",
            return_value=statistics
        )
    ):

        response = api_client.get(
            "/outbox-check"
        )

    assert response.status_code == 200

    assert response.json() == {
        "enabled": True,
        "running": True,
        **statistics
    }


def test_outbox_check_database_failure(api_client):

    with patch(
        "main.get_connection",
        side_effect=RuntimeError(
            "private_connection_information"
        )
    ):

        response = api_client.get(
            "/outbox-check"
        )

    assert response.status_code == 503

    assert response.json() == {
        "detail": "Outbox statistics unavailable"
    }

    assert (
        "private_connection_information"
        not in response.text
    )


def test_outbox_check_repository_failure(api_client):

    with (
        patch("main.get_connection"),

        patch(
            "main.outbox_repository.get_outbox_statistics",
            side_effect=RuntimeError(
                "Statistics unavailable"
            )
        )
    ):

        response = api_client.get(
            "/outbox-check"
        )

    assert response.status_code == 503


# ==========================================================
# 5. ДОКУМЕНТАЦІЯ OPENAPI
# ==========================================================

def test_rabbitmq_infrastructure_routes(test_app):

    schema = test_app.openapi()

    for path in (
        "/consumer-check",
        "/outbox-check"
    ):

        operation = schema["paths"][path]["get"]

        assert operation["tags"] == [
            "Infrastructure"
        ]


def test_outbox_error_documentation(test_app):

    schema = test_app.openapi()

    response = (
        schema["paths"]
        ["/outbox-check"]
        ["get"]
        ["responses"]
        ["503"]
    )

    assert response["description"] == (
        "Service unavailable"
    )
