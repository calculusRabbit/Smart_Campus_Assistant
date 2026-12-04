"""Consent and structured course interests for automatic study groups."""

from typing import Any

from fastapi import HTTPException
from psycopg import Connection


def require_grouping_student(
    conn: Connection[dict[str, Any]],
    student_id: int,
) -> None:
    """Require a verified, active student account."""
    row = conn.execute(
        """
        SELECT 1
        FROM students s
        JOIN users u ON u.username = s.username
        WHERE s.student_id = %s
          AND u.account_type = 'student'
          AND u.deleted_timestamp IS NULL
          AND NOT u.self_deactivated
          AND s.deleted_timestamp IS NULL
          AND s.account_status = 'open'
        """,
        (student_id,),
    ).fetchone()

    if row is None:
        raise HTTPException(
            status_code=403,
            detail="Verified student account required.",
        )


def require_available_course(
    conn: Connection[dict[str, Any]],
    student_id: int,
    course_id: int,
) -> dict[str, Any]:
    """Require a course belonging to an enrolled university."""
    require_grouping_student(conn, student_id)

    row = conn.execute(
        """
        SELECT c.course_id,
               c.course_code,
               c.course_number,
               c.course_name,
               c.department_id,
               d.school_id
        FROM courses c
        JOIN departments d
          ON d.department_id = c.department_id
        JOIN enrolments e
          ON e.school_id = d.school_id
        WHERE c.course_id = %s
          AND e.student_id = %s
        """,
        (course_id, student_id),
    ).fetchone()

    if row is None:
        raise HTTPException(
            status_code=404,
            detail="Course not available at your university.",
        )

    return dict(row)


def get_grouping_preference(
    conn: Connection[dict[str, Any]],
    student_id: int,
) -> bool:
    """Return explicit consent, defaulting to disabled."""
    require_grouping_student(conn, student_id)

    row = conn.execute(
        """
        SELECT enabled
        FROM student_course_grouping_preferences
        WHERE student_id = %s
        """,
        (student_id,),
    ).fetchone()

    return row is not None and row["enabled"] is True


def list_course_interests(
    conn: Connection[dict[str, Any]],
    student_id: int,
) -> list[dict[str, Any]]:
    """List course interests at the student's enrolled universities."""
    require_grouping_student(conn, student_id)

    rows = conn.execute(
        """
        SELECT c.course_id,
               c.course_code,
               c.course_number,
               c.course_name,
               d.school_id,
               i.auto_join_allowed,
               i.created_at,
               i.updated_at
        FROM student_course_interests i
        JOIN courses c ON c.course_id = i.course_id
        JOIN departments d ON d.department_id = c.department_id
        JOIN enrolments e
          ON e.student_id = i.student_id
         AND e.school_id = d.school_id
        WHERE i.student_id = %s
        ORDER BY c.course_code, c.course_number, c.course_id
        """,
        (student_id,),
    ).fetchall()

    return list(rows)


def add_course_interest(
    conn: Connection[dict[str, Any]],
    student_id: int,
    course_id: int,
) -> bool:
    """Add an interest without resetting existing rejoin preferences."""
    require_available_course(conn, student_id, course_id)

    cursor = conn.execute(
        """
        INSERT INTO student_course_interests (
            student_id,
            course_id
        )
        VALUES (%s, %s)
        ON CONFLICT (student_id, course_id)
        DO NOTHING
        """,
        (student_id, course_id),
    )

    return cursor.rowcount == 1


def list_eligible_course_students(
    conn: Connection[dict[str, Any]],
    school_id: int,
    course_id: int,
) -> list[dict[str, Any]]:
    """Return eligible students interested in the same university course."""
    rows = conn.execute(
        """
        SELECT s.student_id,
               s.username
        FROM student_course_interests i
        JOIN students s
          ON s.student_id = i.student_id
        JOIN users u
          ON u.username = s.username
        JOIN student_course_grouping_preferences p
          ON p.student_id = s.student_id
        JOIN courses c
          ON c.course_id = i.course_id
        JOIN departments d
          ON d.department_id = c.department_id
        JOIN enrolments e
          ON e.student_id = s.student_id
         AND e.school_id = d.school_id
        WHERE i.course_id = %s
          AND d.school_id = %s
          AND u.account_type = 'student'
          AND u.deleted_timestamp IS NULL
          AND NOT u.self_deactivated
          AND s.deleted_timestamp IS NULL
          AND s.account_status = 'open'
          AND p.enabled = TRUE
          AND i.auto_join_allowed = TRUE
        ORDER BY s.student_id
        """,
        (course_id, school_id),
    ).fetchall()

    return list(rows)


def has_minimum_course_members(
    conn: Connection[dict[str, Any]],
    school_id: int,
    course_id: int,
) -> bool:
    """Return whether a course has enough eligible students for a group."""
    eligible_students = list_eligible_course_students(
        conn,
        school_id,
        course_id,
    )

    return len(eligible_students) >= 2
