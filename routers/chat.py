"""Private and group conversation endpoints."""

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from secrets import token_urlsafe
from typing import Annotated, Any

import jwt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, Field

from auth import JWT_ALGORITHM, JWT_ISSUER, JWT_KEY, get_current_user
from database import get_connection
from services.chat_live import chat_live_hub
from services.chat_messages import save_chat_message
from services.chat_service import (
    require_chat_member,
    require_group_owner,
    require_student_at_school,
)

router = APIRouter(prefix="/chats", tags=["student messaging"])

CurrentUser = Annotated[dict[str, Any], Depends(get_current_user)]


class DirectChatRequest(BaseModel):
    school_id: int = Field(gt=0)
    recipient_username: str = Field(min_length=5, max_length=30)


class GroupChatRequest(BaseModel):
    school_id: int = Field(gt=0)
    name: str = Field(min_length=1, max_length=75)
    members: list[str] = Field(min_length=1, max_length=30)


@router.post("/direct", status_code=201)
def create_direct_chat(
    request: DirectChatRequest,
    user: CurrentUser,
) -> dict[str, Any]:
    username = user["username"]
    recipient = request.recipient_username

    if username == recipient:
        raise HTTPException(400, "You cannot message yourself.")

    with get_connection() as conn:
        require_student_at_school(conn, username, request.school_id)
        require_student_at_school(conn, recipient, request.school_id)

        # Prevent two simultaneous requests from creating duplicate
        # conversations between the same student pair.
        pair = sorted([username, recipient])
        conn.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
            (f"chat:{request.school_id}:{pair[0]}:{pair[1]}",),
        )

        existing = conn.execute(
            """
            SELECT c.conversation_id
            FROM chat_conversations c
            JOIN chat_members m
              ON m.conversation_id = c.conversation_id
            WHERE c.school_id = %s
              AND c.conversation_type = 'direct'
            GROUP BY c.conversation_id
            HAVING COUNT(*) = 2
               AND COUNT(*) FILTER (
                   WHERE m.username IN (%s, %s)
               ) = 2
            LIMIT 1
            """,
            (request.school_id, username, recipient),
        ).fetchone()

        if existing is not None:
            return {
                "conversation_id": existing["conversation_id"],
                "conversation_type": "direct",
                "created": False,
            }

        conversation = conn.execute(
            """
            INSERT INTO chat_conversations
                (school_id, conversation_type,
                 direct_user_1, direct_user_2, created_by)
            VALUES (%s, 'direct', %s, %s, %s)
            RETURNING conversation_id
            """,
            (request.school_id, pair[0], pair[1], username),
        ).fetchone()

        if conversation is None:
            raise RuntimeError("Database did not return the created conversation.")

        conversation_id = conversation["conversation_id"]

        for member in (username, recipient):
            conn.execute(
                """
                INSERT INTO chat_members
                    (conversation_id, username, member_role)
                VALUES (%s, %s, 'member')
                """,
                (conversation_id, member),
            )

        return {
            "conversation_id": conversation_id,
            "conversation_type": "direct",
            "created": True,
        }


@router.post("/groups", status_code=201)
def create_group_chat(
    request: GroupChatRequest,
    user: CurrentUser,
) -> dict[str, Any]:
    username = user["username"]
    name = request.name.strip()

    if not name:
        raise HTTPException(400, "Group name cannot be blank.")

    members = set(request.members)
    members.discard(username)

    with get_connection() as conn:
        require_student_at_school(conn, username, request.school_id)

        for member in members:
            require_student_at_school(conn, member, request.school_id)

        conversation = conn.execute(
            """
            INSERT INTO chat_conversations
                (school_id, conversation_type,
                 conversation_name, created_by)
            VALUES (%s, 'group', %s, %s)
            RETURNING conversation_id
            """,
            (request.school_id, name, username),
        ).fetchone()

        if conversation is None:
            raise RuntimeError("Database did not return the created conversation.")

        conversation_id = conversation["conversation_id"]

        conn.execute(
            """
            INSERT INTO chat_members
                (conversation_id, username, member_role)
            VALUES (%s, %s, 'owner')
            """,
            (conversation_id, username),
        )

        for member in sorted(members):
            conn.execute(
                """
                INSERT INTO chat_members
                    (conversation_id, username, member_role)
                VALUES (%s, %s, 'member')
                """,
                (conversation_id, member),
            )

        return {
            "conversation_id": conversation_id,
            "conversation_type": "group",
            "name": name,
            "member_count": len(members) + 1,
        }


