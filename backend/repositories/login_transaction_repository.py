
from backend.config.database import get_db_connection


def create_login_transaction(
    state_hash: str,
    encrypted_transaction_data: bytes,
    expires_at
):
    connection = get_db_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            INSERT INTO auth_login_transactions (
                state_hash,
                transaction_data_encrypted,
                expires_at
            )
            VALUES (%s, %s, %s)
            """,
            (
                state_hash,
                encrypted_transaction_data,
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


def consume_login_transaction(state_hash: str):
    connection = get_db_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            DELETE FROM auth_login_transactions
            WHERE state_hash = %s
              AND expires_at > CURRENT_TIMESTAMP
            RETURNING transaction_data_encrypted
            """,
            (state_hash,)
        )

        result = cursor.fetchone()
        connection.commit()

        if result is None:
            return None

        return bytes(result[0])

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()


def delete_expired_login_transactions():
    connection = get_db_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            DELETE FROM auth_login_transactions
            WHERE expires_at <= CURRENT_TIMESTAMP
            """
        )

        deleted_count = cursor.rowcount
        connection.commit()

        return deleted_count

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()
