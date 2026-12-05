import os
import psycopg2


def get_db_connection():
    connection = psycopg2.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "5433")),
        database=os.getenv("DB_NAME", "resume_screening"),
        user=os.getenv("DB_USER", "resume_user"),
        password=os.getenv("DB_PASSWORD")
    )

    return connection