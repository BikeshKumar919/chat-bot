import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from datetime import datetime, timezone

from dotenv import load_dotenv

load_dotenv()

DEFAULT_UPLOAD_TOKEN_TTL_SECONDS = int(
    os.getenv("UPLOAD_TOKEN_TTL_SECONDS", "900")
)
LOCAL_PUT_TOKEN_TTL_SECONDS = int(
    os.getenv("LOCAL_PUT_TOKEN_TTL_SECONDS", "300")
)


def _get_signing_secret() -> bytes:
    secret = os.getenv("UPLOAD_TOKEN_SECRET", "").strip()
    if not secret:
        raise RuntimeError(
            "UPLOAD_TOKEN_SECRET is missing from environment variables"
        )
    return secret.encode("utf-8")


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(encoded: str) -> bytes:
    padding = "=" * (-len(encoded) % 4)
    return base64.urlsafe_b64decode(encoded + padding)


def create_signed_token(
    payload: dict,
    ttl_seconds: int = DEFAULT_UPLOAD_TOKEN_TTL_SECONDS,
) -> tuple[str, datetime]:
    """
    Create an HMAC-SHA256 signed, expiring token for public upload operations.
    """
    now = int(time.time())
    exp = now + ttl_seconds
    full_payload = {
        **payload,
        "iat": now,
        "exp": exp,
        "jti": secrets.token_urlsafe(8),
    }
    payload_bytes = json.dumps(
        full_payload,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    payload_b64 = _b64url_encode(payload_bytes)
    signature = hmac.new(
        _get_signing_secret(),
        payload_b64.encode("ascii"),
        hashlib.sha256,
    ).digest()
    token = f"{payload_b64}.{_b64url_encode(signature)}"
    expires_at = datetime.fromtimestamp(exp, tz=timezone.utc)
    return token, expires_at


def verify_signed_token(
    token: str,
    expected_application_id: int,
    expected_scope: str,
) -> dict:
    """
    Verify signature, expiry, scope, and application_id binding of a token.
    """
    if not token or not token.isascii() or "." not in token:
        raise ValueError("Invalid upload token format")

    try:
        payload_b64, sig_b64 = token.split(".", 1)
    except ValueError as exc:
        raise ValueError("Invalid upload token format") from exc

    expected_sig = hmac.new(
        _get_signing_secret(),
        payload_b64.encode("ascii"),
        hashlib.sha256,
    ).digest()
    expected_sig_b64 = _b64url_encode(expected_sig)

    if not hmac.compare_digest(sig_b64, expected_sig_b64):
        raise ValueError("Invalid upload token signature")

    try:
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    except Exception as exc:
        raise ValueError("Invalid upload token payload") from exc

    if payload.get("scope") != expected_scope:
        raise ValueError("Invalid upload token scope")

    try:
        token_app_id = int(payload.get("application_id"))
    except (TypeError, ValueError) as exc:
        raise ValueError("Invalid application binding in upload token") from exc

    if token_app_id != int(expected_application_id):
        raise ValueError("Upload token does not match this application")

    exp = payload.get("exp")
    if not isinstance(exp, (int, float)) or time.time() > float(exp):
        raise ValueError("Upload token has expired")

    return payload


def generate_application_upload_token(application_id: int) -> tuple[str, datetime]:
    return create_signed_token(
        payload={
            "application_id": int(application_id),
            "scope": "application_upload",
        },
        ttl_seconds=DEFAULT_UPLOAD_TOKEN_TTL_SECONDS,
    )


def verify_application_upload_token(token: str, application_id: int) -> dict:
    return verify_signed_token(
        token=token,
        expected_application_id=application_id,
        expected_scope="application_upload",
    )


def generate_local_put_token(
    application_id: int,
    object_key: str,
    filename: str,
    content_type: str,
) -> tuple[str, datetime]:
    return create_signed_token(
        payload={
            "application_id": int(application_id),
            "scope": "local_put",
            "object_key": object_key,
            "filename": filename,
            "content_type": content_type,
        },
        ttl_seconds=LOCAL_PUT_TOKEN_TTL_SECONDS,
    )


def verify_local_put_token(token: str, application_id: int) -> dict:
    return verify_signed_token(
        token=token,
        expected_application_id=application_id,
        expected_scope="local_put",
    )
