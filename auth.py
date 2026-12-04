# based on https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/

import hashlib
import os
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any
from uuid import UUID, uuid4

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from psycopg import Connection
from pwdlib import PasswordHash

from database import get_connection

JWT_KEY = os.environ.get("JWT_KEY", "")
if len(JWT_KEY.encode("utf-8")) < 32:  # less than 32 bytes - invalid
    raise RuntimeError("JWT_KEY isn't set to a generated secret")

JWT_ISSUER = "smart-campus-assistant"
JWT_AUDIENCE = "smart-campus-api"

# JWT access token lifetime: 15 mins (browser renews it using the refresh cookie)
ACCESS_TOKEN_MINUTES = 15
# a login lasts this long from sign-in
SESSION_HOURS = 6
REFRESH_COOKIE = "sca_refresh"
# an already-rotated refresh token seen again within this time is a two-tab race
REFRESH_REUSE_GRACE = timedelta(seconds=10)
JWT_ALGORITHM = "HS256"

BEARER = "bearer"

password_hash = PasswordHash.recommended()

# helps prevent timing attacks with nonexistent usernames
# by running pasword verification every time => reduces login timing differences
DUMMY_HASH = password_hash.hash("fake-Password_123")
bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, stored_hash: str) -> bool:
    return password_hash.verify(password, stored_hash)


def hash_token(token: str) -> str:
    # refresh/reset tokens are long random strings, so a plain SHA-256 is enough (only hash stored)
    return hashlib.sha256(token.encode()).hexdigest()


def _access_token(username: str, session_id: UUID, now: datetime, session_end: datetime) -> str:
    return jwt.encode(
        {
            "sub": username,
            "sid": str(session_id),
            "type": "access",
            "iss": JWT_ISSUER,
            "aud": JWT_AUDIENCE,
            "iat": now,  # issued at
            # never outlives the session
            "exp": min(now + timedelta(minutes=ACCESS_TOKEN_MINUTES), session_end),
        },
        JWT_KEY,
        algorithm=JWT_ALGORITHM,
    )


def create_session(
    conn: Connection[dict[str, Any]],
    username: str,
) -> tuple[str, str]:
    # insert a session using caller's transaction, return (access JWT, refresh token)
    session_id = uuid4()
    now = datetime.now(UTC)
    expires_at = now + timedelta(hours=SESSION_HOURS)
    refresh_token = secrets.token_urlsafe(48)

    # drop sessions expired for more than 1d to prevent table size from constantly growing
    conn.execute(
        "DELETE FROM Auth_sessions WHERE expires_at < CURRENT_TIMESTAMP - INTERVAL '1 day'"
    )

    conn.execute(
        "INSERT INTO Auth_sessions (session_id, username, expires_at, refresh_hash, "
        "refresh_rotated_at) VALUES (%s,%s,%s,%s,%s)",
        (session_id, username, expires_at, hash_token(refresh_token), now),
    )

    return _access_token(username, session_id, now, expires_at), refresh_token


def rotate_session(
    conn: Connection[dict[str, Any]],
    refresh_token: str,
) -> tuple[str, str | None] | None:
    # swap a valid refresh token for a new access JWT + new refresh token
    # (None as the 2nd item => a concurrent request already rotated it, keep the cookie it got)
    digest = hash_token(refresh_token)
    now = datetime.now(UTC)

    row = conn.execute(
        """
        SELECT a.session_id, a.username, a.expires_at, a.refresh_hash, a.refresh_rotated_at
        FROM Auth_sessions AS a
        JOIN Users AS u ON u.username = a.username
        WHERE (a.refresh_hash = %s OR a.prev_refresh_hash = %s) AND a.revoked_at IS NULL 
            AND a.expires_at > CURRENT_TIMESTAMP
            AND u.deleted_timestamp IS NULL
        FOR UPDATE OF a
        """,
        (digest, digest),
    ).fetchone()

    if row is None:
        return None

    if row["refresh_hash"] != digest:  # an older (already rotated) token
        if now - row["refresh_rotated_at"] <= REFRESH_REUSE_GRACE:
            return _access_token(row["username"], row["session_id"], now, row["expires_at"]), None

        # replayed long after rotation: assume it'S stolen, end the whole session
        conn.execute(
            "UPDATE Auth_sessions SET revoked_at = CURRENT_TIMESTAMP WHERE session_id = %s",
            (row["session_id"],),
        )
        return None

    new_token = secrets.token_urlsafe(48)
    conn.execute(
        """
        UPDATE Auth_sessions
        SET prev_refresh_hash = refresh_hash, refresh_hash = %s, refresh_rotated_at = %s
        WHERE session_id = %s
        """,
        (hash_token(new_token), now, row["session_id"]),
    )

    return _access_token(row["username"], row["session_id"], now, row["expires_at"]), new_token


