
import secrets
import hashlib

from datetime import datetime, timedelta, timezone

from backend.services.cognito_auth import generate_pkce_pair
from backend.services.session_crypto import (
    encrypt_session_data,
    decrypt_session_data
)
from backend.repositories.login_transaction_repository import (
    create_login_transaction as save_transaction,
    consume_login_transaction as consume_transaction
)


def create_login_transaction():
    # Generate unpredictable security values
    state = secrets.token_urlsafe(32)
    nonce = secrets.token_urlsafe(32)

    # Generate PKCE verifier and challenge
    code_verifier, code_challenge = generate_pkce_pair()

    # Encrypt sensitive transaction data
    transaction_data = {
        "nonce": nonce,
        "code_verifier": code_verifier
    }

    encrypted_data = encrypt_session_data(transaction_data)

    # Store only the SHA-256 hash of state
    state_hash = hashlib.sha256(
        state.encode("utf-8")
    ).hexdigest()

    # Login transaction expires after 10 minutes
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)

    save_transaction(
        state_hash=state_hash,
        encrypted_transaction_data=encrypted_data,
        expires_at=expires_at
    )

    # Only these values are needed to initiate Cognito login
    return {
        "state": state,
        "nonce": nonce,
        "code_challenge": code_challenge
    }


def consume_login_transaction(state: str):
    if not state:
        return None

    # Hash the state received from Cognito
    state_hash = hashlib.sha256(
        state.encode("utf-8")
    ).hexdigest()

    # Atomically retrieve and delete the transaction
    encrypted_data = consume_transaction(state_hash)

    if encrypted_data is None:
        return None

    # Decrypt the original nonce and verifier
    transaction_data = decrypt_session_data(encrypted_data)

    return transaction_data
