"""Authorization helpers for student-to-student messaging."""

from typing import Any

from fastapi import HTTPException
from psycopg import Connection


def require_student_at_school(
    conn: Connection[Any],
    username: str,
    school_id: int,
) -> None:
    """Require an active student enrolled at the specified university."""
    row = conn.execute(
        """
        SELECT 1
        FROM users u
        JOIN students s ON s.username = u.username
        JOIN enrolments e ON e.student_id = s.student_id
        WHERE u.username = %s
          AND u.deleted_timestamp IS NULL
          AND s.deleted_timestamp IS NULL
          AND s.account_status = 'open'
          AND e.school_id = %s
        LIMIT 1
        """,
        (username, school_id),
    ).fetchone()

    if row is None:
        raise HTTPException(
            status_code=403,
            detail="Student is not eligible for this university chat.",
        )


def require_chat_member(
    conn: Connection[Any],
    username: str,
    conversation_id: int,
) -> dict[str, Any]:
    """Require membership in a conversation at an enrolled university."""
    row = conn.execute(
        """
        SELECT c.conversation_id,
               c.school_id,
               c.conversation_type,
               m.member_role
        FROM chat_conversations c
        JOIN chat_members m
          ON m.conversation_id = c.conversation_id
        WHERE c.conversation_id = %s
          AND m.username = %s
        """,
        (conversation_id, username),
    ).fetchone()

    if row is None:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found.",
        )

    require_student_at_school(conn, username, row["school_id"])
    return dict(row)


def require_group_owner(
    conn: Connection[Any],
    username: str,
    conversation_id: int,
) -> dict[str, Any]:
    """Require the owner role in a group conversation."""
    conversation = require_chat_member(conn, username, conversation_id)

    if conversation["conversation_type"] != "group" or conversation["member_role"] != "owner":
        raise HTTPException(
            status_code=403,
            detail="Only the group owner can manage members.",
        )

    return conversation
