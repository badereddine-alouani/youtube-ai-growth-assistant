import os
import psycopg
from psycopg.rows import dict_row


def get_db_connection():
    """
    Establishes a connection to the PostgreSQL database.
    Returns a psycopg Connection object.

    Usage:
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM videos")
            results = cur.fetchall()
    """
    # Prefer the full DATABASE_URL, fallback to individual components (useful if running script locally vs in docker)
    db_url = os.environ.get("DATABASE_URL")
    if not db_url:
        user = os.environ.get("POSTGRES_USER", "myuser")
        password = os.environ.get("POSTGRES_PASSWORD", "mypassword")
        db = os.environ.get("POSTGRES_DB", "youtube_growth_assistant")
        host = os.environ.get(
            "POSTGRES_HOST", "localhost"
        )  # localhost when running outside docker
        db_url = f"postgresql://{user}:{password}@{host}:5432/{db}"

    # dict_row makes fetchall() return a list of dictionaries instead of tuples
    return psycopg.connect(db_url, row_factory=dict_row)