@router.get("")
def list_my_chats(user: CurrentUser) -> list[dict[str, Any]]:
    username = user["username"]

    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT c.conversation_id,
                   c.conversation_type,
                   c.conversation_name,
                   c.school_id,
                   c.created_at
            FROM chat_conversations c
            JOIN chat_members m
              ON m.conversation_id = c.conversation_id
            JOIN students s
              ON s.username = m.username
            JOIN enrolments e
              ON e.student_id = s.student_id
             AND e.school_id = c.school_id
            WHERE m.username = %s
              AND s.deleted_timestamp IS NULL
              AND s.account_status = 'open'
              AND (
                  NOT EXISTS (
                      SELECT 1
                      FROM course_study_groups ag
                      WHERE ag.conversation_id = c.conversation_id
                  )
                  OR EXISTS (
                      SELECT 1
                      FROM course_study_groups ag
                      JOIN student_course_interests i
                        ON i.course_id = ag.course_id
                       AND i.student_id = s.student_id
                      JOIN student_course_grouping_preferences p
                        ON p.student_id = s.student_id
                      JOIN users u
                        ON u.username = s.username
                      JOIN memberships gm
                        ON gm.group_id = ag.group_id
                       AND gm.username = s.username
                      WHERE ag.conversation_id = c.conversation_id
                        AND ag.school_id = e.school_id
                        AND p.enabled = TRUE
                        AND i.auto_join_allowed = TRUE
                        AND u.account_type = 'student'
                        AND u.deleted_timestamp IS NULL
                        AND NOT u.self_deactivated
                        AND gm.membership_status = 'active'
                  )
              )
            ORDER BY c.created_at DESC
            """,
            (username,),
        ).fetchall()

        return list(rows)


class ChatMessageRequest(BaseModel):
    message_text: str = Field(min_length=1, max_length=2000)


@router.post("/{conversation_id}/messages", status_code=201)
def send_chat_message(
    conversation_id: int,
    request: ChatMessageRequest,
    user: CurrentUser,
) -> dict[str, Any]:
    """Persist one message for an authorized conversation member."""
    with get_connection() as conn:
        saved = save_chat_message(
            conn,
            conversation_id,
            user["username"],
            request.message_text,
        )

    # The database transaction has committed before publishing.
    chat_live_hub.publish(
        conversation_id,
        {
            "type": "message",
            "message": jsonable_encoder(saved),
        },
    )

    return saved


@router.get("/{conversation_id}/messages")
def get_chat_messages(
    conversation_id: int,
    user: CurrentUser,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """Retrieve recent messages for authorized conversation members."""
    if limit < 1 or limit > 50:
        raise HTTPException(
            status_code=400,
            detail="Limit must be between 1 and 50.",
        )

    with get_connection() as conn:
        require_chat_member(conn, user["username"], conversation_id)

        rows = conn.execute(
            """
            SELECT message_id, conversation_id,
                   sender_username, message_text, sent_at
            FROM chat_messages
            WHERE conversation_id = %s
            ORDER BY message_id DESC
            LIMIT %s
            """,
            (conversation_id, limit),
        ).fetchall()

        return list(reversed(rows))


class AddGroupMemberRequest(BaseModel):
    username: str = Field(min_length=5, max_length=30)


@router.post("/{conversation_id}/members", status_code=201)
def add_group_member(
    conversation_id: int,
    request: AddGroupMemberRequest,
    user: CurrentUser,
) -> dict[str, Any]:
    """Allow the group owner to add an eligible student."""
    with get_connection() as conn:
        conversation = require_group_owner(conn, user["username"], conversation_id)

        # Keep membership changes serialized for this conversation.
        conn.execute(
            "SELECT pg_advisory_xact_lock(%s)",
            (conversation_id,),
        )

        # Revalidate ownership after acquiring the transaction lock.
        conversation = require_group_owner(conn, user["username"], conversation_id)

        require_student_at_school(conn, request.username, conversation["school_id"])

        existing = conn.execute(
            """
            SELECT 1 FROM chat_members
            WHERE conversation_id = %s AND username = %s
            """,
            (conversation_id, request.username),
        ).fetchone()

        if existing is not None:
            return {
                "conversation_id": conversation_id,
                "username": request.username,
                "added": False,
            }

        conn.execute(
            """
            INSERT INTO chat_members
                (conversation_id, username, member_role)
            VALUES (%s, %s, 'member')
            """,
            (conversation_id, request.username),
        )

        return {
            "conversation_id": conversation_id,
            "username": request.username,
            "added": True,
        }


def _leave_automatic_chat(
    conn: Any,
    conversation_id: int,
    user: dict[str, Any],
) -> bool:
    """Persist automatic group leave preferences when applicable."""
    from services.course_group_membership import (
        lock_course_grouping,
        set_course_auto_join,
    )

    managed = conn.execute(
        """
        SELECT course_id
        FROM course_study_groups
        WHERE conversation_id = %s
        """,
        (conversation_id,),
    ).fetchone()

    if managed is None:
        return False

    lock_course_grouping(conn)
    require_chat_member(conn, user["username"], conversation_id)

    changed = set_course_auto_join(conn, user["student_id"], managed["course_id"], False)

    if not changed:
        raise HTTPException(
            status_code=404,
            detail="Study group interest not found.",
        )

    return True


@router.delete("/{conversation_id}/members/me")
def leave_group_chat(
    conversation_id: int,
    user: CurrentUser,
) -> dict[str, Any]:
    """Allow a regular member to leave a group conversation."""
    username = user["username"]

    with get_connection() as conn:
        if _leave_automatic_chat(conn, conversation_id, user):
            return {
                "conversation_id": conversation_id,
                "left": True,
            }

        # Serialize membership updates for this conversation.
        conn.execute(
            "SELECT pg_advisory_xact_lock(%s)",
            (conversation_id,),
        )

        conversation = require_chat_member(conn, username, conversation_id)

        if conversation["conversation_type"] != "group":
            raise HTTPException(
                status_code=400,
                detail="This endpoint is only for group chats.",
            )

        if conversation["member_role"] == "owner":
            raise HTTPException(
                status_code=400,
                detail="Transfer group ownership before leaving.",
            )

        conn.execute(
            """
            DELETE FROM chat_members
            WHERE conversation_id = %s
              AND username = %s
            """,
            (conversation_id, username),
        )

        return {
            "conversation_id": conversation_id,
            "left": True,
        }


class TransferOwnershipRequest(BaseModel):
    new_owner_username: str = Field(min_length=5, max_length=30)


@router.post("/{conversation_id}/transfer-ownership")
def transfer_group_ownership(
    conversation_id: int,
    request: TransferOwnershipRequest,
    user: CurrentUser,
) -> dict[str, Any]:
    """Transfer group ownership to an existing member."""
    current_owner = user["username"]
    new_owner = request.new_owner_username

    if current_owner == new_owner:
        raise HTTPException(
            status_code=400,
            detail="You are already the group owner.",
        )

    with get_connection() as conn:
        # Serialize membership and ownership changes.
        conn.execute(
            "SELECT pg_advisory_xact_lock(%s)",
            (conversation_id,),
        )

        conversation = require_group_owner(conn, current_owner, conversation_id)

        require_student_at_school(conn, new_owner, conversation["school_id"])

        target = conn.execute(
            """
            SELECT 1
            FROM chat_members
            WHERE conversation_id = %s
              AND username = %s
            """,
            (conversation_id, new_owner),
        ).fetchone()

        if target is None:
            raise HTTPException(
                status_code=400,
                detail="New owner must already belong to this group.",
            )

        conn.execute(
            """
            UPDATE chat_members
            SET member_role = 'member'
            WHERE conversation_id = %s AND username = %s
            """,
            (conversation_id, current_owner),
        )

        conn.execute(
            """
            UPDATE chat_members
            SET member_role = 'owner'
            WHERE conversation_id = %s AND username = %s
            """,
            (conversation_id, new_owner),
        )

        return {
            "conversation_id": conversation_id,
            "previous_owner": current_owner,
            "new_owner": new_owner,
            "transferred": True,
        }


@router.post("/{conversation_id}/socket-ticket")
def create_socket_ticket(
    conversation_id: int,
    user: CurrentUser,
) -> dict[str, Any]:
    """Issue a short-lived, conversation-scoped WebSocket ticket."""
    if user["account_status"] != "open":
        raise HTTPException(
            status_code=403,
            detail="Verified student account required.",
        )

    now = datetime.now(UTC)
    expires_at = now + timedelta(seconds=30)

    ticket_id = token_urlsafe(32)
    ticket_hash = sha256(ticket_id.encode("utf-8")).hexdigest()

    ticket = jwt.encode(
        {
            "sub": user["username"],
            "sid": str(user["session_id"]),
            "conversation_id": conversation_id,
            "type": "chat_ws",
            "jti": ticket_id,
            "iss": JWT_ISSUER,
            "aud": "smart-campus-chat",
            "iat": now,
            "exp": expires_at,
        },
        JWT_KEY,
        algorithm=JWT_ALGORITHM,
    )

    with get_connection() as conn:
        require_chat_member(conn, user["username"], conversation_id)

        conn.execute(
            """
            INSERT INTO chat_socket_tickets (
                ticket_hash,
                conversation_id,
                username,
                session_id,
                expires_at
            )
            VALUES (%s, %s, %s, %s, %s)
            """,
            (
                ticket_hash,
                conversation_id,
                user["username"],
                user["session_id"],
                expires_at,
            ),
        )

    return {
        "ticket": ticket,
        "expires_in": 30,
    }
