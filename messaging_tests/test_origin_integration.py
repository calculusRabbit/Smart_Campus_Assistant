"""Integration tests for REST and WebSocket origin enforcement."""

import os
import secrets
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

os.environ.setdefault("JWT_KEY", secrets.token_urlsafe(48))

from routers import chat_ws
from services.origin_config import ALLOWED_ORIGINS, get_allowed_origins


@pytest.mark.parametrize(
    ("configured", "origin", "allowed"),
    [
        (None, "http://localhost:5173", True),
        (None, "http://127.0.0.1:5173", True),
        (None, "https://untrusted.example", False),
        ("http://localhost:3000", "http://localhost:3000", True),
        ("http://localhost:3000", "http://127.0.0.1:3000", True),
        ("http://localhost:3000", "http://localhost:5173", False),
        ("https://campus.example.com", "https://campus.example.com", True),
        ("https://campus.example.com", "http://localhost:5173", False),
        ("https://campus.example.com", "https://untrusted.example", False),
    ],
)
def test_rest_cors_origin_policy(monkeypatch, configured, origin, allowed):
    if configured is None:
        monkeypatch.delenv("FRONTEND_ORIGIN", raising=False)
    else:
        monkeypatch.setenv("FRONTEND_ORIGIN", configured)

    application = FastAPI()
    application.add_middleware(
        CORSMiddleware,
        allow_origins=list(get_allowed_origins()),
        allow_methods=["*"],
        allow_headers=["*"],
    )

    with TestClient(application) as client:
        response = client.options(
            "/chats",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "Authorization",
            },
        )

    if allowed:
        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == origin
    else:
        assert response.status_code == 400
        assert "access-control-allow-origin" not in response.headers


@pytest.mark.parametrize(
    ("configured", "origin"),
    [
        (None, "http://localhost:5173"),
        (None, "http://127.0.0.1:5173"),
        ("http://localhost:3000", "http://localhost:3000"),
        ("http://localhost:3000", "http://127.0.0.1:3000"),
        ("https://campus.example.com", "https://campus.example.com"),
    ],
)
def test_websocket_accepts_trusted_origin(monkeypatch, configured, origin):
    if configured is None:
        monkeypatch.delenv("FRONTEND_ORIGIN", raising=False)
    else:
        monkeypatch.setenv("FRONTEND_ORIGIN", configured)

    monkeypatch.setattr(chat_ws, "ALLOWED_ORIGINS", get_allowed_origins())

    authenticate = MagicMock(return_value=("student_a", uuid4()))

    monkeypatch.setattr(chat_ws, "authenticate_chat_socket", authenticate)
    monkeypatch.setattr(
        chat_ws,
        "chat_socket_access_allowed",
        lambda username, session_id, conversation_id: True,
    )

    application = FastAPI()
    application.include_router(chat_ws.router)

    with TestClient(application) as client:
        with client.websocket_connect(
            "/chats/12/ws",
            headers={"origin": origin},
        ) as socket:
            socket.send_text("test-origin-ticket")

            assert socket.receive_json() == {
                "type": "connected",
                "conversation_id": 12,
                "username": "student_a",
            }

            socket.send_text("disconnect")

    authenticate.assert_called_once_with("test-origin-ticket", 12)


@pytest.mark.parametrize(
    ("configured", "origin"),
    [
        (None, None),
        (None, "https://untrusted.example"),
        ("http://localhost:3000", "http://localhost:5173"),
        ("https://campus.example.com", "http://localhost:5173"),
        ("https://campus.example.com", "http://127.0.0.1:5173"),
        ("https://campus.example.com", "https://untrusted.example"),
        ("https://campus.example.com", None),
    ],
)
def test_websocket_rejects_untrusted_origin(monkeypatch, configured, origin):
    if configured is None:
        monkeypatch.delenv("FRONTEND_ORIGIN", raising=False)
    else:
        monkeypatch.setenv("FRONTEND_ORIGIN", configured)

    monkeypatch.setattr(chat_ws, "ALLOWED_ORIGINS", get_allowed_origins())

    authenticate = MagicMock()
    monkeypatch.setattr(chat_ws, "authenticate_chat_socket", authenticate)

    application = FastAPI()
    application.include_router(chat_ws.router)

    headers = {"origin": origin} if origin is not None else {}

    with TestClient(application) as client:
        with pytest.raises(WebSocketDisconnect) as error:
            with client.websocket_connect(
                "/chats/12/ws",
                headers=headers,
            ) as socket:
                socket.receive_text()

    assert error.value.code == 1008
    authenticate.assert_not_called()


def test_application_uses_shared_origin_configuration():
    from main import app

    cors = [middleware for middleware in app.user_middleware if middleware.cls is CORSMiddleware]

    assert len(cors) == 1
    assert cors[0].kwargs["allow_origins"] == list(ALLOWED_ORIGINS)
    assert chat_ws.ALLOWED_ORIGINS == ALLOWED_ORIGINS