def get_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer),  # get bearer token
    ],
) -> dict:
    # validate the JWT, active session, and current student account
    unauthorized = HTTPException(
        status_code=401,
        detail="Authentication required",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if credentials is None:
        raise unauthorized

    try:  # check JWT token details
        claims = jwt.decode(
            credentials.credentials,
            JWT_KEY,
            algorithms=[JWT_ALGORITHM],
            issuer=JWT_ISSUER,
            audience=JWT_AUDIENCE,
            options={"require": ["sub", "sid", "type", "iss", "aud", "iat", "exp"]},
        )

        if claims["type"] != "access" or not isinstance(claims["sub"], str):
            raise jwt.InvalidTokenError("invalid token claims")

        session_id = UUID(claims["sid"])
    except (  # invalid token values
        jwt.InvalidTokenError,
        ValueError,
        TypeError,
        AttributeError,
    ) as exc:
        raise unauthorized from exc

    with get_connection() as conn:
        user = conn.execute(
            """
            SELECT
                u.username, u.account_type,
                s.student_id, s.first_name, s.last_names, s.account_status,
                a.session_id
            FROM Auth_sessions AS a
            JOIN users AS u ON u.username = a.username
            JOIN students AS s ON s.username = u.username
            WHERE a.session_id = %s
              AND u.username = %s
              AND a.revoked_at IS NULL
              AND a.expires_at > CURRENT_TIMESTAMP
              AND u.account_type = 'student'
              AND u.deleted_timestamp IS NULL AND s.deleted_timestamp IS NULL
              AND s.account_status <> 'closed'
            """,
            (session_id, claims["sub"]),
        ).fetchone()

    if user is None:  # invalid JWT session or account
        raise unauthorized

    return user


def require_student_owner(
    student_id: int,
    user: Annotated[dict, Depends(get_current_user)],
) -> dict:
    # only allow to the student's own data
    if user["student_id"] != student_id:
        raise HTTPException(status_code=403, detail="Access denied")
    return user


def require_open_student(
    user: Annotated[dict, Depends(get_current_user)],
) -> dict:
    # require student verification
    if user["account_status"] != "open":
        raise HTTPException(status_code=403, detail="verified student account required")
    return user


def public_user(user: dict) -> dict:
    # build frontend user object w/o password or session fields
    return {
        "id": user["student_id"],
        "username": user["username"],
        "name": f"{user['first_name']} {user['last_names']}",
        "account_status": user["account_status"],
    }


def get_admin_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer),
    ],
) -> dict:
    unauthorized = HTTPException(
        status_code=401,
        detail="Administrator authentication required",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if credentials is None:
        raise unauthorized

    try:
        claims = jwt.decode(
            credentials.credentials,
            JWT_KEY,
            algorithms=[JWT_ALGORITHM],
            issuer=JWT_ISSUER,
            audience=JWT_AUDIENCE,
            options={"require": ["sub", "sid", "type", "iss", "aud", "iat", "exp"]},
        )

        if claims["type"] != "access":
            raise jwt.InvalidTokenError("Invalid token type")

        session_id = UUID(claims["sid"])
    except (jwt.InvalidTokenError, ValueError, TypeError, AttributeError) as exc:
        raise unauthorized from exc

    with get_connection() as conn:
        user = conn.execute(
            """
            SELECT u.username
            FROM Users u
            JOIN Auth_sessions a ON a.username = u.username
            WHERE a.session_id = %s
              AND u.username = %s AND u.account_type = 'admin' AND u.deleted_timestamp IS NULL
              AND a.revoked_at IS NULL AND a.expires_at > CURRENT_TIMESTAMP
            """,
            (session_id, claims["sub"]),
        ).fetchone()

    if user is None:
        raise unauthorized

    return user
