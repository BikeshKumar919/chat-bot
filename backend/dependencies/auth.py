
import hmac

from fastapi import Request, Depends
from backend.services.session_crypto import decrypt_session_data
from backend.repositories.session_repository import get_session
import os
import hashlib

from dotenv import load_dotenv
from fastapi import Cookie, HTTPException, status

from backend.repositories.session_repository import (
    get_session,
    update_last_seen
)

load_dotenv()


CSRF_TRUSTED_ORIGINS = {
    origin.strip()
    for origin in os.getenv(
        "CSRF_TRUSTED_ORIGINS",
        ""
    ).split(",")
    if origin.strip()
}

SESSION_COOKIE_NAME = os.getenv(
    "SESSION_COOKIE_NAME",
    "resume_session"
)


def get_current_user(
    session_id: str = Cookie(default=None, alias=SESSION_COOKIE_NAME)
):
    # 1. Check whether the browser sent a session cookie
    if not session_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required"
        )

    # 2. Hash the session ID
    session_id_hash = hashlib.sha256(
        session_id.encode("utf-8")
    ).hexdigest()

    # 3. Retrieve a valid session from PostgreSQL
    session = get_session(session_id_hash)

    if session is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session"
        )

    # 4. Update last activity
    update_last_seen(session_id_hash)

    # 5. Return authenticated user information
    return {
        "user_sub": session["user_sub"],
        "session_id_hash": session_id_hash
    }



def verify_csrf_token(
    request: Request,
    current_user: dict = Depends(get_current_user)
):
    # 1. Validate request origin
    request_origin = request.headers.get("Origin")

    if not request_origin or request_origin not in CSRF_TRUSTED_ORIGINS:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Untrusted request origin"
        )
    # 1. Read the CSRF token sent by React
    request_csrf_token = request.headers.get("X-CSRF-Token")

    if not request_csrf_token:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF token missing"
        )

    # 2. Retrieve the authenticated session
    session = get_session(current_user["session_id_hash"])

    if session is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session"
        )

    # 3. Decrypt the stored session payload
    token_data = decrypt_session_data(
        session["token_data_encrypted"]
    )

    stored_csrf_token = token_data.get("csrf_token")

    if not stored_csrf_token:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF token not found"
        )

    # 4. Compare the supplied token with the stored token
    if not hmac.compare_digest(
        request_csrf_token,
        stored_csrf_token
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid CSRF token"
        )

    return current_user
