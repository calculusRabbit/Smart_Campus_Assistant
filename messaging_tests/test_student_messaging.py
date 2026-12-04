"""Isolated security tests for student messaging."""

import os
import secrets
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

# This secret is generated only for the current test process.
os.environ.setdefault("JWT_KEY", secrets.token_urlsafe(48))

from auth import get_current_user
from routers import chat


@pytest.fixture
def app():
    application = FastAPI()
    application.include_router(chat.router)
    return application


@pytest.fixture
def student():
    return {
        "username": "teststudent0",
        "student_id": 1,
        "account_status": "open",
    }


def fake_connection(monkeypatch, results):
    """Replace PostgreSQL with predefined query results."""
    connection = MagicMock()
    connection.__enter__.return_value = connection
    connection.execute.return_value.fetchone.side_effect = results

    monkeypatch.setattr(chat, "get_connection", lambda: connection)
    return connection


def test_messages_require_authentication(app):
    with TestClient(app) as client:
        response = client.get("/chats/1/messages")

    assert response.status_code == 401


def test_nonmember_cannot_read_messages(app, student, monkeypatch):
    app.dependency_overrides[get_current_user] = lambda: student

    fake_connection(monkeypatch, [None])

    with TestClient(app) as client:
        response = client.get("/chats/1/messages")

    assert response.status_code == 404


def test_other_university_cannot_read_messages(app, student, monkeypatch):
    app.dependency_overrides[get_current_user] = lambda: student

    fake_connection(
        monkeypatch,
        [
            {
                "conversation_id": 1,
                "school_id": 999,
                "conversation_type": "group",
                "member_role": "member",
            },
            None,
        ],
    )

    with TestClient(app) as client:
        response = client.get("/chats/1/messages")

    assert response.status_code == 403


def test_regular_member_cannot_invite_students(app, student, monkeypatch):
    app.dependency_overrides[get_current_user] = lambda: student

    fake_connection(
        monkeypatch,
        [
            {
                "conversation_id": 1,
                "school_id": 1,
                "conversation_type": "group",
                "member_role": "member",
            },
            {"?column?": 1},
            {"managed": False, "eligible": False},
            None,
        ],
    )

    with TestClient(app) as client:
        response = client.post(
            "/chats/1/members",
            json={"username": "anotherstudent"},
        )

    assert response.status_code == 403


def test_nonmember_cannot_send_messages(app, student, monkeypatch):
    app.dependency_overrides[get_current_user] = lambda: student
    connection = fake_connection(monkeypatch, [None])

    with TestClient(app) as client:
        response = client.post(
            "/chats/1/messages",
            json={"message_text": "Hello!"},
        )

    assert response.status_code == 404
    assert "INSERT INTO chat_messages" not in str(connection.execute.call_args_list)


def test_member_can_leave_group(app, student, monkeypatch):
    app.dependency_overrides[get_current_user] = lambda: student

    connection = fake_connection(
        monkeypatch,
        [
            None,
            {
                "conversation_id": 1,
                "school_id": 1,
                "conversation_type": "group",
                "member_role": "member",
            },
            {"eligible": 1},
            {"managed": False, "eligible": False},
        ],
    )

    with TestClient(app) as client:
        response = client.delete("/chats/1/members/me")

    assert response.status_code == 200
    assert response.json()["left"] is True

    delete_calls = [
        call
        for call in connection.execute.call_args_list
        if "DELETE FROM chat_members" in call.args[0]
    ]

    assert len(delete_calls) == 1
    assert delete_calls[0].args[1] == (1, "teststudent0")


def test_former_member_cannot_read_messages(app, student, monkeypatch):
    app.dependency_overrides[get_current_user] = lambda: student
    fake_connection(monkeypatch, [None])

    with TestClient(app) as client:
        response = client.get("/chats/1/messages")

    assert response.status_code == 404


def test_direct_chat_rejects_other_university(app, student, monkeypatch):
    app.dependency_overrides[get_current_user] = lambda: student
    connection = fake_connection(
        monkeypatch,
        [
            {"eligible": 1},
            None,
        ],
    )

    with TestClient(app) as client:
        response = client.post(
            "/chats/direct",
            json={
                "school_id": 1,
                "recipient_username": "otherstudent",
            },
        )

    assert response.status_code == 403
    assert "INSERT INTO chat_conversations" not in str(connection.execute.call_args_list)


