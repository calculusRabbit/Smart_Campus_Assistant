import hashlib
import hmac
import json
import logging
import os
import re
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID, uuid4

import httpx
from fastapi import HTTPException
from psycopg import Connection
from psycopg.errors import UniqueViolation

from auth import JWT_KEY
from database import get_connection
from services.institution_identity import (
    entity_matches,
    require_institution_email,
    resolve_identity,
)
from services.institution_service import get_institution
from services.rate_limit import (
    STUDID_CHECK_LIMIT,
    STUDID_START_LIMIT,
    KeyedLimiter,
    SlidingWindow,
)

# this is the page the user sees after completing SSO via studid
# this MUST be a HTTPS page, and so the application can't currently be the page
# TODO: after deployment, change to application HTTPS URL (preferably dynamic page)
STUDID_RETURN_URL = "https://studid.io/"

# denied manual auth reviews allowed before the student needs to contact admins
MAX_MANUAL_DENIALS = 3


# keywords that mark an email address as possibly staff or faculty
STAFF_LABELS = set(
    "hr legal payroll office president provost dean registrar "
    "admissions financialaid bursar faculty staff "
    "professor prof lecturer instructor adjunct emeritus emerita chair "
    "director manager coordinator advisor adviser counselor librarian "
    "admin administration dept department helpdesk support info contact "
    "webmaster postmaster employee employees alumni alum".split()
)

# student-only email subdomains (students.example.edu)
STUDENT_LABELS = {"student", "students", "stu", "stud"}

TITLE_PREFIX = re.compile(r"(?:dr|prof|mr|mrs|ms)[._-][a-z]")
NAME_PAIR = re.compile(r"[a-z]{2,}[._-](?:[a-z][._-])?[a-z]{2,}")

# unused due to higher possibility of false positives, but can be used later
# LETTERS_ONLY = re.compile(r"[a-z]{4,}")

OTP_KEY = hmac.new(
    JWT_KEY.encode(),
    b"enrollment-otp",
    hashlib.sha256,
).digest()


def code_hash(student_id: int, email: str, code: str) -> str:
    value = f"{student_id}|{email}|{code}".encode()
    return hmac.new(OTP_KEY, value, hashlib.sha256).hexdigest()


def staff_reasons(email: str) -> list[str]:
    # flag = needs stronger proof, not faculty/staff marking
    local, domain = email.lower().rsplit("@", 1)
    base = local.split("+", 1)[0]
    labels = set(domain.split(".")[:-2])
    tokens = set(re.split(r"[^a-z0-9]+", base)) | labels

    reasons = sorted(tokens & STAFF_LABELS)

    if TITLE_PREFIX.match(base):
        reasons.append("title prefix")

    if labels & STUDENT_LABELS:
        return reasons

    if NAME_PAIR.fullmatch(base):
        reasons.append("first.last-style name")

    # see comment at start of file: unused due to possibility of false positives
    # elif LETTERS_ONLY.fullmatch(base):
    #     reasons.append("name-only username without digits")

    return reasons


def staff_affiliation(roles: set[str]) -> bool:
    if roles & {"faculty", "staff"}:
        return True

    # student workers ("employee" + "student") are considered students
    return "employee" in roles and "student" not in roles


def school_for(
    conn: Connection[dict[str, Any]],
    student_id: int,
) -> dict[str, Any]:
    row = conn.execute(
        """
        SELECT sc.* FROM Enrolments e
        JOIN Schools sc USING (school_id)
        WHERE e.student_id = %s
        ORDER BY e.is_primary DESC, e.enrolment_id
        LIMIT 1
        """,
        (student_id,),
    ).fetchone()

    if row is None:
        raise HTTPException(400, "No institution selected")

    return row


def manual_reason(
    conn: Connection[dict[str, Any]],
    student_id: int,
    base: str,
) -> str:
    # documenting why student is in manual review
    row = conn.execute(
        """
        SELECT f.email, f.reasons, e.affiliations FROM Verification_flags f
        LEFT JOIN Student_sso_evidence e ON e.student_id = f.student_id 
            AND e.school_id = f.school_id AND e.expires_at > CURRENT_TIMESTAMP
        WHERE f.student_id = %s
        """,
        (student_id,),
    ).fetchone()

    if row is None:
        return base

    if row["affiliations"] is None:
        sso = "no SSO result"
    else:
        sso = "SSO roles: " + (", ".join(row["affiliations"]) or "none")

    return f"{base}; flagged email {row['email']} ({', '.join(row['reasons'])}); {sso}"


