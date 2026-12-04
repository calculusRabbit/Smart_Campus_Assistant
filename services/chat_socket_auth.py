"""Authenticate WebSocket tickets against active student sessions."""

from typing import Any
from uuid import UUID

import jwt
from fastapi import HTTPException

from auth import JWT_ALGORITHM, JWT_ISSUER, JWT_KEY
from database import get_connection
from services.chat_service import require_chat_member
from services.chat_socket_tickets import consume_socket_ticket


class ChatSocketAuthenticationError(Exception):
    """WebSocket authentication or authorization failed."""


def authenticate_chat_socket(ticket: str, conversation_id: int) -> tuple[str, UUID]:
    """Validate and consume one chat ticket; return its username and session ID."""
    try:
        claims = jwt.decode(
            ticket,
            JWT_KEY,
            algorithms=[JWT_ALGORITHM],
            issuer=JWT_ISSUER,
            audience="smart-campus-chat",
            options={
                "require": [
                    "sub",
                    "sid",
                    "type",
                    "jti",
                    "conversation_id",
                    "iss",
                    "aud",
                    "iat",
                    "exp",
                ]
            },
        )

        username = claims["sub"]
        ticket_id = claims["jti"]
        ticket_conversation = claims["conversation_id"]

        if (
            claims["type"] != "chat_ws"
            or not isinstance(username, str)
            or not username
            or not isinstance(ticket_id, str)
            or not ticket_id
            or type(ticket_conversation) is not int
            or ticket_conversation != conversation_id
        ):
            raise ChatSocketAuthenticationError("Invalid chat ticket")

        session_id = UUID(claims["sid"])

    except (jwt.InvalidTokenError, ValueError, TypeError, KeyError) as exc:
        raise ChatSocketAuthenticationError("Invalid chat ticket") from exc

    with get_connection() as conn:
        session: dict[str, Any] | None = conn.execute(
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
            raise ChatSocketAuthenticationError("Session is not active")

        try:
            require_chat_member(conn, username, conversation_id)
        except HTTPException as exc:
            raise ChatSocketAuthenticationError("Conversation access denied") from exc

        if not consume_socket_ticket(
            conn,
            ticket_id=ticket_id,
            conversation_id=conversation_id,
            username=username,
            session_id=session_id,
        ):
            raise ChatSocketAuthenticationError("Ticket expired or already used")

    return username, session_id
