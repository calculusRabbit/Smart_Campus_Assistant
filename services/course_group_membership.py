"""Transactional membership management for automatic course study groups."""

from typing import Any

from psycopg import Connection

from services.course_grouping import (
    list_eligible_course_students,
    require_available_course,
    require_grouping_student,
)


def lock_course_grouping(
    conn: Connection[dict[str, Any]],
) -> None:
    """Serialize automatic grouping mutations within a transaction."""
    conn.execute(
        """
        SELECT pg_advisory_xact_lock(
            hashtextextended('automatic-course-grouping:v1', 0)
        )
        """
    )


def get_course_study_group(
    conn: Connection[dict[str, Any]],
    school_id: int,
    course_id: int,
) -> dict[str, Any] | None:
    """Retrieve the existing system-managed course group."""
    row = conn.execute(
        """
        SELECT school_id, course_id, group_id, conversation_id
        FROM course_study_groups
        WHERE school_id = %s AND course_id = %s
        """,
        (school_id, course_id),
    ).fetchone()

    return dict(row) if row is not None else None


def create_course_study_group(
    conn: Connection[dict[str, Any]],
    school_id: int,
    course_id: int,
) -> dict[str, Any] | None:
    """Create one study group when at least two students qualify."""
    lock_course_grouping(conn)

    existing = get_course_study_group(conn, school_id, course_id)

    if existing is not None:
        return existing

    eligible = list_eligible_course_students(conn, school_id, course_id)

    if len(eligible) < 2:
        return None

    course = conn.execute(
        """
        SELECT c.course_code, c.course_number,
               c.department_id
        FROM courses c
        JOIN departments d
          ON d.department_id = c.department_id
        WHERE c.course_id = %s AND d.school_id = %s
        """,
        (course_id, school_id),
    ).fetchone()

    if course is None:
        return None

    name = (f"{course['course_code']} {course['course_number']} Study Group")[:75]

    group = conn.execute(
        """
        INSERT INTO groups (
            group_name, group_type, group_description,
            school_id, department_id,
            source, source_id
        )
        VALUES (
            %s, 'class', %s, %s, %s,
            'automatic-course-grouping', %s
        )
        RETURNING group_id
        """,
        (
            name,
            "Automatically managed course study group.",
            school_id,
            course["department_id"],
            f"{school_id}:{course_id}",
        ),
    ).fetchone()

    if group is None:
        raise RuntimeError("Study group creation failed")

    conversation = conn.execute(
        """
        INSERT INTO chat_conversations (
            school_id, conversation_type,
            conversation_name, created_by
        )
        VALUES (%s, 'group', %s, %s)
        RETURNING conversation_id
        """,
        (school_id, name, eligible[0]["username"]),
    ).fetchone()

    if conversation is None:
        raise RuntimeError("Study group chat creation failed")

    mapping = conn.execute(
        """
        INSERT INTO course_study_groups (
            school_id, course_id, department_id,
            group_id, conversation_id
        )
        VALUES (%s, %s, %s, %s, %s)
        RETURNING school_id, course_id,
                  group_id, conversation_id
        """,
        (
            school_id,
            course_id,
            course["department_id"],
            group["group_id"],
            conversation["conversation_id"],
        ),
    ).fetchone()

    if mapping is None:
        raise RuntimeError("Study group mapping failed")

    return dict(mapping)