def require_manual(
    conn: Connection[dict[str, Any]],
    student_id: int,
    reason: str,
) -> dict[str, Any]:
    # serialise creation of pending reviews for this account
    account = conn.execute(
        """
        SELECT s.account_status, s.account_denied FROM Users u
        JOIN Students s USING (username)
        WHERE s.student_id = %s
        FOR UPDATE OF u
        """,
        (student_id,),
    ).fetchone()

    if account is None:
        raise HTTPException(404, "Student not found")

    if account["account_status"] == "open":
        raise HTTPException(409, "This account is already verified")

    if account["account_denied"] >= MAX_MANUAL_DENIALS:
        raise HTTPException(
            403,
            "Manual verification is no longer available for this account. "
            "Please contact application support.",
        )

    existing = conn.execute(
        """
        SELECT authentication_id FROM Authentications
        WHERE student_id = %s AND status = 'pending'
        ORDER BY authentication_id DESC
        LIMIT 1
        """,
        (student_id,),
    ).fetchone()

    if existing:
        conn.execute(
            """
            UPDATE Authentications SET method = 'manual', reason = %s
            WHERE authentication_id = %s
            """,
            (reason, existing["authentication_id"]),
        )
    else:
        conn.execute(
            """
            INSERT INTO Authentications (student_id, status, method, reason)
            VALUES (%s, 'pending', 'manual', %s)
            """,
            (student_id, reason),
        )

    conn.execute(
        "UPDATE Students SET account_status = 'pending' WHERE student_id = %s",
        (student_id,),
    )

    return {
        "manual_required": True,
        "message": f"Manual enrollment verification required: {reason}",
    }


def send_email(email: str, code: str) -> None:
    key = os.environ.get("MAILJET_API_KEY")
    secret = os.environ.get("MAILJET_API_SECRET")
    sender = os.environ.get("MAILJET_FROM")

    if not key or not secret or not sender:
        raise HTTPException(503, "Email delivery is not configured")

    try:
        response = httpx.post(
            "https://api.mailjet.com/v3.1/send",
            auth=(key, secret),
            json={
                "Messages": [
                    {
                        "From": {
                            "Email": sender,
                            "Name": "Smart Campus Assistant",
                        },
                        "To": [{"Email": email}],
                        "Subject": f"{code} - Your enrollment verification code",
                        "TextPart": (
                            f"Your code is {code}. It expires in five minutes. Do not share it."
                        ),
                    }
                ],
            },
            timeout=15,
        )
        response.raise_for_status()

        if response.json()["Messages"][0]["Status"] != "success":
            raise ValueError("Email rejected")
    except (
        httpx.HTTPError,
        ValueError,
        KeyError,
        IndexError,
        TypeError,
    ) as exc:
        raise HTTPException(
            503,
            "Email delivery unavailable",
        ) from exc


def _lock_account(
    conn: Connection[dict[str, Any]],
    user: dict[str, Any],
    *,
    allow_verified: bool = False,
) -> None:
    account = conn.execute(
        """
        SELECT u.username, s.account_status FROM Users u
        JOIN Students s USING (username)
        WHERE u.username = %s AND s.student_id = %s AND u.deleted_timestamp IS NULL
        FOR UPDATE OF u
        """,
        (user["username"], user["student_id"]),
    ).fetchone()

    if account is None:
        raise HTTPException(401, "Account is not active")

    if account["account_status"] in {"closed", "denied"}:
        raise HTTPException(
            403,
            "This account cannot complete automatic verification",
        )

    # a verified student can't re-run verification (since it might set to pending)
    if account["account_status"] == "open" and not allow_verified:
        raise HTTPException(409, "This account is already verified")


def _pending_manual(
    conn: Connection[dict[str, Any]],
    student_id: int,
) -> bool:
    row = conn.execute(
        """
        SELECT 1 FROM Authentications
        WHERE student_id = %s AND status = 'pending' AND method = 'manual'
        """,
        (student_id,),
    ).fetchone()

    return row is not None


