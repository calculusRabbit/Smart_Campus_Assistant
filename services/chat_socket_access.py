"""Recheck active sessions and conversation access for WebSockets."""

from uuid import UUID

from fastapi import HTTPException

from database import get_connection
from services.chat_service import require_chat_member


def chat_socket_access_allowed(
    username: str,
    session_id: UUID,
    conversation_id: int,
) -> bool:
    """Return whether a student's active session can access a conversation."""
    with get_connection() as conn:
        session = conn.execute(
            """
            SELECT a.session_id
            FROM auth_sessions AS a
            JOIN users AS u ON u.username = a.username
            JOIN students AS s ON s.username = u.username
            WHERE a.session_id = %s
              AND a.username = %s
              AND a.revoked_at IS NULL
              AND a.expires_at > CURRENT_TIMESTAMP
              AND u.account_type = 'student'
              AND u.deleted_timestamp IS NULL
              AND s.deleted_timestamp IS NULL
              AND s.account_status = 'open'
            """,
            (session_id, username),
        ).fetchone()

        if session is None:
            return False

        try:
            require_chat_member(conn, username, conversation_id)
        except HTTPException:
            return False

    return True
