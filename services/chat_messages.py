"""Shared PostgreSQL message persistence for REST and WebSocket chat."""

from typing import Any

from fastapi import HTTPException
from psycopg import Connection

from services.chat_service import require_chat_member


def save_chat_message(
    conn: Connection[Any],
    conversation_id: int,
    username: str,
    message_text: str,
) -> dict[str, Any]:
    """Validate, authorize, and persist one student message."""
    if not isinstance(message_text, str):
        raise HTTPException(
            status_code=400,
            detail="Message must be text.",
        )

    message = message_text.strip()

    if not message:
        raise HTTPException(
            status_code=400,
            detail="Message cannot be empty.",
        )

    if len(message) > 2000:
        raise HTTPException(
            status_code=400,
            detail="Message cannot exceed 2000 characters.",
        )

    require_chat_member(conn, username, conversation_id)

    row = conn.execute(
        """
        INSERT INTO chat_messages (
            conversation_id, sender_username, message_text
        )
        VALUES (%s, %s, %s)
        RETURNING message_id, conversation_id,
                  sender_username, message_text, sent_at
        """,
        (conversation_id, username, message),
    ).fetchone()

    if row is None:
        raise RuntimeError("Database did not return the saved message.")

    return dict(row)