def _manual_result() -> dict[str, Any]:
    return {
        "manual_required": True,
        "message": "Complete your pending manual review",
    }


def _identity(school: dict[str, Any]) -> dict[str, Any]:
    scorecard_id = school.get("scorecard_id")

    if scorecard_id is None:
        raise HTTPException(
            409,
            "Select an institution from the institution search.",
        )

    return resolve_identity(get_institution(scorecard_id))


def otp_status(
    row: dict[str, Any] | None,
) -> dict[str, Any] | None:
    if row is None:
        return None

    return {
        "email": row["email"],
        "challenge_id": (str(row["challenge_id"]) if row["challenge_id"] else None),
        "school_id": row["school_id"],
        "consumed": row["consumed"],
        "expires_at": row["expires_at"],
        "resend_available_at": (row["last_sent"] + timedelta(seconds=60)),
        "locked_until": row["locked_until"],
    }


def _sso_roles(
    conn: Connection[dict[str, Any]],
    student_id: int,
    school_id: int,
) -> set[str] | None:
    # returns roles from an unexpired SSO result, or None when SSO hasn't been completed
    row = conn.execute(
        """
        SELECT affiliations FROM Student_sso_evidence
        WHERE student_id = %s AND school_id = %s AND expires_at > CURRENT_TIMESTAMP
        """,
        (student_id, school_id),
    ).fetchone()

    return set(row["affiliations"]) if row else None


def _flag_for(
    conn: Connection[dict[str, Any]],
    student_id: int,
    school_id: int,
) -> dict[str, Any] | None:
    return conn.execute(
        """
        SELECT email, reasons FROM Verification_flags
        WHERE student_id = %s AND school_id = %s
        """,
        (student_id, school_id),
    ).fetchone()


def _flag_email(
    conn: Connection[dict[str, Any]],
    student_id: int,
    school_id: int,
    email: str,
    reasons: list[str],
) -> dict[str, Any]:
    conn.execute(
        """
        INSERT INTO Verification_flags (student_id, school_id, email, reasons)
        VALUES (%s, %s, %s, %s)
        ON CONFLICT (student_id) DO UPDATE SET
            school_id = EXCLUDED.school_id,
            email = EXCLUDED.email,
            reasons = EXCLUDED.reasons,
            created_at = CURRENT_TIMESTAMP
        """,
        (student_id, school_id, email, reasons),
    )

    return {
        "sent": False,
        "flagged": True,
        "email": email,
        "reasons": reasons,
        "manual_available": True,
        "message": (
            "This address may belong to staff or faculty, so a code alone "
            "isn't enough. Please confirm you're a student with your "
            "institution's sign-in (SSO), or use manual verification."
        ),
    }


MANUAL_ONLY_MESSAGE = (
    "Your institution's sign-in didn't confirm student status for this address, "
    "so a code alone can't verify it. Please use manual verification, "
    "or try a different .edu email address."
)


def _manual_only_result(email: str, reasons: list[str]) -> dict[str, Any]:
    # server-side rule, mirrored by the UI: no code sent to this email
    return {
        "sent": False,
        "flagged": True,
        "manual_only": True,
        "email": email,
        "reasons": reasons,
        "manual_available": True,
        "message": MANUAL_ONLY_MESSAGE,
    }


def _flag_gate(
    conn: Connection[dict[str, Any]],
    student_id: int,
    school_id: int,
    email: str,
    reasons: list[str],
    roles: set[str] | None,
) -> dict[str, Any] | None:
    # flagged email address, None means the address is cleared by SSO
    if roles is not None and "student" in roles:
        return None

    result = _flag_email(conn, student_id, school_id, email, reasons)

    if roles is None:
        # SSO not completed yet: prompt for it (manual verification stil available)
        return result

    # SSO completed without student affiliation: restrict to manual verification
    return _manual_only_result(email, reasons)


def flag_state(
    conn: Connection[dict[str, Any]],
    student_id: int,
    school_id: int,
) -> dict[str, Any] | None:
    flag = _flag_for(conn, student_id, school_id)

    if flag is None:
        return None

    roles = _sso_roles(conn, student_id, school_id)

    return {
        "email": flag["email"],
        "reasons": list(flag["reasons"]),
        "manual_only": roles is not None and "student" not in roles,
    }


