"""Database integration tests for automatic course study groups."""

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi import HTTPException
from psycopg import Connection

from database import get_connection
from services.chat_service import (
    require_chat_member,
    require_group_owner,
)
from services.course_group_membership import (
    get_course_study_group,
    lock_course_grouping,
    remove_course_interest,
    set_course_auto_join,
    set_grouping_preference,
    synchronize_course_group,
)
from services.course_grouping import (
    add_course_interest,
    get_grouping_preference,
    list_eligible_course_students,
    require_available_course,
)

FIXTURE_SQL = """
-- Fictional universities.

INSERT INTO schools (school_id, school_name)
VALUES
    (9101, 'Course Group Test University A'),
    (9102, 'Course Group Test University B');

-- Fictional departments.

INSERT INTO departments (
    department_id,
    school_id,
    department_name,
    department_code
)
VALUES
    (9201, 9101, 'Computer Science', 'CS'),
    (9202, 9102, 'Computer Science', 'CS');

-- Fictional academic sessions.

INSERT INTO sessions (
    session_id,
    school_id,
    session_name,
    academic_year,
    session_start,
    session_end
)
VALUES
    (9301, 9101, 'Fall', 2026, '2026-08-17', '2026-12-18'),
    (9302, 9102, 'Fall', 2026, '2026-08-17', '2026-12-18');

-- Fictional courses.

INSERT INTO courses (
    course_id,
    department_id,
    course_code,
    course_number,
    course_name,
    course_credits
)
VALUES
    (9401, 9201, 'CS', '101', 'Programming', 3),
    (9402, 9201, 'CS', '201', 'Data Structures', 3),
    (9403, 9202, 'CS', '101', 'Programming', 3);

-- Non-login fixture accounts.
-- Password placeholders are intentionally unusable.

INSERT INTO users (
    username,
    account_type,
    hashed_password
)
VALUES
    ('cgteststudent01', 'student', 'FIXTURE_NO_LOGIN'),
    ('cgteststudent02', 'student', 'FIXTURE_NO_LOGIN'),
    ('cgteststudent03', 'student', 'FIXTURE_NO_LOGIN'),
    ('cgteststudent04', 'student', 'FIXTURE_NO_LOGIN'),
    ('cgteststudent05', 'student', 'FIXTURE_NO_LOGIN'),
    ('cgteststudent06', 'student', 'FIXTURE_NO_LOGIN');

-- Fictional student profiles.

INSERT INTO students (
    student_id,
    username,
    first_name,
    last_names,
    dob,
    zipcode,
    account_status,
    interests
)
VALUES
    (9501, 'cgteststudent01', 'Student', 'Alpha',
        '2002-01-01', '67260', 'open', ARRAY['coding']),
    (9502, 'cgteststudent02', 'Student', 'Beta',
        '2002-01-01', '67260', 'open', ARRAY['coding']),
    (9503, 'cgteststudent03', 'Student', 'Gamma',
        '2002-01-01', '67260', 'open', ARRAY['coding']),
    (9504, 'cgteststudent04', 'Student', 'Delta',
        '2002-01-01', '67260', 'open', ARRAY['coding']),
    (9505, 'cgteststudent05', 'Student', 'Epsilon',
        '2002-01-01', '67260', 'closed', ARRAY['coding']),
    (9506, 'cgteststudent06', 'Student', 'Zeta',
        '2002-01-01', '67260', 'open', ARRAY['coding']);

-- University enrolments.

INSERT INTO enrolments (
    student_id,
    school_id,
    first_semester,
    majors,
    degree_level
)
VALUES
    (9501, 9101, 9301, ARRAY['Computer Science'], 'Bachelor'),
    (9502, 9101, 9301, ARRAY['Computer Science'], 'Bachelor'),
    (9503, 9101, 9301, ARRAY['Computer Science'], 'Bachelor'),
    (9504, 9102, 9302, ARRAY['Computer Science'], 'Bachelor'),
    (9505, 9101, 9301, ARRAY['Computer Science'], 'Bachelor'),
    (9506, 9101, 9301, ARRAY['Computer Science'], 'Bachelor');

-- Explicit grouping preferences.

INSERT INTO student_course_grouping_preferences (
    student_id,
    enabled
)
VALUES
    (9501, TRUE),
    (9502, TRUE),
    (9504, TRUE),
    (9505, TRUE),
    (9506, TRUE);

-- Student 9503 uses the default disabled preference.

INSERT INTO student_course_grouping_preferences (
    student_id
)
VALUES (9503);

-- Structured course interests.

INSERT INTO student_course_interests (
    student_id,
    course_id,
    auto_join_allowed
)
VALUES
    (9501, 9401, TRUE),
    (9502, 9401, TRUE),
    (9503, 9401, TRUE),
    (9504, 9403, TRUE),
    (9505, 9401, TRUE),
    (9506, 9401, FALSE),
    (9501, 9402, TRUE);

-- Verify expected counts before committing.

DO $$
BEGIN
    IF (SELECT count(*) FROM schools WHERE school_id IN (9101, 9102)) <> 2
       OR (SELECT count(*) FROM departments WHERE department_id IN (9201, 9202)) <> 2
       OR (SELECT count(*) FROM sessions WHERE session_id IN (9301, 9302)) <> 2
       OR (SELECT count(*) FROM courses WHERE course_id BETWEEN 9401 AND 9403) <> 3
       OR (
           SELECT count(*) FROM users
           WHERE username IN (
               'cgteststudent01', 'cgteststudent02',
               'cgteststudent03', 'cgteststudent04',
               'cgteststudent05', 'cgteststudent06'
           )
       ) <> 6
       OR (SELECT count(*) FROM students WHERE student_id BETWEEN 9501 AND 9506) <> 6
       OR (SELECT count(*) FROM enrolments WHERE student_id BETWEEN 9501 AND 9506) <> 6
       OR (
           SELECT count(*)
           FROM student_course_grouping_preferences
           WHERE student_id BETWEEN 9501 AND 9506
       ) <> 6
       OR (
           SELECT count(*)
           FROM student_course_interests
           WHERE student_id BETWEEN 9501 AND 9506
       ) <> 7
    THEN
        RAISE EXCEPTION 'Unexpected fixture counts';
    END IF;
END;
$$;
"""


