"""
Database connection module — provides thread-local SQLite connections.
Separated from sqlite.py to break circular import chains.
"""
import sqlite3
import threading
from app.config import settings

_local = threading.local()


def get_db_connection():
    """Thread-local SQLite connection with WAL mode and busy timeout."""
    conn = getattr(_local, "conn", None)
    if conn is not None:
        try:
            conn.execute("SELECT 1")
            return conn
        except Exception:
            pass
    conn = sqlite3.connect(settings.SQLITE_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA synchronous = NORMAL;")
    conn.execute("PRAGMA foreign_keys = OFF;")
    conn.execute("PRAGMA busy_timeout = 15000;")
    _local.conn = conn
    return conn
