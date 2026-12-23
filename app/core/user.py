import sqlite3
from pathlib import Path
from app.core.config import settings

def get_connection():
    path = Path(settings.data_dir)/"user.db"
    path.parent.mkdir(parents = True, exist_ok = True)
    connection = sqlite3.connect(path)
    connection.execute(
        "CREATE TABLE IF NOT EXISTS users ("
        "username TEXT PRIMARY KEY, password_hash TEXT NOT NULL)"
    )
    return connection


def create_user(username: str, password_hash: str) -> bool:
    connection = get_connection()
    try:
        connection.execute(
            "INSERT INTO users (username, password_hash) VALUES (?, ?)",
            (username, password_hash),
        )
        connection.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        connection.close()

def get_password_hash(username: str) -> str | None:
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT password_hash FROM users WHERE username = ?", (username,)
        ).fetchone()
    finally:
        conn.close()
    return row[0] if row else None
