"""Security tests for WebSocket ticket authentication."""

import os
import secrets
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock
from uuid import uuid4

import jwt
import pytest
from fastapi import HTTPException

os.environ.setdefault("JWT_KEY", secrets.token_urlsafe(48))

from auth import JWT_ALGORITHM, JWT_ISSUER, JWT_KEY
from services import chat_socket_auth


@pytest.fixture
def session_id():
    return uuid4()


def make_ticket(session_id, *, conversation_id=12, expires_in=30, key=None):
    now = datetime.now(UTC)

    return jwt.encode(
        {
            "sub": "student_a",
            "sid": str(session_id),
            "type": "chat_ws",
            "jti": secrets.token_urlsafe(32),
            "conversation_id": conversation_id,
            "iss": JWT_ISSUER,
            "aud": "smart-campus-chat",
            "iat": now,
            "exp": now + timedelta(seconds=expires_in),
        },
        key or JWT_KEY,
        algorithm=JWT_ALGORITHM,
    )


def mock_database(monkeypatch, *, active_session=True):
    connection = MagicMock()
    connection.__enter__.return_value = connection
    connection.execute.return_value.fetchone.return_value = (
        {"session_id": "active"} if active_session else None
    )

    monkeypatch.setattr(
        chat_socket_auth,
        "get_connection",
        lambda: connection,
    )

    return connection


def test_valid_ticket_authenticates_student(monkeypatch, session_id):
    connection = mock_database(monkeypatch)

    membership = MagicMock()
    consumption = MagicMock(return_value=True)

    monkeypatch.setattr(chat_socket_auth, "require_chat_member", membership)
    monkeypatch.setattr(chat_socket_auth, "consume_socket_ticket", consumption)

    ticket = make_ticket(session_id)

    result = chat_socket_auth.authenticate_chat_socket(ticket, 12)

    assert result == ("student_a", session_id)
    membership.assert_called_once_with(connection, "student_a", 12)

    consumption.assert_called_once()

    assert consumption.call_args.kwargs["conversation_id"] == 12
    assert consumption.call_args.kwargs["username"] == "student_a"
    assert consumption.call_args.kwargs["session_id"] == session_id


def test_invalid_signature_rejected(session_id):
    ticket = make_ticket(
        session_id,
        key=secrets.token_urlsafe(48),
    )

    with pytest.raises(chat_socket_auth.ChatSocketAuthenticationError):
        chat_socket_auth.authenticate_chat_socket(ticket, 12)


def test_expired_ticket_rejected(session_id):
    ticket = make_ticket(session_id, expires_in=-30)

    with pytest.raises(chat_socket_auth.ChatSocketAuthenticationError):
        chat_socket_auth.authenticate_chat_socket(ticket, 12)


def test_wrong_conversation_rejected(session_id):
    ticket = make_ticket(session_id, conversation_id=99)

    with pytest.raises(chat_socket_auth.ChatSocketAuthenticationError):
        chat_socket_auth.authenticate_chat_socket(ticket, 12)


def test_inactive_session_rejected(monkeypatch, session_id):
    mock_database(monkeypatch, active_session=False)

    ticket = make_ticket(session_id)

    with pytest.raises(
        chat_socket_auth.ChatSocketAuthenticationError,
        match="Session is not active",
    ):
        chat_socket_auth.authenticate_chat_socket(ticket, 12)


def test_nonmember_rejected(monkeypatch, session_id):
    mock_database(monkeypatch)

    def deny_membership(*args):
        raise HTTPException(status_code=403, detail="Access denied")

    monkeypatch.setattr(
        chat_socket_auth,
        "require_chat_member",
        deny_membership,
    )

    ticket = make_ticket(session_id)

    with pytest.raises(
        chat_socket_auth.ChatSocketAuthenticationError,
        match="Conversation access denied",
    ):
        chat_socket_auth.authenticate_chat_socket(ticket, 12)


def test_consumed_ticket_rejected(monkeypatch, session_id):
    mock_database(monkeypatch)

    monkeypatch.setattr(
        chat_socket_auth,
        "require_chat_member",
        lambda *args: None,
    )

    monkeypatch.setattr(
        chat_socket_auth,
        "consume_socket_ticket",
        lambda *args, **kwargs: False,
    )

    ticket = make_ticket(session_id)

    with pytest.raises(
        chat_socket_auth.ChatSocketAuthenticationError,
        match="Ticket expired or already used",
    ):
        chat_socket_auth.authenticate_chat_socket(ticket, 12)
