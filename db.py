import sqlite3
import json
from pathlib import Path

# Database will be saved as a file next to app.py, called cchker.db
DB_PATH = Path(__file__).with_name("cchker.db")


def get_connection() -> sqlite3.Connection:
    """
    Open a connection to the SQLite database.
    """
    conn = sqlite3.connect(DB_PATH)
    # This lets us access columns by name, e.g. row["data"]
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """
    Create the tables if they don't exist yet.
    For now we only need a simple 'runs' table that stores
    one JSON blob per run (upload).
    """
    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS runs (
            id      INTEGER PRIMARY KEY AUTOINCREMENT,
            data    TEXT NOT NULL
        )
        """
    )

    conn.commit()
    conn.close()


def save_run(run_dict: dict) -> int:
    """
    Save a single 'run' (one upload + its results) into the database.

    We store the whole Python dict as JSON in the 'data' column.
    Returns the new run id.
    """
    conn = get_connection()
    cur = conn.cursor()

    json_data = json.dumps(run_dict)

    cur.execute(
        "INSERT INTO runs (data) VALUES (?)",
        (json_data,),
    )

    conn.commit()
    run_id = cur.lastrowid
    conn.close()
    return run_id


def get_all_runs() -> list[dict]:
    """
    Return all runs as a list of dicts.
    Each dict is the original run data plus an 'id' field from the DB.
    """
    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        "SELECT id, data FROM runs ORDER BY id DESC"
    )

    rows = cur.fetchall()
    conn.close()

    runs: list[dict] = []
    for row in rows:
        data = json.loads(row["data"])
        # Make sure each run carries its DB id
        data["id"] = row["id"]
        runs.append(data)

    return runs


def get_run_by_id(run_id: int) -> dict | None:
    """
    Get a single run by its ID.
    Returns a dict (the original run) or None if not found.
    """
    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        "SELECT id, data FROM runs WHERE id = ?",
        (run_id,),
    )

    row = cur.fetchone()
    conn.close()

    if row is None:
        return None

    data = json.loads(row["data"])
    data["id"] = row["id"]
    return data