def test_group_chat_rejects_other_university(app, student, monkeypatch):
    app.dependency_overrides[get_current_user] = lambda: student
    connection = fake_connection(
        monkeypatch,
        [
            {"eligible": 1},
            None,
        ],
    )

    with TestClient(app) as client:
        response = client.post(
            "/chats/groups",
            json={
                "school_id": 1,
                "name": "Study Group",
                "members": ["otherstudent"],
            },
        )

    assert response.status_code == 403
    assert "INSERT INTO chat_conversations" not in str(connection.execute.call_args_list)


def test_existing_direct_chat_is_reused(app, student, monkeypatch):
    app.dependency_overrides[get_current_user] = lambda: student
    connection = fake_connection(
        monkeypatch,
        [
            {"eligible": 1},
            {"eligible": 1},
            {"conversation_id": 42},
        ],
    )

    with TestClient(app) as client:
        response = client.post(
            "/chats/direct",
            json={
                "school_id": 1,
                "recipient_username": "otherstudent",
            },
        )

    assert response.status_code == 201
    assert response.json()["conversation_id"] == 42
    assert response.json()["created"] is False

    assert "INSERT INTO chat_conversations" not in str(connection.execute.call_args_list)


def test_student_cannot_start_chat_with_self(app, student):
    app.dependency_overrides[get_current_user] = lambda: student

    with TestClient(app) as client:
        response = client.post(
            "/chats/direct",
            json={
                "school_id": 1,
                "recipient_username": "teststudent0",
            },
        )

    assert response.status_code == 400


def test_socket_ticket_requires_authentication(app):
    with TestClient(app) as client:
        response = client.post("/chats/1/socket-ticket")

    assert response.status_code == 401


def test_socket_ticket_rejects_nonmember(app, student, monkeypatch):
    from uuid import uuid4

    user = {**student, "session_id": uuid4()}
    app.dependency_overrides[get_current_user] = lambda: user
    fake_connection(monkeypatch, [None])

    with TestClient(app) as client:
        response = client.post("/chats/1/socket-ticket")

    assert response.status_code == 404


def test_socket_ticket_rejects_unverified_student(app, student):
    from uuid import uuid4

    user = {
        **student,
        "session_id": uuid4(),
        "account_status": "pending",
    }
    app.dependency_overrides[get_current_user] = lambda: user

    with TestClient(app) as client:
        response = client.post("/chats/1/socket-ticket")

    assert response.status_code == 403


def test_socket_ticket_has_correct_claims(app, student, monkeypatch):
    from uuid import uuid4

    import jwt

    from auth import JWT_ALGORITHM, JWT_ISSUER, JWT_KEY

    session_id = uuid4()
    user = {**student, "session_id": session_id}
    app.dependency_overrides[get_current_user] = lambda: user

    connection = fake_connection(
        monkeypatch,
        [
            {
                "conversation_id": 1,
                "school_id": 1,
                "conversation_type": "direct",
                "member_role": "member",
            },
            {"eligible": 1},
            {"managed": False, "eligible": False},
        ],
    )

    with TestClient(app) as client:
        response = client.post("/chats/1/socket-ticket")

    assert response.status_code == 200
    assert response.json()["expires_in"] == 30

    claims = jwt.decode(
        response.json()["ticket"],
        JWT_KEY,
        algorithms=[JWT_ALGORITHM],
        issuer=JWT_ISSUER,
        audience="smart-campus-chat",
    )

    assert claims["type"] == "chat_ws"
    assert isinstance(claims["jti"], str)
    assert len(claims["jti"]) >= 32
    assert claims["sub"] == student["username"]
    assert claims["sid"] == str(session_id)
    assert claims["conversation_id"] == 1
    assert claims["exp"] - claims["iat"] == 30

    from hashlib import sha256

    inserts = [
        call
        for call in connection.execute.call_args_list
        if "INSERT INTO chat_socket_tickets" in call.args[0]
    ]

    assert len(inserts) == 1

    stored_hash, conversation_id, username, stored_session, expires_at = inserts[0].args[1]

    assert stored_hash == sha256(claims["jti"].encode("utf-8")).hexdigest()
    assert conversation_id == 1
    assert username == student["username"]
    assert stored_session == session_id
    assert int(expires_at.timestamp()) == claims["exp"]


