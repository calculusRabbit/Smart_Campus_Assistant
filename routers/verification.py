from typing import Annotated, Any
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    Response,
    UploadFile,
)
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from auth import get_admin_user, get_current_user
from auth_models import AccountEmail
from database import get_connection
from services.institution_service import (
    get_enriched_institution,
    search_institutions,
)
from services.rate_limit import MANUAL_LIMIT, limit_institution_search, limit_otp_client
from services.verification_service import (
    cancel_otp,
    cancel_studid,
    complete_otp,
    complete_studid,
    flag_state,
    manual_reason,
    otp_status,
    require_manual,
    school_for,
    start_otp,
    start_studid,
)

router = APIRouter(tags=["verification"])

User = Annotated[dict, Depends(get_current_user)]
Admin = Annotated[dict, Depends(get_admin_user)]


@router.get("/institutions", dependencies=[Depends(limit_institution_search)])
def institutions(q: str = Query(min_length=2, max_length=100)) -> list[dict[str, Any]]:
    return search_institutions(q.strip())


@router.get(
    "/institutions/{scorecard_id}",
    dependencies=[Depends(limit_institution_search)],
)
def institution(scorecard_id: int) -> dict[str, Any]:
    return get_enriched_institution(scorecard_id)


def _student_view(latest: dict[str, Any] | None) -> dict[str, Any] | None:
    # students should only be able to see the verification outcome and the reviewer's note
    if latest is None:
        return None

    message = latest["admin_message"]

    if message and ": " in message:
        message = message.split(": ", 1)[1]

    return {"status": latest["status"], "method": latest["method"], "admin_message": message}


@router.get("/verification")
def verification_status(
    user: User,
    response: Response,
) -> dict[str, Any]:
    with get_connection() as conn:
        school = school_for(conn, user["student_id"])

        student = conn.execute(
            """
            SELECT account_status FROM Students
            WHERE student_id = %s
            """,
            (user["student_id"],),
        ).fetchone()

        if student is None:
            raise HTTPException(404, "Student not found")

        latest = conn.execute(
            """
            SELECT status, method, reason, admin_message FROM Authentications
            WHERE student_id = %s
            ORDER BY authentication_id DESC LIMIT 1
            """,
            (user["student_id"],),
        ).fetchone()

        otp = conn.execute(
            """
            SELECT * FROM Enrollment_otps
            WHERE student_id = %s
            """,
            (user["student_id"],),
        ).fetchone()

        pending_sso = conn.execute(
            """
            SELECT verification_id FROM Studid_verifications
            WHERE student_id = %s AND school_id = %s AND expires_at > CURRENT_TIMESTAMP
            """,
            (user["student_id"], school["school_id"]),
        ).fetchone()

        flag = flag_state(conn, user["student_id"], school["school_id"])

    response.headers["Cache-Control"] = "no-store"

    return {
        "flag": flag,
        "school": school["school_name"],
        "school_id": school["school_id"],
        "account_status": student["account_status"],
        "verification": _student_view(latest),
        "otp": otp_status(otp),
        "studid_id": (str(pending_sso["verification_id"]) if pending_sso else None),
    }


class SendOtpRequest(BaseModel):
    email: AccountEmail


class CheckOtpRequest(BaseModel):
    challenge_id: UUID
    code: str = Field(pattern=r"^[0-9]{6}$")


@router.post("/verification/otp/send", dependencies=[Depends(limit_otp_client)])
def send_otp(
    request: SendOtpRequest,
    user: User,
    response: Response,
) -> dict[str, Any]:
    response.headers["Cache-Control"] = "no-store"
    return start_otp(user, str(request.email))


@router.post("/verification/otp/check")
def check_otp(
    request: CheckOtpRequest,
    user: User,
    response: Response,
) -> dict[str, Any]:
    response.headers["Cache-Control"] = "no-store"

    return complete_otp(
        user,
        request.code,
        request.challenge_id,
    )


@router.delete("/verification/otp")
def otp_cancel(
    user: User,
    response: Response,
) -> dict[str, bool]:
    response.headers["Cache-Control"] = "no-store"
    return cancel_otp(user)


@router.delete("/verification/studid/{verification_id}")
def studid_cancel(
    verification_id: UUID,
    user: User,
    response: Response,
) -> dict[str, bool]:
    response.headers["Cache-Control"] = "no-store"

    return cancel_studid(
        user,
        verification_id,
    )


MAX_DOCUMENT_BYTES = 5 * 1024 * 1024


def _limit_manual(student_id: int) -> None:
    wait = MANUAL_LIMIT.reserve(str(student_id))

    if wait:
        raise HTTPException(
            429,
            "Too many manual verification requests. Please try again later.",
            headers={"Retry-After": str(wait)},
        )


@router.post("/verification/manual")
def manual_verification(user: User) -> dict[str, Any]:
    _limit_manual(user["student_id"])

    with get_connection() as conn:
        return require_manual(
            conn,
            user["student_id"],
            manual_reason(conn, user["student_id"], "manual verification requested"),
        )


