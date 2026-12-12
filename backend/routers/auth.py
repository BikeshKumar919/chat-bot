import hashlib
import hmac
import logging
import os
import secrets
from datetime import datetime, timedelta, timezone
from ipaddress import ip_address
from pathlib import Path
from urllib.parse import urlencode

from dotenv import dotenv_values, load_dotenv
from fastapi import APIRouter, Depends, Form, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse

from backend.dependencies.auth import get_current_user, verify_csrf_token
from backend.repositories.session_repository import create_session, delete_session, get_session
from backend.services.cognito_auth import build_login_url, exchange_authorization_code, validate_id_token
from backend.services.login_transaction_service import create_login_transaction, consume_login_transaction
from backend.services.session_crypto import decrypt_session_data, encrypt_session_data


ENV_FILE = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(ENV_FILE)

FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173")

SESSION_COOKIE_NAME = os.getenv(
    "SESSION_COOKIE_NAME",
    "resume_session"
)

SESSION_COOKIE_SECURE = (
    os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true"
)

SESSION_COOKIE_SAMESITE = os.getenv(
    "SESSION_COOKIE_SAMESITE",
    "lax"
)

SESSION_MAX_AGE_SECONDS = int(
    os.getenv("SESSION_MAX_AGE_SECONDS", "1800")
)
COGNITO_DOMAIN = os.getenv("COGNITO_DOMAIN")

COGNITO_CLIENT_ID = os.getenv("COGNITO_CLIENT_ID")
COGNITO_LOGOUT_URL = os.getenv("COGNITO_LOGOUT_URL", "http://localhost:8000/auth/login")


HR_AUTH_PROVIDER = os.getenv("HR_AUTH_PROVIDER", "local")
if HR_AUTH_PROVIDER not in {"local", "cognito"}:
    raise RuntimeError("HR_AUTH_PROVIDER must be local or cognito")


def require_local_request(request: Request):
    try:
        allowed = request.client and ip_address(request.client.host).is_loopback
    except ValueError:
        allowed = False
    if not allowed or request.url.hostname not in {"localhost", "127.0.0.1", "::1"}:
        raise HTTPException(status_code=403, detail="Local HR login requires a loopback connection")


def start_session(user_sub: str, token_data: dict):
    session_id = secrets.token_urlsafe(32)
    token_data["csrf_token"] = secrets.token_urlsafe(32)
    create_session(
        session_id_hash=hashlib.sha256(session_id.encode()).hexdigest(),
        user_sub=user_sub,
        encrypted_token_data=encrypt_session_data(token_data),
        expires_at=datetime.now(timezone.utc) + timedelta(seconds=SESSION_MAX_AGE_SECONDS),
    )
    response = RedirectResponse(url=FRONTEND_URL, status_code=303)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=session_id,
        httponly=True,
        secure=SESSION_COOKIE_SECURE,
        samesite=SESSION_COOKIE_SAMESITE,
        max_age=SESSION_MAX_AGE_SECONDS,
        path="/",
    )
    return response


router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.get("/login")
def login(request: Request):
    if HR_AUTH_PROVIDER == "local":
        require_local_request(request)
        return HTMLResponse(
            """<!doctype html><html lang="en"><meta charset="utf-8">
            <title>Recruiter sign-in</title><main><h1>Recruiter sign-in</h1>
            <form method="post"><label>Password
            <input type="password" name="password" required autocomplete="current-password">
            </label><button type="submit">Sign in</button></form></main></html>""",
            headers={"Cache-Control": "no-store", "X-Frame-Options": "DENY"},
        )
    try:
        # Step 1: Create and save login transaction
        transaction = create_login_transaction()

        # Step 2: Construct Cognito authorization URL
        login_url = build_login_url(
            state=transaction["state"],
            nonce=transaction["nonce"],
            code_challenge=transaction["code_challenge"]
        )

        # Step 3: Redirect browser to Cognito
        return RedirectResponse(
            url=login_url,
            status_code=302
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to initiate login"
        )



