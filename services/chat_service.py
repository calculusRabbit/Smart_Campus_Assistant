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


def require_automatic_chat_access(
    conn: Connection[Any],
    username: str,
    conversation_id: int,
) -> None:
    """Reject stale or ineligible automatic study group membership."""
    row = conn.execute(
        """
        SELECT EXISTS (
            SELECT 1
            FROM course_study_groups
            WHERE conversation_id = %s
        ) AS managed,
        EXISTS (
            SELECT 1
            FROM course_study_groups g
            JOIN student_course_interests i
              ON i.course_id = g.course_id
            JOIN students s
              ON s.student_id = i.student_id
            JOIN users u
              ON u.username = s.username
            JOIN student_course_grouping_preferences p
              ON p.student_id = s.student_id
            JOIN enrolments e
              ON e.student_id = s.student_id
             AND e.school_id = g.school_id
            JOIN memberships gm
              ON gm.group_id = g.group_id
             AND gm.username = s.username
            WHERE g.conversation_id = %s
              AND s.username = %s
              AND u.account_type = 'student'
              AND u.deleted_timestamp IS NULL
              AND NOT u.self_deactivated
              AND s.deleted_timestamp IS NULL
              AND s.account_status = 'open'
              AND p.enabled = TRUE
              AND i.auto_join_allowed = TRUE
              AND gm.membership_status = 'active'
        ) AS eligible
        """,
        (conversation_id, conversation_id, username),
    ).fetchone()

    if row is None or (row["managed"] and not row["eligible"]):
        raise HTTPException(
            status_code=404,
            detail="Conversation not found.",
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
    require_automatic_chat_access(conn, username, conversation_id)
    return dict(row)


def require_group_owner(
    conn: Connection[Any],
    username: str,
    conversation_id: int,
) -> dict[str, Any]:
    """Require the owner role in a group conversation."""
    conversation = require_chat_member(conn, username, conversation_id)

    managed = conn.execute(
        """
        SELECT 1
        FROM course_study_groups
        WHERE conversation_id = %s
        """,
        (conversation_id,),
    ).fetchone()

    if managed is not None:
        raise HTTPException(
            status_code=403,
            detail="Automatic study groups are system-managed.",
        )

    if conversation["conversation_type"] != "group" or conversation["member_role"] != "owner":
        raise HTTPException(
            status_code=403,
            detail="Only the group owner can manage members.",
        )

    return conversation