def synchronize_course_group(
    conn: Connection[dict[str, Any]],
    school_id: int,
    course_id: int,
) -> dict[str, Any] | None:
    """Synchronize university and chat membership with eligibility."""
    lock_course_grouping(conn)

    group = create_course_study_group(conn, school_id, course_id)

    if group is None:
        return None

    eligible = list_eligible_course_students(conn, school_id, course_id)

    usernames = [row["username"] for row in eligible]

    group_id = group["group_id"]
    conversation_id = group["conversation_id"]

    conn.execute(
        """
        DELETE FROM chat_members
        WHERE conversation_id = %s
          AND NOT (username = ANY(%s::text[]))
        """,
        (conversation_id, usernames),
    )

    conn.execute(
        """
        UPDATE memberships
        SET membership_status = 'cancelled',
            membership_end = CURRENT_TIMESTAMP
        WHERE group_id = %s
          AND membership_status = 'active'
          AND NOT (username = ANY(%s::text[]))
        """,
        (group_id, usernames),
    )

    for username in usernames:
        conn.execute(
            """
            INSERT INTO memberships (
                username, group_id, membership_status
            )
            VALUES (%s, %s, 'active')
            ON CONFLICT (username, group_id)
            DO UPDATE SET
                membership_status = 'active',
                membership_end = NULL
            """,
            (username, group_id),
        )

        conn.execute(
            """
            INSERT INTO chat_members (
                conversation_id, username, member_role
            )
            VALUES (%s, %s, 'member')
            ON CONFLICT (conversation_id, username)
            DO UPDATE SET member_role = 'member'
            """,
            (conversation_id, username),
        )

    return group


def set_grouping_preference(
    conn: Connection[dict[str, Any]],
    student_id: int,
    enabled: bool,
) -> bool:
    """Update consent and synchronize affected study groups."""
    lock_course_grouping(conn)
    require_grouping_student(conn, student_id)

    conn.execute(
        """
        INSERT INTO student_course_grouping_preferences (
            student_id, enabled
        )
        VALUES (%s, %s)
        ON CONFLICT (student_id)
        DO UPDATE SET
            enabled = EXCLUDED.enabled,
            updated_at = CURRENT_TIMESTAMP
        """,
        (student_id, enabled),
    )

    courses = conn.execute(
        """
        SELECT DISTINCT c.course_id, d.school_id
        FROM student_course_interests i
        JOIN courses c ON c.course_id = i.course_id
        JOIN departments d
          ON d.department_id = c.department_id
        WHERE i.student_id = %s
          AND d.school_id IS NOT NULL
        ORDER BY d.school_id, c.course_id
        """,
        (student_id,),
    ).fetchall()

    for course in courses:
        synchronize_course_group(conn, course["school_id"], course["course_id"])

    return enabled


def remove_course_interest(
    conn: Connection[dict[str, Any]],
    student_id: int,
    course_id: int,
) -> bool:
    """Remove an interest and revoke associated group membership."""
    lock_course_grouping(conn)
    require_grouping_student(conn, student_id)

    row = conn.execute(
        """
        SELECT d.school_id
        FROM student_course_interests i
        JOIN courses c ON c.course_id = i.course_id
        JOIN departments d
          ON d.department_id = c.department_id
        WHERE i.student_id = %s AND i.course_id = %s
        """,
        (student_id, course_id),
    ).fetchone()

    if row is None:
        return False

    conn.execute(
        """
        DELETE FROM student_course_interests
        WHERE student_id = %s AND course_id = %s
        """,
        (student_id, course_id),
    )

    if row["school_id"] is not None:
        synchronize_course_group(conn, row["school_id"], course_id)

    return True


def set_course_auto_join(
    conn: Connection[dict[str, Any]],
    student_id: int,
    course_id: int,
    allowed: bool,
) -> bool:
    """Explicitly leave or permit rejoining a course study group."""
    lock_course_grouping(conn)
    require_grouping_student(conn, student_id)

    if allowed:
        require_available_course(conn, student_id, course_id)

    row = conn.execute(
        """
        UPDATE student_course_interests
        SET auto_join_allowed = %s,
            updated_at = CURRENT_TIMESTAMP
        WHERE student_id = %s AND course_id = %s
        RETURNING course_id
        """,
        (allowed, student_id, course_id),
    ).fetchone()

    if row is None:
        return False

    course = conn.execute(
        """
        SELECT d.school_id
        FROM courses c
        JOIN departments d
          ON d.department_id = c.department_id
        WHERE c.course_id = %s
        """,
        (course_id,),
    ).fetchone()

    if course is not None and course["school_id"] is not None:
        synchronize_course_group(conn, course["school_id"], course_id)

    return True
