"""Tests for ongoing student WebSocket authorization."""

from unittest.mock import MagicMock
from uuid import uuid4

from fastapi import HTTPException

from services import chat_socket_access


def fake_connection(monkeypatch, *, active_session=True):
    connection = MagicMock()
    connection.__enter__.return_value = connection
    connection.execute.return_value.fetchone.return_value = (
        {"session_id": "active"} if active_session else None
    )

    monkeypatch.setattr(
        chat_socket_access,
        "get_connection",
        lambda: connection,
    )

    return connection


def test_active_student_with_membership_is_allowed(monkeypatch):
    connection = fake_connection(monkeypatch)
    membership = MagicMock()

    monkeypatch.setattr(
        chat_socket_access,
        "require_chat_member",
        membership,
    )

    session_id = uuid4()

    result = chat_socket_access.chat_socket_access_allowed(
        "student_a",
        session_id,
        12,
    )

    assert result is True

    membership.assert_called_once_with(
        connection,
        "student_a",
        12,
    )

    sql, parameters = connection.execute.call_args.args

    assert parameters == (session_id, "student_a")
    assert "a.revoked_at IS NULL" in sql
    assert "a.expires_at > CURRENT_TIMESTAMP" in sql
    assert "s.account_status = 'open'" in sql


def test_inactive_session_is_rejected(monkeypatch):
    fake_connection(monkeypatch, active_session=False)
    membership = MagicMock()

    monkeypatch.setattr(
        chat_socket_access,
        "require_chat_member",
        membership,
    )

    result = chat_socket_access.chat_socket_access_allowed(
        "student_a",
        uuid4(),
        12,
    )

    assert result is False
    membership.assert_not_called()


def test_removed_conversation_member_is_rejected(monkeypatch):
    fake_connection(monkeypatch)

    def deny_membership(*args):
        raise HTTPException(
            status_code=404,
            detail="Conversation not found",
        )

    monkeypatch.setattr(
        chat_socket_access,
        "require_chat_member",
        deny_membership,
    )

    result = chat_socket_access.chat_socket_access_allowed(
        "student_a",
        uuid4(),
        12,
    )

    assert result is False


def test_university_access_denied(monkeypatch):
    fake_connection(monkeypatch)

    def deny_university_access(*args):
        raise HTTPException(
            status_code=403,
            detail="Student does not belong to this university",
        )

    monkeypatch.setattr(
        chat_socket_access,
        "require_chat_member",
        deny_university_access,
    )

    result = chat_socket_access.chat_socket_access_allowed(
        "student_a",
        uuid4(),
        12,
    )

    assert result is False