@pytest.fixture
def grouping_conn() -> Iterator[Connection[dict[str, Any]]]:
    """Insert fictional records and roll back every test."""
    with get_connection() as conn:
        lock_course_grouping(conn)

        try:
            conn.execute(FIXTURE_SQL, prepare=False)
            yield conn
        finally:
            conn.rollback()


def chat_members(
    conn: Connection[dict[str, Any]],
    conversation_id: int,
) -> set[str]:
    rows = conn.execute(
        """
        SELECT username
        FROM chat_members
        WHERE conversation_id = %s
        """,
        (conversation_id,),
    ).fetchall()

    return {row["username"] for row in rows}


def test_matching_eligibility(grouping_conn):
    rows = list_eligible_course_students(grouping_conn, 9101, 9401)

    assert [row["student_id"] for row in rows] == [9501, 9502]


def test_consent_default(grouping_conn):
    grouping_conn.execute(
        """
        DELETE FROM student_course_grouping_preferences
        WHERE student_id = 9503
        """
    )

    assert get_grouping_preference(grouping_conn, 9503) is False


def test_single_student_no_group(grouping_conn):
    result = synchronize_course_group(grouping_conn, 9101, 9402)

    assert result is None

    assert get_course_study_group(grouping_conn, 9101, 9402) is None


def test_group_creation(grouping_conn):
    group = synchronize_course_group(grouping_conn, 9101, 9401)

    assert group is not None

    assert chat_members(grouping_conn, group["conversation_id"]) == {
        "cgteststudent01",
        "cgteststudent02",
    }

    rows = grouping_conn.execute(
        """
        SELECT username
        FROM memberships
        WHERE group_id = %s
          AND membership_status = 'active'
        """,
        (group["group_id"],),
    ).fetchall()

    assert {row["username"] for row in rows} == {
        "cgteststudent01",
        "cgteststudent02",
    }


