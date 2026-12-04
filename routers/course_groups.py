"""Authenticated API for automatic course-based study groups."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from psycopg import Connection
from pydantic import BaseModel, Field, StrictBool

from auth import get_current_user
from database import get_connection
from services.course_group_membership import (
    lock_course_grouping,
    remove_course_interest,
    set_course_auto_join,
    set_grouping_preference,
    synchronize_course_group,
)
from services.course_grouping import (
    add_course_interest,
    get_grouping_preference,
    list_course_interests,
    require_available_course,
    require_grouping_student,
)

router = APIRouter(tags=["Automatic Study Groups"])

CurrentUser = Annotated[dict[str, Any], Depends(get_current_user)]


class GroupingPreferenceRequest(BaseModel):
    enabled: StrictBool


class CourseInterestRequest(BaseModel):
    course_id: int = Field(gt=0, le=2147483647)


@router.get("/course-grouping/preferences")
def get_preferences(user: CurrentUser) -> dict[str, bool]:
    with get_connection() as conn:
        enabled = get_grouping_preference(conn, user["student_id"])

    return {"enabled": enabled}


@router.put("/course-grouping/preferences")
def update_preferences(
    request: GroupingPreferenceRequest,
    user: CurrentUser,
) -> dict[str, bool]:
    with get_connection() as conn:
        enabled = set_grouping_preference(conn, user["student_id"], request.enabled)

    return {"enabled": enabled}


@router.get("/course-interests")
def get_course_interests(
    user: CurrentUser,
) -> list[dict[str, Any]]:
    with get_connection() as conn:
        return list_course_interests(conn, user["student_id"])


@router.post("/course-interests")
def create_course_interest(
    request: CourseInterestRequest,
    user: CurrentUser,
) -> dict[str, Any]:
    student_id = user["student_id"]

    with get_connection() as conn:
        lock_course_grouping(conn)

        course = require_available_course(conn, student_id, request.course_id)

        created = add_course_interest(conn, student_id, request.course_id)

        synchronize_course_group(conn, course["school_id"], request.course_id)

    return {
        "course_id": request.course_id,
        "created": created,
    }


@router.delete("/course-interests/{course_id}")
def delete_course_interest(
    course_id: int,
    user: CurrentUser,
) -> dict[str, bool]:
    with get_connection() as conn:
        removed = remove_course_interest(conn, user["student_id"], course_id)

    return {"removed": removed}


@router.get("/study-groups")
def list_study_groups(
    user: CurrentUser,
) -> list[dict[str, Any]]:
    with get_connection() as conn:
        require_grouping_student(conn, user["student_id"])

        rows = conn.execute(
            """
            SELECT g.group_id,
                   g.group_name,
                   m.course_id,
                   m.school_id,
                   m.conversation_id,
                   c.course_code,
                   c.course_number,
                   c.course_name
            FROM course_study_groups m
            JOIN groups g
              ON g.group_id = m.group_id
            JOIN courses c
              ON c.course_id = m.course_id
            JOIN student_course_interests i
              ON i.course_id = m.course_id
            JOIN students s
              ON s.student_id = i.student_id
            JOIN student_course_grouping_preferences p
              ON p.student_id = s.student_id
            JOIN enrolments e
              ON e.student_id = s.student_id
             AND e.school_id = m.school_id
            JOIN memberships gm
              ON gm.group_id = m.group_id
             AND gm.username = s.username
            JOIN chat_members cm
              ON cm.conversation_id = m.conversation_id
             AND cm.username = s.username
            WHERE s.student_id = %s
              AND p.enabled = TRUE
              AND i.auto_join_allowed = TRUE
              AND gm.membership_status = 'active'
            ORDER BY g.group_name, g.group_id
            """,
            (user["student_id"],),
        ).fetchall()

        return list(rows)


def _require_group_interest(
    conn: Connection[dict[str, Any]],
    student_id: int,
    group_id: int,
) -> int:
    row = conn.execute(
        """
        SELECT m.course_id
        FROM course_study_groups m
        JOIN student_course_interests i
          ON i.course_id = m.course_id
        JOIN enrolments e
          ON e.student_id = i.student_id
         AND e.school_id = m.school_id
        WHERE m.group_id = %s
          AND i.student_id = %s
        """,
        (group_id, student_id),
    ).fetchone()

    if row is None:
        raise HTTPException(
            status_code=404,
            detail="Study group not found.",
        )

    return int(row["course_id"])


@router.post("/study-groups/{group_id}/leave")
def leave_study_group(
    group_id: int,
    user: CurrentUser,
) -> dict[str, bool]:
    student_id = user["student_id"]

    with get_connection() as conn:
        lock_course_grouping(conn)
        require_grouping_student(conn, student_id)

        course_id = _require_group_interest(conn, student_id, group_id)

        set_course_auto_join(conn, student_id, course_id, False)

    return {"left": True}


@router.post("/study-groups/{group_id}/rejoin")
def rejoin_study_group(
    group_id: int,
    user: CurrentUser,
) -> dict[str, bool]:
    student_id = user["student_id"]

    with get_connection() as conn:
        lock_course_grouping(conn)

        if not get_grouping_preference(conn, student_id):
            raise HTTPException(
                status_code=409,
                detail="Enable automatic grouping before rejoining.",
            )

        course_id = _require_group_interest(conn, student_id, group_id)

        set_course_auto_join(conn, student_id, course_id, True)

    return {"rejoined": True}
