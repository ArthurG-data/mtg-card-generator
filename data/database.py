import os
from pathlib import Path

from dotenv import load_dotenv
from psycopg2 import connect
from psycopg2.extensions import make_dsn

load_dotenv(Path(__file__).resolve().parents[1] / ".env", interpolate=False)

connection = None


def get_connection(conn_string: str):
    global connection
    if connection is None or getattr(connection, "closed", 0) != 0:
        connection = connect(conn_string)
    return connection


def _required(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise ValueError(f"Set {name} in the environment or the project's .env file")
    return value


def get_conn_string() -> str:
    return make_dsn(
        dbname=_required("DATABASE_NAME"),
        user=_required("DATABASE_USER"),
        password=_required("DATABASE_PASSWORD"),
        host=_required("DATABASE_HOST"),
        port=_required("DATABASE_PORT"),
    )
