
import os
import json

from dotenv import load_dotenv
from cryptography.fernet import Fernet

load_dotenv()

_encryption_key = os.getenv("SESSION_ENCRYPTION_KEY")

if not _encryption_key:
    raise RuntimeError(
        "SESSION_ENCRYPTION_KEY is missing from environment variables"
    )

fernet = Fernet(_encryption_key.encode("utf-8"))


def encrypt_session_data(data: dict) -> bytes:
    """
    Encrypt session data and return bytes
    suitable for PostgreSQL BYTEA.
    """
    json_data = json.dumps(data).encode("utf-8")

    encrypted_data = fernet.encrypt(json_data)

    return encrypted_data


def decrypt_session_data(encrypted_data: bytes) -> dict:
    """
    Decrypt session data retrieved from PostgreSQL BYTEA.
    """
    decrypted_data = fernet.decrypt(encrypted_data)

    return json.loads(decrypted_data.decode("utf-8"))
