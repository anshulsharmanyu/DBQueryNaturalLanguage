import sqlite3
from pathlib import Path

from app.config import get_settings

_rw_connection: sqlite3.Connection | None = None
_readonly_connection: sqlite3.Connection | None = None


def resolve_db_path() -> Path:
    settings = get_settings()
    return (Path.cwd() / settings.db_path).resolve()


def get_rw_connection() -> sqlite3.Connection:
    """Read-write connection. Only migrate.py and seed.py should use this."""
    global _rw_connection
    if _rw_connection is None:
        db_path = resolve_db_path()
        db_path.parent.mkdir(parents=True, exist_ok=True)
        _rw_connection = sqlite3.connect(db_path, check_same_thread=False)
        _rw_connection.execute("PRAGMA foreign_keys = ON;")
        _rw_connection.row_factory = sqlite3.Row
    return _rw_connection


def get_readonly_connection() -> sqlite3.Connection:
    """
    Read-only connection used to execute LLM-generated/user-edited SQL.
    Opened via a `mode=ro` URI so writes fail at the SQLite driver level even
    if the SQL validator has a bug — a backstop, not the primary defense.
    """
    global _readonly_connection
    if _readonly_connection is None:
        db_path = resolve_db_path()
        uri = f"file:{db_path.as_posix()}?mode=ro"
        _readonly_connection = sqlite3.connect(uri, uri=True, check_same_thread=False)
        _readonly_connection.row_factory = sqlite3.Row
    return _readonly_connection


def close_connections() -> None:
    global _rw_connection, _readonly_connection
    if _rw_connection is not None:
        _rw_connection.close()
        _rw_connection = None
    if _readonly_connection is not None:
        _readonly_connection.close()
        _readonly_connection = None
