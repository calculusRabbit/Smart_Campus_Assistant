"""Security tests for student messaging WebSocket connections."""

import os
import secrets
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

# Generate a test-only secret before importing application authentication.
os.environ.setdefault("JWT_KEY", secrets.token_urlsafe(48))

from routers import chat_ws
from services.chat_socket_auth import ChatSocketAuthenticationError


@pytest.fixture
def app():
    application = FastAPI()
    application.include_router(chat_ws.router)
    return application


def test_valid_websocket_connection(app, monkeypatch):
    session_id = uuid4()
    authenticate = MagicMock(return_value=("student_a", session_id))

    monkeypatch.setattr(
        chat_ws,
        "authenticate_chat_socket",
        authenticate,
    )
    monkeypatch.setattr(
        chat_ws,
        "chat_socket_access_allowed",
        lambda username, session_id, conversation_id: True,
    )

    with TestClient(app) as client:
        with client.websocket_connect(
            "/chats/12/ws",
            headers={"origin": "http://localhost:5173"},
        ) as socket:
            socket.send_text("valid-test-ticket")

            response = socket.receive_json()

            assert response == {
                "type": "connected",
                "conversation_id": 12,
                "username": "student_a",
            }

            authenticate.assert_called_once_with(
                "valid-test-ticket",
                12,
            )

            socket.send_text("disconnect")


def test_unapproved_origin_rejected(app, monkeypatch):
    authenticate = MagicMock(return_value="student_a")

    monkeypatch.setattr(
        chat_ws,
        "authenticate_chat_socket",
        authenticate,
    )

    with TestClient(app) as client:
        with pytest.raises(WebSocketDisconnect) as error:
            with client.websocket_connect(
                "/chats/12/ws",
                headers={"origin": "https://untrusted.example"},
            ) as socket:
                socket.receive_text()

    assert error.value.code == 1008
    authenticate.assert_not_called()


def test_invalid_ticket_rejected(app, monkeypatch):
    def reject_ticket(ticket, conversation_id):
        raise ChatSocketAuthenticationError("Invalid ticket")

    monkeypatch.setattr(
        chat_ws,
        "authenticate_chat_socket",
        reject_ticket,
    )

    with TestClient(app) as client:
        with client.websocket_connect(
            "/chats/12/ws",
            headers={"origin": "http://127.0.0.1:5173"},
        ) as socket:
            socket.send_text("invalid-ticket")

            with pytest.raises(WebSocketDisconnect) as error:
                socket.receive_text()

    assert error.value.code == 1008


def test_missing_ticket_times_out(app, monkeypatch):
    async def immediate_timeout(awaitable, timeout):
        awaitable.close()
        raise TimeoutError()

    monkeypatch.setattr(
        chat_ws.asyncio,
        "wait_for",
        immediate_timeout,
    )

    with TestClient(app) as client:
        with client.websocket_connect(
            "/chats/12/ws",
            headers={"origin": "http://localhost:5173"},
        ) as socket:
            with pytest.raises(WebSocketDisconnect) as error:
                socket.receive_text()

    assert error.value.code == 1008


def test_connection_denied_when_access_revoked(app, monkeypatch):
    session_id = uuid4()

    authenticate = MagicMock(return_value=("student_a", session_id))
    check_access = MagicMock(return_value=False)

    monkeypatch.setattr(chat_ws, "authenticate_chat_socket", authenticate)
    monkeypatch.setattr(chat_ws, "chat_socket_access_allowed", check_access)

    with TestClient(app) as client:
        with client.websocket_connect(
            "/chats/12/ws",
            headers={"origin": "http://localhost:5173"},
        ) as socket:
            socket.send_text("valid-test-ticket")

            with pytest.raises(WebSocketDisconnect) as error:
                socket.receive_json()

    assert error.value.code == 1008
    authenticate.assert_called_once_with("valid-test-ticket", 12)
    check_access.assert_called_once_with("student_a", session_id, 12)


