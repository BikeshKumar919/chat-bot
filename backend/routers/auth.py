from urllib.parse import urlencode
from fastapi import Depends, HTTPException, Response
from backend.dependencies.auth import (
    get_current_user,
    verify_csrf_token
)
from backend.repositories.session_repository import delete_session

from backend.services.session_crypto import decrypt_session_data
from backend.dependencies.auth import get_current_user
from backend.repositories.session_repository import get_session
from fastapi import APIRouter, HTTPException
from fastapi.responses import RedirectResponse

from backend.services.login_transaction_service import (
    create_login_transaction
)

from backend.services.cognito_auth import build_login_url

import os
import hashlib
import secrets

from datetime import datetime, timedelta, timezone

from fastapi import Request
from fastapi.responses import RedirectResponse

from dotenv import load_dotenv

from backend.services.login_transaction_service import (
    consume_login_transaction
)

from backend.services.cognito_auth import (
    exchange_authorization_code,
    validate_id_token
)

from backend.services.session_crypto import encrypt_session_data

from backend.repositories.session_repository import create_session

from fastapi import Depends
from backend.dependencies.auth import get_current_user


load_dotenv()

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

FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173")


router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.get("/login")
def login():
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



@router.get("/callback")
def auth_callback(
    request: Request,
    code: str = None,
    state: str = None,
    error: str = None
):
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

        user_sub = claims["sub"]

        # Step 5: Generate a new application session ID
        session_id = secrets.token_urlsafe(32)

        # Store only the SHA-256 hash in PostgreSQL
        session_id_hash = hashlib.sha256(
            session_id.encode("utf-8")
        ).hexdigest()

        csrf_token = secrets.token_urlsafe(32)
        # Step 6: Encrypt all Cognito tokens
        token_data = {
            "id_token": tokens["id_token"],
            "access_token": tokens["access_token"],
            "refresh_token": tokens.get("refresh_token"),
            "csrf_token": csrf_token
        }

        encrypted_token_data = encrypt_session_data(token_data)

        # Step 7: Set application session expiry
        expires_at = (
            datetime.now(timezone.utc)
            + timedelta(seconds=SESSION_MAX_AGE_SECONDS)
        )

        # Step 8: Save authenticated session
        create_session(
            session_id_hash=session_id_hash,
            user_sub=user_sub,
            encrypted_token_data=encrypted_token_data,
            expires_at=expires_at
        )

        # Step 9: Redirect to React and set HttpOnly cookie
        response = RedirectResponse(
            url=FRONTEND_URL,
            status_code=302
        )

        response.set_cookie(
            key=SESSION_COOKIE_NAME,
            value=session_id,
            httponly=True,
            secure=SESSION_COOKIE_SECURE,
            samesite=SESSION_COOKIE_SAMESITE,
            max_age=SESSION_MAX_AGE_SECONDS,
            path="/"
        )

        return response

    except HTTPException:
        raise

    except Exception:
        import logging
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

    # 3. Construct Cognito logout URL
    cognito_logout_url = (
        f"{COGNITO_DOMAIN.rstrip('/')}/logout?"
        + urlencode({
            "client_id": COGNITO_CLIENT_ID,
            "logout_uri": "http://localhost:8000/auth/login"
        })
    )

    return {
        "message": "Logged out successfully",
        "cognito_logout_url": cognito_logout_url
    }

