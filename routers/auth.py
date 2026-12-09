import os
from typing import Annotated, Any

from fastapi import APIRouter, BackgroundTasks, Cookie, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, Field, SecretStr

from auth import (
    ACCESS_TOKEN_MINUTES,
    BEARER,
    DUMMY_HASH,
    REFRESH_COOKIE,
    SESSION_HOURS,
    create_session,
    get_current_user,
    public_user,
    rotate_session,
    verify_password,
)
from auth_models import (
    ChangePasswordRequest,
    DeactivateRequest,
    LoginRequest,
    ResetConfirmRequest,
    ResetRequest,
    SignupRequest,
)
from database import get_connection
from services import password_service
from services.auth_service import AuthService
from services.captcha_service import check_captcha, create_captcha
from services.rate_limit import (
    LOGIN_CAPTCHA_IP,
    LOGIN_CAPTCHA_USER,
    LOGIN_FAILURES,
    RESET_IP_LIMIT,
    RESET_USER_LIMIT,
    client_ip,
    limit_captcha,
    limit_login,
    limit_signup,
)

router = APIRouter(tags=["authentication"])
service = AuthService()

# set COOKIE_SECURE=false only if a browser refuses Secure cookies on plain-http localhost
COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "true").lower() != "false"


def _set_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        REFRESH_COOKIE,
        token,
        max_age=SESSION_HOURS * 3600,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="strict",
        path="/",
    )


@router.post("/signup", status_code=201, dependencies=[Depends(limit_signup)])
def signup(request: SignupRequest, response: Response) -> dict[str, Any]:
    if request.accepted_terms is not True:
        raise HTTPException(
            status_code=400,
            detail="You must agree to the Terms of Service and Privacy Policy.",
        )
    check_captcha(request.captcha, "signup")
    response.headers["Cache-Control"] = "no-store"
    return service.signup(request)


@router.post("/login", dependencies=[Depends(limit_login)])
def login(
    request: LoginRequest,
    http_request: Request,
    response: Response,
) -> dict[str, Any]:
    ip = client_ip(http_request)
    username = request.username.lower()

    # after 3 failed passwords for this username (or 10 from this IP), a CAPTCHA is needed
    if LOGIN_CAPTCHA_USER.wait_for(username) or LOGIN_CAPTCHA_IP.wait_for(ip):
        if not request.captcha:
            raise HTTPException(428, "Too many failed attempts. Please redo the CAPTCHA.")

        check_captcha(request.captcha, "login")

    try:
        result = service.login(request)
    except HTTPException as exc:
        if exc.status_code == 401:  # wrong credentials only, not CAPTCHA/lockout errors
            LOGIN_CAPTCHA_USER.hit(username)
            LOGIN_CAPTCHA_IP.hit(ip)
        raise

    LOGIN_CAPTCHA_USER.clear(username)
    _set_refresh_cookie(response, result.pop("refresh_token"))
    response.headers["Cache-Control"] = "no-store"
    return result


@router.get("/me")
def me(
    response: Response,
    user: Annotated[dict, Depends(get_current_user)],
) -> dict[str, Any]:
    response.headers["Cache-Control"] = "no-store"
    return public_user(user)


@router.post("/refresh", response_model=None)
def refresh(
    response: Response,
    refresh_token: Annotated[str | None, Cookie(alias=REFRESH_COOKIE)] = None,
) -> Response | dict[str, Any]:
    # trade the HttpOnly refresh cookie for a new access token (also used right after a page reload)
    if not refresh_token:
        return JSONResponse({"detail": "No session"}, status_code=401)

    with get_connection() as conn:
        rotated = rotate_session(conn, refresh_token)

    if rotated is None:
        expired = JSONResponse({"detail": "Session expired"}, status_code=401)
        expired.delete_cookie(REFRESH_COOKIE, path="/")
        return expired

    access_token, new_refresh_token = rotated
    user = get_current_user(HTTPAuthorizationCredentials(scheme="Bearer", credentials=access_token))

    if new_refresh_token:
        _set_refresh_cookie(response, new_refresh_token)

    response.headers["Cache-Control"] = "no-store"
    return {
        "access_token": access_token,
        "token_type": BEARER,
        "expires_in": ACCESS_TOKEN_MINUTES * 60,
        "user": public_user(user),
    }


@router.post("/logout", status_code=204)
def logout(user: Annotated[dict, Depends(get_current_user)]) -> Response:
    service.logout(user["session_id"], user["username"])
    out = Response(status_code=204, headers={"Cache-Control": "no-store"})
    out.delete_cookie(REFRESH_COOKIE, path="/")
    return out


