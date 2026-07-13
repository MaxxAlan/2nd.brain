"""
SettingsRepo — Settings and monitored paths key-value operations.
Extracted from the monolithic SQLiteDB class.
"""
import json
from pathlib import Path
from typing import List
from app.db.connection import get_db_connection


class SettingsRepo:
    """Repository for settings table — key-value configuration store."""

    @staticmethod
    def get_setting(key: str, default: str = "") -> str:
        conn = get_db_connection()
        row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row[0] if row else default

    @staticmethod
    def set_setting(key: str, value: str):
        conn = get_db_connection()
        conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value))
        conn.commit()

    @staticmethod
    def get_monitored_paths() -> List[str]:
        conn = get_db_connection()
        row = conn.execute("SELECT value FROM settings WHERE key = 'monitored_paths'").fetchone()
        if row:
            return json.loads(row[0])
        return []

    @staticmethod
    def add_monitored_path(path: str) -> List[str]:
        conn = get_db_connection()
        paths = SettingsRepo.get_monitored_paths()
        normalized = str(Path(path).resolve().as_posix())
        if normalized not in paths:
            paths.append(normalized)
            conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
                         ("monitored_paths", json.dumps(paths)))
            conn.commit()
        return paths

    @staticmethod
    def remove_monitored_path(path: str) -> List[str]:
        conn = get_db_connection()
        paths = SettingsRepo.get_monitored_paths()
        normalized = str(Path(path).resolve().as_posix())
        if normalized in paths:
            paths.remove(normalized)
            conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
                         ("monitored_paths", json.dumps(paths)))
            conn.commit()
        return paths
