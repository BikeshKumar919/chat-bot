
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from backend.services.session_crypto import (
    encrypt_session_data,
    decrypt_session_data
)

from backend.repositories.session_repository import (
    create_session,
    get_session,
    delete_session
)


# Generate a dummy session ID
session_id = secrets.token_urlsafe(32)

# Hash the session ID before database storage
session_id_hash = hashlib.sha256(
    session_id.encode("utf-8")
).hexdigest()

# Dummy tokens for testing only
token_data = {
    "access_token": "dummy-access-token",
    "id_token": "dummy-id-token",
    "refresh_token": "dummy-refresh-token"
}

# Encrypt the tokens
encrypted_data = encrypt_session_data(token_data)

# Session expiration
expires_at = datetime.now(timezone.utc) + timedelta(minutes=30)

# Save session
create_session(
    session_id_hash,
    "test-user-123",
    encrypted_data,
    expires_at
)

print("Session created successfully")

# Retrieve session
session = get_session(session_id_hash)

assert session is not None
assert session["user_sub"] == "test-user-123"

# Decrypt stored tokens
decrypted_tokens = decrypt_session_data(
    session["token_data_encrypted"]
)

assert decrypted_tokens == token_data

print("Session retrieved successfully")
print("Token encryption/decryption verified")

# Delete test session
deleted = delete_session(session_id_hash)

assert deleted is True

print("Test session deleted successfully")
