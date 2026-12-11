
import os
import psycopg2
from dotenv import load_dotenv

load_dotenv()


def get_db_connection():
    connection_params = {
        "host": os.getenv("DB_HOST", "127.0.0.1"),
        "port": int(os.getenv("DB_PORT", "5433")),
        "database": os.getenv("DB_NAME", "resume_screening"),
        "user": os.getenv("DB_USER", "resume_user"),
        "password": os.getenv("DB_PASSWORD"),
        "sslmode": os.getenv("DB_SSLMODE", "prefer"),
        "connect_timeout": 5,
    }

    # Configure certificate verification when a CA bundle is provided.
    ssl_root_cert = os.getenv("DB_SSLROOTCERT")

    if ssl_root_cert:
        connection_params["sslrootcert"] = ssl_root_cert

    if (
        os.getenv("HR_AUTH_PROVIDER", "local") == "local"
        and connection_params["host"] not in {"localhost", "127.0.0.1", "::1"}
    ):
        raise RuntimeError("Local mode requires a loopback DB_HOST")

    connection = psycopg2.connect(**connection_params)

    return connection
