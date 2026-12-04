import logging
import os
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import HTTPException

from auth import hash_password, hash_token, verify_password
from database import get_connection
from services.mailer import send_mail
from services.rate_limit import LOGIN_CAPTCHA_USER, LOGIN_FAILURES

RESET_MINUTES = 30
FRONTEND_ORIGIN = os.environ.get("FRONTEND_ORIGIN", "http://localhost:5173").rstrip("/")

logger = logging.getLogger(__name__)


def start_reset(username: str) -> tuple[str, str] | None:
    # (verified .edu address, token) for an active student with a verified .edu address
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT u.username, s.edu_email FROM Users AS u
            JOIN Students AS s ON s.username = u.username
            WHERE lower(u.username) = lower(%s) AND u.account_type = 'student'
              AND u.deleted_timestamp IS NULL AND s.deleted_timestamp IS NULL
              AND s.edu_email IS NOT NULL
            """,
            (username,),
        ).fetchone()

        if row is None:
            return None

        token = secrets.token_urlsafe(32)
        conn.execute(
            """
            INSERT INTO Password_resets (token_hash, username, expires_at) VALUES (%s, %s, %s)
            ON CONFLICT (username) DO UPDATE
            SET token_hash = EXCLUDED.token_hash, expires_at = EXCLUDED.expires_at
            """,
            (
                hash_token(token),
                row["username"],
                datetime.now(UTC) + timedelta(minutes=RESET_MINUTES),
            ),
        )

    return row["edu_email"], token


def send_reset_email(edu_email: str, token: str) -> None:
    # runs after the response is sent, so the reply doesn't reveal whether the account exists
    # the token is in the URL, so it isn't sent to servers or written to logs
    try:
        send_mail(
            edu_email,
            "Reset your Smart Campus password",
            f"Open this link within {RESET_MINUTES} minutes to choose a new password:\n"
            f"{FRONTEND_ORIGIN}/reset-password#token={token}\n\n"
            "If you didn't ask for this, you can ignore this email.",
        )
    except HTTPException:
        logger.warning("password reset email could not be sent")


def confirm_reset(token: str, new_password: str) -> None:
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT username FROM Password_resets
            WHERE token_hash = %s AND expires_at > CURRENT_TIMESTAMP
            FOR UPDATE
            """,
            (hash_token(token),),
        ).fetchone()

        if row is None:
            raise HTTPException(400, "This reset link is invalid or has expired")

        username = row["username"]
        conn.execute(
            "UPDATE Users SET hashed_password = %s WHERE username = %s",
            (hash_password(new_password), username),
        )
        conn.execute("DELETE FROM Password_resets WHERE username = %s", (username,))
        # log out everywhere, including anyone who knew the old password
        conn.execute(
            "UPDATE Auth_sessions SET revoked_at = CURRENT_TIMESTAMP "
            "WHERE username = %s AND revoked_at IS NULL",
            (username,),
        )

    LOGIN_FAILURES.clear(username.lower())
    LOGIN_CAPTCHA_USER.clear(username.lower())


def change_password(username: str, session_id: UUID, current: str, new: str) -> None:
    key = f"change:{username}"
    wait = LOGIN_FAILURES.wait_for(key)

    if wait:
        raise HTTPException(
            429,
            "Too many failed attempts. Try again later.",
            headers={"Retry-After": str(wait)},
        )

    if new == current:
        raise HTTPException(400, "Choose a password different from your current one")

    with get_connection() as conn:
        account = conn.execute(
            """
            SELECT hashed_password FROM Users WHERE username = %s AND deleted_timestamp IS NULL
            FOR UPDATE""",
            (username,),
        ).fetchone()

        if account is None or not verify_password(current, account["hashed_password"]):
            LOGIN_FAILURES.hit(key)
            raise HTTPException(403, "Current password is incorrect")

        conn.execute(
            "UPDATE Users SET hashed_password = %s WHERE username = %s",
            (hash_password(new), username),
        )
        # sign out every other device, keep this one
        conn.execute(
            "UPDATE Auth_sessions SET revoked_at = CURRENT_TIMESTAMP "
            "WHERE username = %s AND session_id <> %s AND revoked_at IS NULL",
            (username, session_id),
        )
