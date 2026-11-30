"""REST-to-WebSocket delivery and conversation isolation tests."""

import os
import secrets
from datetime import UTC, datetime
from threading import Event
from unittest.mock import MagicMock
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

os.environ.setdefault("JWT_KEY", secrets.token_urlsafe(48))

from auth import get_current_user
from routers import chat, chat_ws
from services.chat_live import chat_live_hub


def test_rest_message_reaches_only_correct_conversation(monkeypatch):
    """A committed REST message reaches the intended WebSocket."""
    application = FastAPI()
    application.include_router(chat.router)
    application.include_router(chat_ws.router)

    application.dependency_overrides[get_current_user] = lambda: {
        "username": "student_a",
        "student_id": 1,
        "account_status": "open",
    }

    session_id = uuid4()

    monkeypatch.setattr(
        chat_ws,
        "authenticate_chat_socket",
        lambda ticket, conversation_id: ("student_b", session_id),
    )
    monkeypatch.setattr(
        chat_ws,
        "chat_socket_access_allowed",
        lambda username, sid, conversation_id: True,
    )

    connection = MagicMock()
    connection.__enter__.return_value = connection

    monkeypatch.setattr(
        chat,
        "get_connection",
        lambda: connection,
    )

    saved_message = {
        "message_id": 301,
        "conversation_id": 12,
        "sender_username": "student_a",
        "message_text": "Hello Student B!",
        "sent_at": datetime(2026, 11, 30, 14, 0, tzinfo=UTC),
    }

    save_message = MagicMock(return_value=saved_message)
    monkeypatch.setattr(chat, "save_chat_message", save_message)

    subscribed = Event()
    original_subscribe = chat_live_hub.subscribe

    def track_subscription(conversation_id):
        queue = original_subscribe(conversation_id)
        if conversation_id == 12:
            subscribed.set()
        return queue

    monkeypatch.setattr(
        chat_live_hub,
        "subscribe",
        track_subscription,
    )

    # Conversation 99 must never receive conversation 12 events.
    unrelated_queue = original_subscribe(99)

    try:
        with TestClient(application) as client:
            with client.websocket_connect(
                "/chats/12/ws",
                headers={"origin": "http://localhost:5173"},
            ) as socket:
                socket.send_text("mock-valid-ticket")

                assert socket.receive_json() == {
                    "type": "connected",
                    "conversation_id": 12,
                    "username": "student_b",
                }

                assert subscribed.wait(timeout=3)

                response = client.post(
                    "/chats/12/messages",
                    json={"message_text": "Hello Student B!"},
                )

                assert response.status_code == 201
                assert response.json()["message_id"] == 301

                received = socket.receive_json()

                assert received["type"] == "message"
                assert received["message"]["message_id"] == 301
                assert received["message"]["conversation_id"] == 12
                assert received["message"]["sender_username"] == ("student_a")
                assert received["message"]["message_text"] == ("Hello Student B!")

                assert unrelated_queue.empty()

                socket.send_text("disconnect")

        save_message.assert_called_once_with(
            connection,
            12,
            "student_a",
            "Hello Student B!",
        )
        connection.__exit__.assert_called_once()
    finally:
        chat_live_hub.unsubscribe(99, unrelated_queue)