def test_connection_closes_after_authorization_revoked(app, monkeypatch):
    session_id = uuid4()

    authenticate = MagicMock(return_value=("student_a", session_id))
    # First check allows connection; second denies ongoing access.
    check_access = MagicMock(side_effect=[True, False])

    monkeypatch.setattr(chat_ws, "authenticate_chat_socket", authenticate)
    monkeypatch.setattr(chat_ws, "chat_socket_access_allowed", check_access)

    with TestClient(app) as client:
        with client.websocket_connect(
            "/chats/12/ws",
            headers={"origin": "http://localhost:5173"},
        ) as socket:
            socket.send_text("valid-test-ticket")

            assert socket.receive_json() == {
                "type": "connected",
                "conversation_id": 12,
                "username": "student_a",
            }

            with pytest.raises(WebSocketDisconnect) as error:
                socket.receive_text()

    assert error.value.code == 1008
    assert check_access.call_count == 2
    check_access.assert_called_with("student_a", session_id, 12)


def test_connected_student_receives_live_message(app, monkeypatch):
    """A published event reaches an authenticated WebSocket subscriber."""
    from threading import Event

    session_id = uuid4()
    subscribed = Event()

    authenticate = MagicMock(return_value=("student_b", session_id))

    monkeypatch.setattr(
        chat_ws,
        "authenticate_chat_socket",
        authenticate,
    )
    monkeypatch.setattr(
        chat_ws,
        "chat_socket_access_allowed",
        lambda username, sid, conversation_id: True,
    )

    original_subscribe = chat_ws.chat_live_hub.subscribe

    def track_subscription(conversation_id):
        queue = original_subscribe(conversation_id)
        subscribed.set()
        return queue

    monkeypatch.setattr(
        chat_ws.chat_live_hub,
        "subscribe",
        track_subscription,
    )

    event = {
        "type": "message",
        "message": {
            "message_id": 101,
            "conversation_id": 12,
            "sender_username": "student_a",
            "message_text": "Hello Student B!",
            "sent_at": "2026-11-30T14:00:00Z",
        },
    }

    with TestClient(app) as client:
        with client.websocket_connect(
            "/chats/12/ws",
            headers={"origin": "http://localhost:5173"},
        ) as socket:
            socket.send_text("test-connection-ticket")

            connected = socket.receive_json()

            assert connected == {
                "type": "connected",
                "conversation_id": 12,
                "username": "student_b",
            }

            assert subscribed.wait(timeout=3), "WebSocket did not subscribe to conversation 12"

            # Simulate publication from another worker thread.
            chat_ws.chat_live_hub.publish(12, event)

            received = socket.receive_json()

            assert received == event
            assert received["message"]["sender_username"] == ("student_a")
            assert received["message"]["message_text"] == ("Hello Student B!")

            socket.send_text("disconnect")

    authenticate.assert_called_once_with(
        "test-connection-ticket",
        12,
    )


def test_revoked_student_does_not_receive_notification(app, monkeypatch):
    """A queued private message must not reach a revoked student."""
    from threading import Event

    session_id = uuid4()
    subscribed = Event()

    authenticate = MagicMock(return_value=("student_b", session_id))

    # Allow initial connection and monitoring, then revoke
    # access immediately before message delivery.
    check_access = MagicMock(side_effect=[True, True, False])

    monkeypatch.setattr(
        chat_ws,
        "authenticate_chat_socket",
        authenticate,
    )
    monkeypatch.setattr(
        chat_ws,
        "chat_socket_access_allowed",
        check_access,
    )

    original_subscribe = chat_ws.chat_live_hub.subscribe

    def track_subscription(conversation_id):
        queue = original_subscribe(conversation_id)
        subscribed.set()
        return queue

    monkeypatch.setattr(
        chat_ws.chat_live_hub,
        "subscribe",
        track_subscription,
    )

    private_event = {
        "type": "message",
        "message": {
            "message_id": 202,
            "conversation_id": 12,
            "sender_username": "student_a",
            "message_text": "Private conversation message",
            "sent_at": "2026-11-30T14:00:00Z",
        },
    }

    with TestClient(app) as client:
        with client.websocket_connect(
            "/chats/12/ws",
            headers={"origin": "http://localhost:5173"},
        ) as socket:
            socket.send_text("test-connection-ticket")

            connected = socket.receive_json()

            assert connected["type"] == "connected"
            assert connected["username"] == "student_b"

            assert subscribed.wait(timeout=3), "Student B did not subscribe"

            chat_ws.chat_live_hub.publish(12, private_event)

            with pytest.raises(WebSocketDisconnect) as error:
                socket.receive_json()

    assert error.value.code == 1008
    assert check_access.call_count == 3
