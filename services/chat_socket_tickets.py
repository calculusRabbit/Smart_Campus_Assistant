"""Atomic, single-use WebSocket connection ticket consumption."""

from hashlib import sha256
from typing import Any
from uuid import UUID

from psycopg import Connection


def consume_socket_ticket(
    conn: Connection[dict[str, Any]],
    *,
    ticket_id: str,
    conversation_id: int,
    username: str,
    session_id: UUID,
) -> bool:
    """Atomically consume a matching, unexpired ticket.

    The caller must separately validate the signed JWT, active
    authentication session, and conversation membership.
    """
    ticket_hash = sha256(ticket_id.encode("utf-8")).hexdigest()

    consumed = conn.execute(
        """
        UPDATE chat_socket_tickets
        SET consumed_at = CURRENT_TIMESTAMP
        WHERE ticket_hash = %s
          AND conversation_id = %s
          AND username = %s
          AND session_id = %s
          AND consumed_at IS NULL
          AND expires_at > CURRENT_TIMESTAMP
        RETURNING ticket_hash
        """,
        (ticket_hash, conversation_id, username, session_id),
    ).fetchone()

    return consumed is not None
