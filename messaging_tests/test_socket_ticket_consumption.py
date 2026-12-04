"""Tests for atomic WebSocket ticket consumption."""

from hashlib import sha256
from unittest.mock import MagicMock
from uuid import uuid4

from services.chat_socket_tickets import consume_socket_ticket


def test_valid_ticket_is_consumed():
    connection = MagicMock()
    connection.execute.return_value.fetchone.return_value = {"ticket_hash": "stored-hash"}
    session_id = uuid4()

    result = consume_socket_ticket(
        connection,
        ticket_id="test-ticket-id",
        conversation_id=12,
        username="student_a",
        session_id=session_id,
    )

    assert result is True

    sql, parameters = connection.execute.call_args.args

    assert "UPDATE chat_socket_tickets" in sql
    assert "consumed_at IS NULL" in sql
    assert "expires_at > CURRENT_TIMESTAMP" in sql
    assert "RETURNING ticket_hash" in sql

    assert parameters == (
        sha256(b"test-ticket-id").hexdigest(),
        12,
        "student_a",
        session_id,
    )


def test_used_or_expired_ticket_is_rejected():
    connection = MagicMock()
    connection.execute.return_value.fetchone.return_value = None

    result = consume_socket_ticket(
        connection,
        ticket_id="already-used",
        conversation_id=12,
        username="student_a",
        session_id=uuid4(),
    )

    assert result is False