@router.post("/login")
def local_login(request: Request, password: str = Form(..., max_length=1024)):
    if HR_AUTH_PROVIDER != "local":
        raise HTTPException(status_code=404)
    require_local_request(request)
    if request.headers.get("origin") != str(request.base_url).rstrip("/"):
        raise HTTPException(status_code=403, detail="Untrusted login origin")
    expected_password = (
        os.getenv("LOCAL_HR_PASSWORD")
        or dotenv_values(ENV_FILE).get("LOCAL_HR_PASSWORD")
    )
    if not expected_password:
        raise HTTPException(status_code=503, detail="Set LOCAL_HR_PASSWORD to enable local HR login")
    if not hmac.compare_digest(password.encode(), expected_password.encode()):
        raise HTTPException(status_code=401, detail="Invalid password")
    return start_session("local-recruiter", {})


@router.get("/callback")
def auth_callback(
    code: str = None,
    state: str = None,
    error: str = None
):
    if HR_AUTH_PROVIDER != "cognito":
        raise HTTPException(status_code=404)

    # Step 1: Handle Cognito authentication errors
    if error:
        raise HTTPException(
            status_code=401,
            detail="Cognito authentication failed"
        )

    if not code or not state:
        raise HTTPException(
            status_code=400,
            detail="Missing authorization code or state"
        )

    try:
        # Step 2: Consume the original login transaction
        transaction = consume_login_transaction(state)

        if transaction is None:
            raise HTTPException(
                status_code=400,
                detail="Invalid, expired or already used login transaction"
            )

        # Step 3: Exchange authorization code for Cognito tokens
        tokens = exchange_authorization_code(
            code=code,
            code_verifier=transaction["code_verifier"]
        )

        if not tokens.get("id_token") or not tokens.get("access_token"):
            raise HTTPException(
                status_code=401,
                detail="Cognito did not return required tokens"
            )

        # Step 4: Validate ID Token and verify original nonce
        claims = validate_id_token(
            id_token=tokens["id_token"],
            expected_nonce=transaction["nonce"]
        )

        return start_session(
            claims["sub"],
            {
                "id_token": tokens["id_token"],
                "access_token": tokens["access_token"],
                "refresh_token": tokens.get("refresh_token"),
            },
        )

    except HTTPException:
        raise

    except Exception:
        logging.exception("Cognito authentication callback failed")

        raise HTTPException(
            status_code=500,
            detail="Unable to complete authentication"
        )


@router.get("/me")
def get_me(
    current_user: dict = Depends(get_current_user)
):
    return {
        "authenticated": True,
        "user": current_user
    }


@router.get("/csrf")
def get_csrf_token(
    current_user: dict = Depends(get_current_user)
):
    session = get_session(current_user["session_id_hash"])

    if session is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired session"
        )

    token_data = decrypt_session_data(
        session["token_data_encrypted"]
    )

    csrf_token = token_data.get("csrf_token")

    if not csrf_token:
        raise HTTPException(
            status_code=403,
            detail="CSRF token not found"
        )

    return {
        "csrf_token": csrf_token
    }






@router.post("/logout")
def logout(
    response: Response,
    current_user: dict = Depends(verify_csrf_token)
):
    # 1. Delete the application session from PostgreSQL
    delete_session(current_user["session_id_hash"])

    # 2. Clear the application session cookie
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        secure=SESSION_COOKIE_SECURE,
        samesite=SESSION_COOKIE_SAMESITE
    )

    if HR_AUTH_PROVIDER == "local":
        return {"message": "Logged out successfully"}

    # 3. Construct Cognito logout URL
    cognito_logout_url = (
        f"{COGNITO_DOMAIN.rstrip('/')}/logout?"
        + urlencode({
            "client_id": COGNITO_CLIENT_ID,
            "logout_uri": COGNITO_LOGOUT_URL
        })
    )

    return {
        "message": "Logged out successfully",
        "cognito_logout_url": cognito_logout_url
    }

