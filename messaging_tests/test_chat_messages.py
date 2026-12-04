"""Tests for shared student message persistence."""

from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from services import chat_messages


def test_save_chat_message(monkeypatch):
    connection = MagicMock()

    row = {
        "message_id": 42,
        "conversation_id": 12,
        "sender_username": "student_a",
        "message_text": "Hello!",
        "sent_at": "test-timestamp",
    }

    connection.execute.return_value.fetchone.return_value = row

    membership = MagicMock()
    monkeypatch.setattr(
        chat_messages,
        "require_chat_member",
        membership,
    )

    result = chat_messages.save_chat_message(
        connection,
        12,
        "student_a",
        "  Hello!  ",
    )

    assert result == row
    membership.assert_called_once_with(connection, "student_a", 12)

    sql, parameters = connection.execute.call_args.args
    assert "INSERT INTO chat_messages" in sql
    assert parameters == (12, "student_a", "Hello!")


@pytest.mark.parametrize(
    "invalid_message",
    ["", "   ", "x" * 2001, None],
)
def test_invalid_message_rejected(monkeypatch, invalid_message):
    connection = MagicMock()
    membership = MagicMock()

    monkeypatch.setattr(
        chat_messages,
        "require_chat_member",
        membership,
    )

    with pytest.raises(HTTPException) as error:
        chat_messages.save_chat_message(
            connection,
            12,
            "student_a",
            invalid_message,
        )

    assert error.value.status_code == 400
    membership.assert_not_called()
    connection.execute.assert_not_called()


def test_nonmember_cannot_save_message(monkeypatch):
    connection = MagicMock()

    def deny_membership(*args):
        raise HTTPException(
            status_code=404,
            detail="Conversation not found.",
        )

    monkeypatch.setattr(
        chat_messages,
        "require_chat_member",
        deny_membership,
    )

    with pytest.raises(HTTPException) as error:
        chat_messages.save_chat_message(
            connection,
            12,
            "student_a",
            "Hello!",
        )

    assert error.value.status_code == 404
    connection.execute.assert_not_called()
