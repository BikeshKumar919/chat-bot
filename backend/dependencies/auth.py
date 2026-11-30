
import os
import hashlib

from dotenv import load_dotenv
from fastapi import Cookie, HTTPException, status

from backend.repositories.session_repository import (
    get_session,
    update_last_seen
)

load_dotenv()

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