def _check_send_limits(
    old: dict[str, Any] | None,
    now: datetime,
) -> int:
    if old is None:
        return 0

    locked_until = old["locked_until"]

    if locked_until and locked_until > now:
        wait = max(
            1,
            int((locked_until - now).total_seconds()) + 1,
        )
        raise HTTPException(
            429,
            "Too many incorrect codes. Try again later.",
            headers={"Retry-After": str(wait)},
        )

    resend_at = old["last_sent"] + timedelta(seconds=60)

    if resend_at > now:
        wait = max(
            1,
            int((resend_at - now).total_seconds()) + 1,
        )
        raise HTTPException(
            429,
            "Wait one minute before resending.",
            headers={"Retry-After": str(wait)},
        )

    if locked_until and locked_until <= now:
        return 0

    return int(old["failures"])


def _school_identity(
    user: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    # external lookups before any account row lock is taken
    with get_connection() as conn:
        school = school_for(conn, user["student_id"])

    return school, _identity(school)


def start_otp(
    user: dict[str, Any],
    email: str,
) -> dict[str, Any]:
    student_id = user["student_id"]
    school, identity = _school_identity(user)
    email = require_institution_email(email, identity)
    now = datetime.now(UTC)
    code = f"{secrets.randbelow(1_000_000):06d}"
    challenge_id = uuid4()

    with get_connection() as conn:
        _lock_account(conn, user)

        if school_for(conn, student_id)["school_id"] != school["school_id"]:
            raise HTTPException(
                409,
                "Your institution changed. Start verification again.",
            )

        if _pending_manual(conn, student_id):
            return _manual_result()

        reasons = staff_reasons(email)

        if reasons:
            blocked = _flag_gate(
                conn,
                student_id,
                school["school_id"],
                email,
                reasons,
                _sso_roles(conn, student_id, school["school_id"]),
            )

            if blocked:
                return blocked

        # an unflagged address (or one cleared by SSO) ends any earlier flag
        conn.execute(
            "DELETE FROM Verification_flags WHERE student_id = %s",
            (student_id,),
        )

        old = conn.execute(
            """
            SELECT * FROM Enrollment_otps WHERE student_id = %s FOR UPDATE
            """,
            (student_id,),
        ).fetchone()

        failures = _check_send_limits(old, now)

        conn.execute(
            """
            INSERT INTO Enrollment_otps (
                student_id,
                email,
                code_hash,
                failures,
                expires_at,
                last_sent,
                school_id,
                challenge_id,
                locked_until
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, NULL)
            ON CONFLICT (student_id) DO UPDATE SET
                email = EXCLUDED.email,
                code_hash = EXCLUDED.code_hash,
                failures = EXCLUDED.failures,
                expires_at = EXCLUDED.expires_at,
                last_sent = EXCLUDED.last_sent,
                school_id = EXCLUDED.school_id,
                challenge_id = EXCLUDED.challenge_id,
                locked_until = NULL,
                consumed = FALSE
            """,
            (
                student_id,
                email,
                code_hash(student_id, email, code),
                failures,
                now + timedelta(minutes=5),
                now,
                school["school_id"],
                challenge_id,
            ),
        )

        # old unfinished SSO attempts must not complete
        conn.execute(
            "DELETE FROM Studid_verifications WHERE student_id = %s",
            (student_id,),
        )

    # email provider is called after commit
    #   so slow providers never hold account lock (which login also needs)
    try:
        send_email(email, code)
    except HTTPException:
        with get_connection() as conn:
            conn.execute(
                """
                UPDATE Enrollment_otps
                SET consumed = TRUE
                WHERE student_id = %s AND challenge_id = %s
                """,
                (student_id, challenge_id),
            )

        return {
            "sent": False,
            "manual_available": True,
            "resend_available_at": now + timedelta(seconds=60),
            "message": (
                "We couldn't send your email. Try again later, "
                "change email, or use manual verification."
            ),
        }

    return {
        "sent": True,
        "email": email,
        "challenge_id": str(challenge_id),
        "expires_at": now + timedelta(minutes=5),
        "resend_available_at": now + timedelta(seconds=60),
        "message": "Code sent. It expires in five minutes.",
    }


def _complete_verified_otp(
    conn: Connection[dict[str, Any]],
    student_id: int,
    email: str,
    school: dict[str, Any],
) -> dict[str, Any]:
    conn.execute(
        """
        UPDATE Enrollment_otps SET consumed = TRUE
        WHERE student_id = %s
        """,
        (student_id,),
    )

    if _pending_manual(conn, student_id):
        return _manual_result()

    sso_roles = _sso_roles(conn, student_id, school["school_id"])
    roles = sso_roles or set()

    if staff_affiliation(roles):
        return require_manual(
            conn,
            student_id,
            "Institution returned staff/faculty affiliation",
        )

    reasons = staff_reasons(email)

    # flagged address: just OTP isn't enough, SSO student affiliation needed
    # unflagged addresses not restricted by what SSO did or didn't return
    if reasons:
        blocked = _flag_gate(conn, student_id, school["school_id"], email, reasons, sso_roles)

        if blocked:
            return blocked

    conn.execute(
        """
        UPDATE Students
        SET edu_email = %s, account_status = 'open'
        WHERE student_id = %s
        """,
        (email, student_id),
    )

    conn.execute(
        "DELETE FROM Verification_flags WHERE student_id = %s",
        (student_id,),
    )

    if "student" in roles:
        reason = "Institution mailbox confirmed; SSO student affiliation observed"
    else:
        reason = "Institution mailbox confirmed; unflagged address; no SSO student role"

    conn.execute(
        """
        INSERT INTO Authentications (
            student_id,
            status,
            method,
            reviewed_time,
            reason
        )
        VALUES (
            %s,
            'approved',
            'email_otp',
            CURRENT_TIMESTAMP,
            %s
        )
        """,
        (student_id, reason),
    )

    return {
        "approved": True,
        "message": "Email verification complete",
    }


def _check_otp_attempt(
    conn: Connection[dict[str, Any]],
    student_id: int,
    school: dict[str, Any],
    identity: dict[str, Any],
    row: dict[str, Any] | None,
    code: str,
    challenge_id: UUID,
) -> tuple[dict[str, Any] | None, str | None]:
    if row is None or row["consumed"]:
        return None, "No active code. Request a new code."

    if row["challenge_id"] != challenge_id:
        return None, "This code belongs to an older verification attempt."

    if row["school_id"] != school["school_id"]:
        conn.execute(
            """
            UPDATE Enrollment_otps
            SET consumed = TRUE
            WHERE student_id = %s
            """,
            (student_id,),
        )
        return (
            None,
            "Your institution changed. Request a new verification code.",
        )

    if row["expires_at"] <= datetime.now(UTC):
        return None, "Code expired. Request another code."

    if row["failures"] >= 3:
        return None, "Too many incorrect codes. Try again later."

    correct = hmac.compare_digest(
        row["code_hash"],
        code_hash(student_id, row["email"], code),
    )

    if not correct:
        locked_until = datetime.now(UTC) + timedelta(minutes=15) if row["failures"] == 2 else None

        conn.execute(
            """
            UPDATE Enrollment_otps
            SET failures = failures + 1, locked_until = %s, consumed = %s
            WHERE student_id = %s
            """,
            (
                locked_until,
                locked_until is not None,
                student_id,
            ),
        )

        if locked_until:
            return {
                "otp_locked": True,
                "locked_until": locked_until,
                "manual_available": True,
                "message": (
                    "Too many incorrect codes. Wait 15 minutes or use manual verification."
                ),
            }, None

        return None, "Incorrect code"

    # recheck institution domains when consuming OTP (resolved before the lock)
    email = require_institution_email(row["email"], identity)

    return (
        _complete_verified_otp(
            conn,
            student_id,
            email,
            school,
        ),
        None,
    )


def complete_otp(
    user: dict[str, Any],
    code: str,
    challenge_id: UUID,
) -> dict[str, Any]:
    student_id = user["student_id"]
    school, identity = _school_identity(user)

    try:
        with get_connection() as conn:
            _lock_account(conn, user)

            if school_for(conn, student_id)["school_id"] != school["school_id"]:
                raise HTTPException(
                    409,
                    "Your institution changed. Start verification again.",
                )

            row = conn.execute(
                """
                SELECT *
                FROM Enrollment_otps
                WHERE student_id = %s
                FOR UPDATE
                """,
                (student_id,),
            ).fetchone()

            result, error = _check_otp_attempt(
                conn,
                student_id,
                school,
                identity,
                row,
                code,
                challenge_id,
            )
    except UniqueViolation as exc:
        raise HTTPException(
            409,
            "This institutional email is already linked to an account",
        ) from exc

    if error:
        raise HTTPException(400, error)

    if result is None:
        raise HTTPException(500, "Verification produced no result")

    return result


def cancel_otp(user: dict[str, Any]) -> dict[str, bool]:
    with get_connection() as conn:
        _lock_account(conn, user, allow_verified=True)

        conn.execute(
            """
            UPDATE Enrollment_otps SET consumed = TRUE WHERE student_id = %s
            """,
            (user["student_id"],),
        )

    # don't delete row, preserve failures and resend cooldown
    return {"cancelled": True}


logger = logging.getLogger(__name__)

EMAIL_VALUE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")

STUDID_DEFAULT_COOLDOWN = 60

# studid allows 20 creations and 240 status checks per minute per IP
#   backend uses a single IP for all users, so it needs to stay under that
STUDID_BUDGETS = {
    "POST": SlidingWindow(limit=18, seconds=60),
    "GET": SlidingWindow(limit=200, seconds=60),
}


def _studid_busy(wait: int) -> HTTPException:
    return HTTPException(
        429,
        "Institutional sign-in is busy right now. Please try SSO again in about a minute.",
        headers={"Retry-After": str(wait)},
    )


def _retry_after_seconds(value: str | None) -> int:
    try:
        seconds = int(value) if value else STUDID_DEFAULT_COOLDOWN
    except ValueError:
        seconds = STUDID_DEFAULT_COOLDOWN

    return min(max(seconds, 10), 300)


def _studid_request(
    method: str,
    path: str,
    **kwargs: Any,
) -> dict[str, Any]:
    wait = STUDID_BUDGETS[method].reserve()

    if wait:
        raise _studid_busy(max(wait, 5))

    try:
        response = httpx.request(
            method,
            "https://api.studid.io/v2/" + path,
            timeout=15,
            follow_redirects=False,
            headers={
                "User-Agent": "SmartCampusAssistant/1.0",
                **kwargs.pop("headers", {}),
            },
            **kwargs,
        )

        if response.status_code == 429:
            # rate-limited: tell user to wait
            raise _studid_busy(_retry_after_seconds(response.headers.get("Retry-After")))

        response.raise_for_status()
        data = response.json()

        if not isinstance(data, dict):
            raise ValueError("Invalid response")

        return data
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(
            503,
            "Studid is unavailable. Please try again later.",
        ) from exc


def _limit_studid_user(limiter: KeyedLimiter, student_id: int) -> None:
    wait = limiter.reserve(str(student_id))

    if wait:
        raise HTTPException(
            429,
            "Too many sign-in attempts. Please try SSO again in a bit.",
            headers={"Retry-After": str(wait)},
        )


def start_studid(
    user: dict[str, Any],
) -> dict[str, str]:
    # external lookups before any account lock is taken
    school, _ = _school_identity(user)

    # refuse before spending the shared Studid quota
    with get_connection() as conn:
        _lock_account(conn, user)

        if _pending_manual(conn, user["student_id"]):
            raise HTTPException(409, "A manual review is already pending for your account")

    _limit_studid_user(STUDID_START_LIMIT, user["student_id"])

    secret = secrets.token_urlsafe(32)

    data = _studid_request(
        "POST",
        "auth/verification",
        json={
            "secretToken": secret,
            "redirectUrl": STUDID_RETURN_URL,
            "serviceName": "Smart Campus Assistant",
            "mode": "live",
        },
    )

    try:
        verification_id = UUID(data["id"])
        link = data["link"]
        target = urlsplit(link)

        if (
            target.scheme != "https"
            or target.netloc != "studid.io"
            or not target.path.startswith("/")
        ):
            raise ValueError("Invalid verification link")
    except (
        KeyError,
        ValueError,
        TypeError,
        AttributeError,
    ) as exc:
        raise HTTPException(
            503,
            "Invalid Studid response. Please try again or verify using another method.",
        ) from exc

    with get_connection() as conn:
        _lock_account(conn, user)
        current = school_for(conn, user["student_id"])

        if current["school_id"] != school["school_id"]:
            raise HTTPException(
                409,
                "Your institution changed. Start verification again.",
            )

        conn.execute(
            """
            INSERT INTO Studid_verifications (
                student_id,
                verification_id,
                secret_token,
                school_id
            )
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (student_id) DO UPDATE SET
                verification_id = EXCLUDED.verification_id,
                secret_token = EXCLUDED.secret_token,
                school_id = EXCLUDED.school_id,
                expires_at = EXCLUDED.expires_at
            """,
            (
                user["student_id"],
                verification_id,
                secret,
                school["school_id"],
            ),
        )

        conn.execute(
            """
            DELETE FROM Student_sso_evidence
            WHERE student_id = %s
            """,
            (user["student_id"],),
        )

        conn.execute(
            """
            UPDATE Enrollment_otps
            SET consumed = TRUE
            WHERE student_id = %s
            """,
            (user["student_id"],),
        )

    return {
        "id": str(verification_id),
        "url": link,
    }


def _parse_studid_session(session: dict[str, Any]) -> dict[str, Any]:
    entity_id = session.get("entityId")
    identifier = session.get("authIdentifier")
    affiliations = session.get("affiliations", [])

    if not isinstance(entity_id, str) or not entity_id:
        raise HTTPException(503, "Invalid Studid institution response")

    if identifier is not None and (not isinstance(identifier, str) or not identifier.strip()):
        raise HTTPException(503, "Invalid Studid identity response")

    if not isinstance(affiliations, list) or any(
        not isinstance(role, str) for role in affiliations
    ):
        raise HTTPException(503, "Invalid Studid affiliation response")

    return {
        "entity_id": entity_id,
        "identifier": identifier,
        "roles": sorted({role.casefold().split("@", 1)[0] for role in affiliations}),
    }


def _flagged_sso_result(
    roles: set[str],
    flag: dict[str, Any],
) -> dict[str, Any]:
    if "student" not in roles:
        return _manual_only_result(flag["email"], list(flag["reasons"]))

    return {
        "email_required": True,
        "email": flag["email"],
        "message": (
            "Your student affiliation is confirmed. Now confirm your "
            ".edu email address with a one-time code."
        ),
    }


def _apply_studid(
    conn: Connection[dict[str, Any]],
    student_id: int,
    school: dict[str, Any],
    parsed: dict[str, Any],
    matched: bool,
) -> dict[str, Any]:
    flag = _flag_for(conn, student_id, school["school_id"])

    if not matched:
        if flag:
            return _manual_only_result(flag["email"], list(flag["reasons"]))

        return {
            "email_required": True,
            "message": (
                "Your institutional sign-in worked, but we couldn't "
                "match it to your selected institution. Please verify "
                "your selected institution's .edu email through OTP."
            ),
        }

    conn.execute(
        """
        INSERT INTO Student_sso_evidence (
            student_id,
            school_id,
            entity_id,
            identifier,
            affiliations,
            expires_at
        )
        VALUES (%s, %s, %s, %s, %s, %s)
        ON CONFLICT (student_id) DO UPDATE SET
            school_id = EXCLUDED.school_id,
            entity_id = EXCLUDED.entity_id,
            identifier = EXCLUDED.identifier,
            affiliations = EXCLUDED.affiliations,
            expires_at = EXCLUDED.expires_at
        """,
        (
            student_id,
            school["school_id"],
            parsed["entity_id"],
            parsed["identifier"],
            parsed["roles"],
            datetime.now(UTC) + timedelta(hours=1),
        ),
    )

    conn.execute(
        """
        UPDATE Students
        SET studid_entity_id = %s, studid_identifier = %s
        WHERE student_id = %s
        """,
        (parsed["entity_id"], parsed["identifier"], student_id),
    )

    roles = set(parsed["roles"])

    if staff_affiliation(roles):
        return require_manual(
            conn,
            student_id,
            "Institution returned staff/faculty affiliation",
        )

    if _pending_manual(conn, student_id):
        return _manual_result()

    if flag:
        return _flagged_sso_result(roles, flag)

    # authIdentifier is account-linking data, not a verified email address
    return {
        "email_required": True,
        "message": (
            "Your institutional sign-in worked, but we couldn't "
            "verify your email address. Please confirm your .edu "
            "email address through OTP verification."
        ),
    }


def _studid_debug_modes() -> set[str]:
    # STUDID_LOG_RAW: unset/false = off, "log" = backend log, "console" = browser, "both" = both
    value = os.environ.get("STUDID_LOG_RAW", "").strip().lower()

    if value == "both":
        return {"log", "console"}

    return {value} & {"log", "console"}


def _contains_email(value: Any) -> bool:
    if isinstance(value, str):
        return EMAIL_VALUE.fullmatch(value.strip()) is not None

    if isinstance(value, dict):
        # affiliations like student@school.edu are roles, not email addresses
        return any(_contains_email(item) for key, item in value.items() if key != "affiliations")

    if isinstance(value, list):
        return any(_contains_email(item) for item in value)

    return False


def _debug_studid_response(
    user: dict[str, Any],
    verification_id: UUID,
    data: dict[str, Any],
) -> dict[str, Any] | None:
    # show the whole Studid response when it returns no email
    # off by default, only to be on in dev/test environment

    modes = _studid_debug_modes()

    if not modes or _contains_email(data):
        return None

    if "log" in modes:
        logger.info(
            "studid raw response (no email) student_id=%s verification_id=%s: %s",
            user["student_id"],
            verification_id,
            json.dumps(data, sort_keys=True, default=str),
        )

    return data if "console" in modes else None


def complete_studid(
    user: dict[str, Any],
    verification_id: UUID,
) -> dict[str, Any]:
    school, identity = _school_identity(user)

    with get_connection() as conn:
        pending = conn.execute(
            """
            SELECT secret_token FROM Studid_verifications
            WHERE student_id = %s AND verification_id = %s AND expires_at > CURRENT_TIMESTAMP
            """,
            (user["student_id"], verification_id),
        ).fetchone()

    if pending is None:
        raise HTTPException(
            400,
            "Verification expired or does not belong to this account",
        )

    _limit_studid_user(STUDID_CHECK_LIMIT, user["student_id"])

    data = _studid_request(
        "GET",
        f"auth/verification/{verification_id}",
        headers={"Authorization": f"Bearer {pending['secret_token']}"},
    )

    session = data.get("session")

    if session is None:
        return {
            "pending": True,
            "message": "Waiting for institutional login",
        }

    debug = _debug_studid_response(user, verification_id, data)

    if not isinstance(session, dict) or session.get("test") is not False:
        raise HTTPException(
            400,
            "Test or invalid Studid sessions cannot verify enrollment",
        )

    # parse and match before taking the account lock
    parsed = _parse_studid_session(session)
    matched = entity_matches(identity, parsed["entity_id"])

    try:
        with get_connection() as conn:
            _lock_account(conn, user)

            # recheck under the same account lock used by cancellation
            pending = conn.execute(
                """
                SELECT school_id
                FROM Studid_verifications
                WHERE student_id = %s AND verification_id = %s AND expires_at > CURRENT_TIMESTAMP
                FOR UPDATE
                """,
                (user["student_id"], verification_id),
            ).fetchone()

            if pending is None:
                raise HTTPException(
                    409,
                    "Verification cancelled, already used, or expired",
                )

            current = school_for(conn, user["student_id"])

            if not (pending["school_id"] == school["school_id"] == current["school_id"]):
                conn.execute(
                    "DELETE FROM Studid_verifications WHERE student_id = %s",
                    (user["student_id"],),
                )
                return {
                    "email_required": True,
                    "message": (
                        "Your institution changed. Verify your current institution's email."
                    ),
                }

            result = _apply_studid(
                conn,
                user["student_id"],
                current,
                parsed,
                matched,
            )

            if debug is not None:
                result = {**result, "studid_debug": debug}

            conn.execute(
                "DELETE FROM Studid_verifications WHERE student_id = %s",
                (user["student_id"],),
            )

            return result
    except UniqueViolation as exc:
        raise HTTPException(
            409,
            "This institutional identity is already linked to another account",
        ) from exc


def cancel_studid(
    user: dict[str, Any],
    verification_id: UUID,
) -> dict[str, bool]:
    with get_connection() as conn:
        _lock_account(conn, user, allow_verified=True)

        conn.execute(
            """
            DELETE FROM Studid_verifications
            WHERE student_id = %s AND verification_id = %s
            """,
            (user["student_id"], verification_id),
        )

    return {"cancelled": True}
