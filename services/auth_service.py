from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from fastapi import HTTPException
from psycopg import Connection
from psycopg.errors import UniqueViolation

from auth import (
    ACCESS_TOKEN_MINUTES,
    BEARER,
    DUMMY_HASH,
    create_session,
    hash_password,
    public_user,
    verify_password,
)
from auth_models import LoginRequest, SignupRequest
from database import get_connection
from services.institution_service import get_institution
from services.rate_limit import LOGIN_FAILURES

# account deletioon restoration (user myust log in within 30 days)
RESTORE_WINDOW = timedelta(days=30)

LOGIN_QUERY = """
    SELECT u.username, u.hashed_password, u.deleted_timestamp, u.self_deactivated, 
        s.student_id, s.first_name, s.last_names, s.account_status
    FROM Users AS u
    JOIN Students AS s ON s.username = u.username
    WHERE lower(u.username) = %s AND u.account_type = 'student'
"""

LOGIN_QUERY_FOR_UPDATE = LOGIN_QUERY + "FOR UPDATE OF u, s\n"


def _resolve_majors(
    values: list[str],
    programs: list[dict[str, Any]],
) -> tuple[list[str], str | None]:
    # program values -> stored major names, plus  degree level of the first major
    options = {program["value"]: program for program in programs}

    if any(value not in options for value in values):
        raise HTTPException(
            status_code=400,
            detail="Please choose majors from this institution's list",
        )

    majors = [options[value]["label"] for value in values]
    degree_level = options[values[0]].get("degree_level") if values else None

    return majors, degree_level


class AuthService:
    # student signup and login

    def signup(self, request: SignupRequest) -> dict:
        institution = get_institution(request.scorecard_id)
        majors, degree_level = _resolve_majors(request.majors, institution["programs"])

        password_hash = hash_password(request.password.get_secret_value())
        interests = [interest.lower().strip() for interest in request.interests]

        try:
            with get_connection() as conn:
                conn.execute(
                    """
                    INSERT INTO Users (username, account_type, hashed_password)
                    VALUES (%s, 'student', %s)""",
                    (request.username, password_hash),
                )

                conn.execute(
                    """
                    INSERT INTO Students (username, first_name, last_names,
                    dob, zipcode, latitude_approx, longitude_approx, 
                    account_status, created_at, interests)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, 'pending', CURRENT_TIMESTAMP,
                    %s)""",
                    (
                        request.username,
                        request.first_name,
                        request.last_name,
                        request.dob,
                        request.zipcode,
                        request.latitude_approx,
                        request.longitude_approx,
                        interests,
                    ),
                )

                student = conn.execute(
                    "SELECT student_id FROM Students WHERE username = %s",
                    (request.username,),
                ).fetchone()

                conn.execute(
                    "UPDATE Schools SET scorecard_id=%s "
                    "WHERE school_name=%s AND scorecard_id IS NULL",
                    (institution["id"], institution["name"]),
                )

                school = conn.execute(
                    """
                    INSERT INTO Schools (school_name, scorecard_id) VALUES (%s, %s)
                    ON CONFLICT (scorecard_id) DO UPDATE
                    SET school_name = EXCLUDED.school_name
                    RETURNING school_id""",
                    (institution["name"], institution["id"]),
                ).fetchone()

                if student is None or school is None:
                    raise HTTPException(
                        500,
                        "Account records could not be created",
                    )

                conn.execute(
                    "INSERT INTO Enrolments (student_id, school_id, majors, "
                    "minors, is_primary, degree_level) "
                    "VALUES (%s, %s, %s, %s, %s, %s)",
                    (
                        student["student_id"],
                        school["school_id"],
                        majors,
                        request.minors,
                        request.is_primary,
                        degree_level,
                    ),
                )

        except UniqueViolation as exc:
            raise HTTPException(
                status_code=409,
                detail="account details are unavailable",
            ) from exc

        return {"message": "account created, student verification is required"}

    def login(self, request: LoginRequest) -> dict:
        username = request.username.lower()
        wait = LOGIN_FAILURES.wait_for(username)

        if wait:
            raise HTTPException(
                status_code=429,
                detail="Too many failed attempts. Try again later.",
                headers={"Retry-After": str(wait)},
            )

        # Check the password before taking any row lock: argon2 is slow, and a
        # flood of wrong passwords must not hold this account's lock.
        with get_connection() as conn:
            found = conn.execute(LOGIN_QUERY, (username,)).fetchone()

        valid = verify_password(
            request.password.get_secret_value(),
            found["hashed_password"] if found else DUMMY_HASH,
        )

        if not valid or found is None:
            LOGIN_FAILURES.hit(username)
            raise HTTPException(
                status_code=401,
                detail="incorrect username or password",
                headers={"WWW-Authenticate": "Bearer"},
            )

        with get_connection() as conn:
            # re-read under the lock: the account may have changed meanwhile
            user = conn.execute(LOGIN_QUERY_FOR_UPDATE, (username,)).fetchone()

            if user is None or user["hashed_password"] != found["hashed_password"]:
                raise HTTPException(
                    status_code=401,
                    detail="incorrect username or password",
                    headers={"WWW-Authenticate": "Bearer"},
                )

            self._restore_if_deactivated(conn, user)

            if user["account_status"] == "closed":
                raise HTTPException(
                    status_code=403,
                    detail="This account is closed",
                )

            token, refresh_token = create_session(conn, user["username"])

        return {
            "access_token": token,
            "refresh_token": refresh_token,  # the router moves this into an HttpOnly cookie
            "token_type": BEARER,
            "expires_in": ACCESS_TOKEN_MINUTES * 60,
            "user": public_user(user),
        }

    @staticmethod
    def _restore_if_deactivated(conn: Connection[dict[str, Any]], user: dict[str, Any]) -> None:
        deleted_at = user["deleted_timestamp"]

        if deleted_at is None:
            return

        if not user["self_deactivated"]:
            raise HTTPException(
                status_code=403,
                detail="This account cannot be restored through login",
            )

        if datetime.now(UTC) - deleted_at > RESTORE_WINDOW:
            raise HTTPException(
                status_code=403,
                detail="This account was deleted more than 30 days ago and can't be restored",
            )

        conn.execute(
            """
            UPDATE Users
            SET deleted_timestamp = NULL, self_deactivated = FALSE
            WHERE username = %s
            """,
            (user["username"],),
        )
        conn.execute(
            "UPDATE Students SET deleted_timestamp = NULL WHERE student_id = %s",
            (user["student_id"],),
        )

    def logout(self, session_id: UUID, username: str) -> None:
        # revoke login without affecting user's other sessions, if any
        with get_connection() as conn:
            conn.execute(
                """
                UPDATE Auth_sessions SET revoked_at = CURRENT_TIMESTAMP
                WHERE session_id = %s AND username = %s
                """,
                (session_id, username),
            )