def test_duplicate_group_prevention(grouping_conn):
    first = synchronize_course_group(grouping_conn, 9101, 9401)

    second = synchronize_course_group(grouping_conn, 9101, 9401)

    assert first is not None
    assert first == second


def test_third_student_joins(grouping_conn):
    group = synchronize_course_group(grouping_conn, 9101, 9401)

    assert group is not None

    set_grouping_preference(grouping_conn, 9503, True)

    assert chat_members(grouping_conn, group["conversation_id"]) == {
        "cgteststudent01",
        "cgteststudent02",
        "cgteststudent03",
    }


def test_cross_university_course_denied(grouping_conn):
    with pytest.raises(HTTPException) as error:
        require_available_course(grouping_conn, 9501, 9403)

    assert error.value.status_code == 404


def test_leave_and_rejoin(grouping_conn):
    group = synchronize_course_group(grouping_conn, 9101, 9401)

    assert group is not None

    conversation_id = group["conversation_id"]

    assert set_course_auto_join(grouping_conn, 9501, 9401, False)

    assert "cgteststudent01" not in chat_members(grouping_conn, conversation_id)

    synchronize_course_group(grouping_conn, 9101, 9401)

    assert "cgteststudent01" not in chat_members(grouping_conn, conversation_id)

    assert add_course_interest(grouping_conn, 9501, 9401) is False

    synchronize_course_group(grouping_conn, 9101, 9401)

    assert "cgteststudent01" not in chat_members(grouping_conn, conversation_id)

    assert set_course_auto_join(grouping_conn, 9501, 9401, True)

    assert "cgteststudent01" in chat_members(grouping_conn, conversation_id)


def test_disable_consent_revokes_membership(grouping_conn):
    group = synchronize_course_group(grouping_conn, 9101, 9401)

    assert group is not None

    set_grouping_preference(grouping_conn, 9501, False)

    assert "cgteststudent01" not in chat_members(grouping_conn, group["conversation_id"])


def test_remove_interest_revokes_membership(grouping_conn):
    group = synchronize_course_group(grouping_conn, 9101, 9401)

    assert group is not None

    assert remove_course_interest(grouping_conn, 9501, 9401)

    assert "cgteststudent01" not in chat_members(grouping_conn, group["conversation_id"])


def test_eligible_chat_access(grouping_conn):
    group = synchronize_course_group(grouping_conn, 9101, 9401)

    assert group is not None

    require_chat_member(
        grouping_conn,
        "cgteststudent01",
        group["conversation_id"],
    )


def test_ineligible_chat_access_denied(grouping_conn):
    group = synchronize_course_group(grouping_conn, 9101, 9401)

    assert group is not None

    grouping_conn.execute(
        """
        UPDATE student_course_grouping_preferences
        SET enabled = FALSE
        WHERE student_id = 9501
        """
    )

    with pytest.raises(HTTPException) as error:
        require_chat_member(
            grouping_conn,
            "cgteststudent01",
            group["conversation_id"],
        )

    assert error.value.status_code == 404


def test_automatic_group_owner_management_denied(grouping_conn):
    group = synchronize_course_group(grouping_conn, 9101, 9401)

    assert group is not None

    with pytest.raises(HTTPException) as error:
        require_group_owner(
            grouping_conn,
            "cgteststudent01",
            group["conversation_id"],
        )

    assert error.value.status_code == 403


def test_self_deactivated_chat_access_denied(grouping_conn):
    group = synchronize_course_group(grouping_conn, 9101, 9401)

    assert group is not None

    grouping_conn.execute(
        """
        UPDATE users
        SET self_deactivated = TRUE
        WHERE username = 'cgteststudent01'
        """
    )

    with pytest.raises(HTTPException) as error:
        require_chat_member(
            grouping_conn,
            "cgteststudent01",
            group["conversation_id"],
        )

    assert error.value.status_code == 404