@router.post("/verification/manual/document")
def upload_document(
    user: User,
    file: Annotated[UploadFile, File()],
) -> dict[str, str]:
    # a plain (sync) endpoint runs in FastAPI's thread pool, so database work
    # does not block the event loop
    _limit_manual(user["student_id"])

    try:
        content = file.file.read(MAX_DOCUMENT_BYTES + 1)
    finally:
        file.file.close()

    if len(content) > MAX_DOCUMENT_BYTES:
        raise HTTPException(400, "Maximum document size is 5 MiB")

    if not content.startswith(b"%PDF-"):
        raise HTTPException(400, "Upload a PDF enrollment document")

    with get_connection() as conn:
        require_manual(
            conn,
            user["student_id"],
            manual_reason(conn, user["student_id"], "enrollment document submitted"),
        )
        review = conn.execute(
            """
            SELECT authentication_id
            FROM Authentications
            WHERE student_id = %s AND status = 'pending'
            ORDER BY authentication_id DESC
            LIMIT 1
            """,
            (user["student_id"],),
        ).fetchone()

        if review is None:
            raise HTTPException(409, "No pending verification available")

        conn.execute(
            """
            INSERT INTO Authentication_documents (authentication_id, content) VALUES (%s, %s)
            ON CONFLICT (authentication_id) DO UPDATE SET content = EXCLUDED.content
            """,
            (review["authentication_id"], content),
        )

    return {"message": "Document submitted for manual review"}


@router.get("/admin/verifications")
def pending_verifications(admin: Admin, response: Response) -> list[dict[str, Any]]:
    response.headers["Cache-Control"] = "no-store"

    with get_connection() as conn:
        return conn.execute(
            """
            SELECT
                a.authentication_id,
                s.first_name,
                s.last_names,
                a.reason,
                a.submitted_time,
                sc.school_name,
                d.authentication_id IS NOT NULL AS has_document
            FROM Authentications a
            JOIN Students s USING (student_id)
            JOIN Users u USING (username)
            JOIN LATERAL (
                SELECT school_id FROM Enrolments
                WHERE student_id = s.student_id
                ORDER BY is_primary DESC, enrolment_id
                LIMIT 1
            ) e ON TRUE
            JOIN Schools sc ON sc.school_id = e.school_id
            LEFT JOIN Authentication_documents d
              ON d.authentication_id = a.authentication_id
            WHERE a.status = 'pending' AND a.method = 'manual'
              AND u.deleted_timestamp IS NULL
            ORDER BY a.submitted_time
            """
        ).fetchall()


@router.get("/admin/verifications/{authentication_id}/document")
def get_document(authentication_id: int, admin: Admin) -> Response:
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT content
            FROM Authentication_documents
            WHERE authentication_id = %s
            """,
            (authentication_id,),
        ).fetchone()

    if row is None:
        raise HTTPException(404, "Document not found")

    return Response(
        content=bytes(row["content"]),
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": 'attachment; filename="enrollment.pdf"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


class ReviewRequest(BaseModel):
    approved: bool
    message: str = Field(default="", max_length=200)


@router.post("/admin/verifications/{authentication_id}")
def review_verification(
    authentication_id: int,
    request: ReviewRequest,
    admin: Admin,
) -> dict[str, str]:
    with get_connection() as conn:
        review = conn.execute(
            """
            SELECT a.student_id
            FROM Authentications a
            JOIN Students s USING (student_id)
            JOIN Users u USING (username)
            WHERE a.authentication_id = %s
              AND a.status = 'pending'
              AND a.method = 'manual'
              AND u.deleted_timestamp IS NULL
            FOR UPDATE OF u
            """,
            (authentication_id,),
        ).fetchone()

        if review is None:
            raise HTTPException(404, "Pending verification not found")

        updated = conn.execute(
            """
            UPDATE Authentications
            SET status = %s,
                reviewed_time = CURRENT_TIMESTAMP,
                admin_message = %s
            WHERE authentication_id = %s AND status = 'pending'
            RETURNING student_id
            """,
            (
                "approved" if request.approved else "denied",
                f"{admin['username']}: {request.message}"[:250],
                authentication_id,
            ),
        ).fetchone()

        if updated is None:
            raise HTTPException(409, "Verification already reviewed")

        conn.execute(
            """
            UPDATE Students
            SET account_status = %s
            WHERE student_id = %s
            """,
            (
                "open" if request.approved else "denied",
                review["student_id"],
            ),
        )

        conn.execute(
            """
            DELETE FROM Authentication_documents
            WHERE authentication_id = %s
            """,
            (authentication_id,),
        )

    return {"message": "Review saved; uploaded document deleted"}


# studid.io routes


@router.post("/verification/studid")
def studid_start(user: User, response: Response) -> dict[str, str]:
    response.headers["Cache-Control"] = "no-store"
    return start_studid(user)


@router.post("/verification/studid/{verification_id}")
def studid_check(
    verification_id: UUID,
    user: User,
    response: Response,
) -> dict[str, Any]:
    response.headers["Cache-Control"] = "no-store"
    return complete_studid(user, verification_id)


@router.get(
    "/verification/studid/return",
    response_class=HTMLResponse,
)
def studid_return() -> HTMLResponse:
    return HTMLResponse(
        "<h1>Institutional login returned</h1>"
        "<p>Close this tab and return to Smart Campus Assistant. "
        "Choose 'Check institutional login' to finish verification.</p>",
        headers={"Cache-Control": "no-store"},
    )