@router.post("/me/password", status_code=204)
def change_password(
    request: ChangePasswordRequest,
    user: Annotated[dict, Depends(get_current_user)],
) -> Response:
    password_service.change_password(
        user["username"],
        user["session_id"],
        request.current_password.get_secret_value(),
        request.new_password.get_secret_value(),
    )
    return Response(status_code=204, headers={"Cache-Control": "no-store"})


@router.post("/password-reset/request", status_code=202, dependencies=[Depends(limit_login)])
def request_password_reset(
    request: ResetRequest,
    http_request: Request,
    background: BackgroundTasks,
) -> dict[str, str]:
    check_captcha(request.captcha, "reset")

    wait = RESET_IP_LIMIT.reserve(client_ip(http_request))

    if wait:
        raise HTTPException(
            429,
            "Too many reset requests. Try again later.",
            headers={"Retry-After": str(wait)},
        )

    # over the per-account cap: still answer 202, so reply never reveals anything
    if not RESET_USER_LIMIT.reserve(request.username.lower()):
        found = password_service.start_reset(request.username)

        if found:
            background.add_task(password_service.send_reset_email, *found)

    return {"message": "If that account has a verified .edu email, a reset link was sent."}


@router.post("/password-reset/confirm", status_code=204, dependencies=[Depends(limit_login)])
def confirm_password_reset(request: ResetConfirmRequest) -> Response:
    password_service.confirm_reset(request.token, request.new_password.get_secret_value())
    return Response(status_code=204, headers={"Cache-Control": "no-store"})


# delete user - non-permanent (soft-delete)
@router.delete("/me", status_code=204)
def delete_me(
    request: DeactivateRequest,
    user: Annotated[dict, Depends(get_current_user)],
) -> Response:
    check_captcha(request.captcha, "deactivate")
    key = f"delete:{user['username']}"
    wait = LOGIN_FAILURES.wait_for(key)

    if wait:
        raise HTTPException(
            429,
            "Too many failed attempts. Try again later.",
            headers={"Retry-After": str(wait)},
        )

    with get_connection() as conn:
        account = conn.execute(
            """
            SELECT hashed_password FROM Users WHERE username = %s AND deleted_timestamp IS NULL
            FOR UPDATE""",
            (user["username"],),
        ).fetchone()

        if account is None or not verify_password(
            request.password.get_secret_value(),
            account["hashed_password"],
        ):
            LOGIN_FAILURES.hit(key)
            raise HTTPException(
                status_code=403,
                detail="password confirmation failed",
            )

        conn.execute(
            """
            UPDATE Users
            SET deleted_timestamp = CURRENT_TIMESTAMP, self_deactivated = TRUE WHERE username = %s
            """,
            (user["username"],),
        )
        conn.execute(
            """UPDATE Students SET deleted_timestamp = CURRENT_TIMESTAMP WHERE student_id = %s""",
            (user["student_id"],),
        )
        conn.execute(
            """UPDATE auth_sessions SET revoked_at = CURRENT_TIMESTAMP
            WHERE username = %s AND revoked_at IS NULL """,
            (user["username"],),
        )

    out = Response(
        status_code=204,
        headers={"Cache-Control": "no-store"},
    )
    out.delete_cookie(REFRESH_COOKIE, path="/")
    return out


@router.get("/captcha/{action}", dependencies=[Depends(limit_captcha)])
def captcha(action: str, response: Response) -> dict[str, Any]:
    if action not in {"signup", "deactivate", "login", "reset"}:
        raise HTTPException(400, "Unknown CAPTCHA action")

    response.headers["Cache-Control"] = "no-store"
    return create_captcha(action)


class AdminLoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=30)
    password: SecretStr = Field(max_length=128)


@router.post("/admin/login", dependencies=[Depends(limit_login)])
def admin_login(request: AdminLoginRequest, response: Response) -> dict[str, str]:
    key = f"admin:{request.username.lower()}"
    wait = LOGIN_FAILURES.wait_for(key)

    if wait:
        raise HTTPException(
            429,
            "Too many failed attempts. Try again later.",
            headers={"Retry-After": str(wait)},
        )

    with get_connection() as conn:
        user = conn.execute(
            """
            SELECT username, hashed_password FROM Users
            WHERE username = %s AND account_type = 'admin' AND deleted_timestamp IS NULL
            """,
            (request.username,),
        ).fetchone()

        stored_hash = user["hashed_password"] if user else DUMMY_HASH
        valid = verify_password(request.password.get_secret_value(), stored_hash)

        if not valid or user is None:
            LOGIN_FAILURES.hit(key)
            raise HTTPException(401, "Incorrect credentials")

        token, _ = create_session(conn, user["username"])

    response.headers["Cache-Control"] = "no-store"
    return {
        "access_token": token,
        "token_type": BEARER,
    }