@pytest.fixture
def grouping_api(grouping_conn, monkeypatch):
    """Exercise HTTP routes using rollback-isolated PostgreSQL fixtures."""
    from contextlib import contextmanager

    from fastapi.testclient import TestClient

    from auth import get_current_user
    from main import app
    from routers import chat, course_groups

    current_user = {
        "student_id": 9501,
        "username": "cgteststudent01",
        "account_status": "open",
    }

    @contextmanager
    def test_connection():
        yield grouping_conn

    monkeypatch.setattr(course_groups, "get_connection", test_connection)
    monkeypatch.setattr(chat, "get_connection", test_connection)

    previous = app.dependency_overrides.copy()
    app.dependency_overrides[get_current_user] = lambda: current_user

    try:
        with TestClient(app) as client:
            yield client, current_user
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)


def test_api_preferences(grouping_api):
    client, _ = grouping_api

    response = client.get("/course-grouping/preferences")
    assert response.status_code == 200
    assert response.json() == {"enabled": True}

    response = client.put(
        "/course-grouping/preferences",
        json={"enabled": False},
    )
    assert response.status_code == 200
    assert response.json() == {"enabled": False}

    response = client.put(
        "/course-grouping/preferences",
        json={"enabled": "true"},
    )
    assert response.status_code == 422


def test_api_course_interests(grouping_api):
    client, _ = grouping_api

    response = client.get("/course-interests")
    assert response.status_code == 200

    course_ids = {item["course_id"] for item in response.json()}
    assert course_ids == {9401, 9402}

    response = client.post(
        "/course-interests",
        json={"course_id": 9401},
    )
    assert response.status_code in (200, 201)
    assert response.json()["created"] is False

    response = client.delete("/course-interests/9402")
    assert response.status_code == 200
    assert response.json()["removed"] is True

    response = client.post(
        "/course-interests",
        json={"course_id": 9402},
    )
    assert response.status_code in (200, 201)
    assert response.json()["created"] is True


def test_api_cross_university_denied(grouping_api):
    client, _ = grouping_api

    response = client.post(
        "/course-interests",
        json={"course_id": 9403},
    )
    assert response.status_code == 404


def test_api_automatic_group_creation(grouping_api):
    client, _ = grouping_api

    response = client.post(
        "/course-interests",
        json={"course_id": 9401},
    )
    assert response.status_code in (200, 201)

    response = client.get("/study-groups")
    assert response.status_code == 200

    groups = response.json()
    assert len(groups) == 1
    assert groups[0]["course_id"] == 9401


def test_api_leave_and_rejoin(grouping_api):
    client, _ = grouping_api

    response = client.post(
        "/course-interests",
        json={"course_id": 9401},
    )
    assert response.status_code in (200, 201)

    groups = client.get("/study-groups").json()
    group_id = groups[0]["group_id"]

    response = client.post(f"/study-groups/{group_id}/leave")
    assert response.status_code == 200
    assert response.json()["left"] is True
    assert client.get("/study-groups").json() == []

    response = client.post(f"/study-groups/{group_id}/rejoin")
    assert response.status_code == 200
    assert response.json()["rejoined"] is True
    assert len(client.get("/study-groups").json()) == 1


def test_api_existing_chat_leave(grouping_api):
    client, _ = grouping_api

    response = client.post(
        "/course-interests",
        json={"course_id": 9401},
    )
    assert response.status_code in (200, 201)

    group = client.get("/study-groups").json()[0]
    conversation_id = group["conversation_id"]

    response = client.delete(f"/chats/{conversation_id}/members/me")
    assert response.status_code == 200
    assert response.json()["left"] is True

    assert client.get("/study-groups").json() == []

    response = client.post(
        "/course-interests",
        json={"course_id": 9401},
    )
    assert response.status_code in (200, 201)
    assert client.get("/study-groups").json() == []


def test_api_unauthenticated(client):
    response = client.get("/course-grouping/preferences")
    assert response.status_code == 401


def test_api_closed_student(grouping_api):
    client, current_user = grouping_api

    current_user["student_id"] = 9505
    current_user["username"] = "cgteststudent05"
    current_user["account_status"] = "closed"

    response = client.get("/course-grouping/preferences")
    assert response.status_code == 403