def test_member_can_send_message_via_rest(app, student, monkeypatch):
    """REST endpoint delegates saving to the shared message service."""
    from datetime import UTC, datetime

    app.dependency_overrides[get_current_user] = lambda: student

    connection = MagicMock()
    connection.__enter__.return_value = connection

    saved = {
        "message_id": 42,
        "conversation_id": 12,
        "sender_username": student["username"],
        "message_text": "Hello from REST!",
        "sent_at": datetime(2026, 11, 28, 12, 0, tzinfo=UTC),
    }

    save_message = MagicMock(return_value=saved)

    monkeypatch.setattr(
        chat,
        "get_connection",
        lambda: connection,
    )
    monkeypatch.setattr(
        chat,
        "save_chat_message",
        save_message,
    )

    with TestClient(app) as client:
        response = client.post(
            "/chats/12/messages",
            json={"message_text": "Hello from REST!"},
        )

    assert response.status_code == 201

    body = response.json()
    assert body["message_id"] == 42
    assert body["conversation_id"] == 12
    assert body["sender_username"] == student["username"]
    assert body["message_text"] == "Hello from REST!"

    save_message.assert_called_once_with(
        connection,
        12,
        student["username"],
        "Hello from REST!",
    )


def test_rest_message_published_after_commit(app, student, monkeypatch):
    """A committed REST message produces a live notification."""
    from datetime import UTC, datetime

    app.dependency_overrides[get_current_user] = lambda: student

    connection = MagicMock()
    connection.__enter__.return_value = connection

    saved = {
        "message_id": 101,
        "conversation_id": 12,
        "sender_username": student["username"],
        "message_text": "Hello from Student A!",
        "sent_at": datetime(2026, 11, 30, 14, 0, tzinfo=UTC),
    }

    save_message = MagicMock(return_value=saved)
    publish = MagicMock()

    monkeypatch.setattr(chat, "get_connection", lambda: connection)
    monkeypatch.setattr(chat, "save_chat_message", save_message)
    monkeypatch.setattr(chat.chat_live_hub, "publish", publish)

    with TestClient(app) as client:
        response = client.post(
            "/chats/12/messages",
            json={"message_text": "Hello from Student A!"},
        )

    assert response.status_code == 201

    save_message.assert_called_once_with(
        connection,
        12,
        student["username"],
        "Hello from Student A!",
    )

    connection.__exit__.assert_called_once()
    publish.assert_called_once()

    conversation_id, event = publish.call_args.args

    assert conversation_id == 12
    assert event["type"] == "message"
    assert event["message"]["message_id"] == 101
    assert event["message"]["message_text"] == ("Hello from Student A!")
    assert isinstance(event["message"]["sent_at"], str)


def test_rest_message_not_published_on_commit_failure(app, student, monkeypatch):
    """Do not broadcast a message if database commit fails."""
    app.dependency_overrides[get_current_user] = lambda: student

    connection = MagicMock()
    connection.__enter__.return_value = connection
    connection.__exit__.side_effect = RuntimeError("Simulated database commit failure")

    save_message = MagicMock(
        return_value={
            "message_id": 102,
            "conversation_id": 12,
            "sender_username": student["username"],
            "message_text": "Uncommitted message",
            "sent_at": "2026-11-30T14:00:00Z",
        }
    )
    publish = MagicMock()

    monkeypatch.setattr(chat, "get_connection", lambda: connection)
    monkeypatch.setattr(chat, "save_chat_message", save_message)
    monkeypatch.setattr(chat.chat_live_hub, "publish", publish)

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.post(
            "/chats/12/messages",
            json={"message_text": "Uncommitted message"},
        )

    assert response.status_code == 500

    save_message.assert_called_once()
    connection.__exit__.assert_called_once()

    publish.assert_not_called()
