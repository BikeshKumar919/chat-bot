
from backend.config.database import get_db_connection


def create_session(
    session_id_hash: str,
    user_sub: str,
    encrypted_token_data: bytes,
    expires_at
):
    """
    Save a new authenticated session.
    """

    connection = get_db_connection()

    try:
        cursor = connection.cursor()

        query = """
            INSERT INTO auth_sessions (
                session_id_hash,
                user_sub,
                token_data_encrypted,
                expires_at
            )
            VALUES (%s, %s, %s, %s)
        """

        cursor.execute(
            query,
            (
                session_id_hash,
                user_sub,
                encrypted_token_data,
                expires_at
            )
        )

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()


def get_session(session_id_hash: str):
    """
    Retrieve a session using the hashed session ID.
    """

    connection = get_db_connection()

    try:
        cursor = connection.cursor()

        query = """
            SELECT
                session_id_hash,
                user_sub,
                token_data_encrypted,
                expires_at,
                created_at,
                last_seen_at
            FROM auth_sessions
            WHERE session_id_hash = %s
              AND expires_at > CURRENT_TIMESTAMP
        """

        cursor.execute(query, (session_id_hash,))

        row = cursor.fetchone()

        if not row:
            return None

        return {
            "session_id_hash": row[0].strip(),
            "user_sub": row[1],
            "token_data_encrypted": bytes(row[2]),
            "expires_at": row[3],
            "created_at": row[4],
            "last_seen_at": row[5]
        }

    finally:
        cursor.close()
        connection.close()


def delete_session(session_id_hash: str):
    """
    Delete a session during logout.
    """

    connection = get_db_connection()

    try:
        cursor = connection.cursor()

        query = """
            DELETE FROM auth_sessions
            WHERE session_id_hash = %s
        """

        cursor.execute(query, (session_id_hash,))

        deleted = cursor.rowcount > 0

        connection.commit()

        return deleted

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()


def update_last_seen(session_id_hash: str):
    """
    Update the last activity timestamp.
    """

    connection = get_db_connection()

    try:
        cursor = connection.cursor()

        query = """
            UPDATE auth_sessions
            SET last_seen_at = CURRENT_TIMESTAMP
            WHERE session_id_hash = %s
              AND expires_at > CURRENT_TIMESTAMP
        """

        cursor.execute(query, (session_id_hash,))

        updated = cursor.rowcount > 0

        connection.commit()

        return updated

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()
