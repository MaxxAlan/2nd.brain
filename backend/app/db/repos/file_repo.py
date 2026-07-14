"""
FileRepo — File and Chunk CRUD operations.
Extracted from the monolithic SQLiteDB class for clean separation of concerns.
"""
import json
import re
import time
from pathlib import Path
from typing import List, Dict, Any, Optional
from app.db.connection import get_db_connection


class FileRepo:
    """Repository for files and chunks tables."""

    # ── File CRUD ──

    @staticmethod
    def insert_file(path: str, filename: str, ext: str, file_hash: str,
                    size: int, mtime: float, summary: Optional[str] = None) -> int:
        conn = get_db_connection()
        now = time.time()
        cursor = conn.cursor()
        cursor.execute("""
        INSERT OR REPLACE INTO files (path, filename, extension, hash, size_bytes, last_modified, indexed_at, summary)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (path, filename, ext, file_hash, size, mtime, now, summary))
        file_id = cursor.lastrowid
        conn.commit()
        return file_id

    @staticmethod
    def get_file_by_path(path: str) -> Optional[Dict[str, Any]]:
        conn = get_db_connection()
        row = conn.execute("SELECT * FROM files WHERE path = ?", (path,)).fetchone()
        return dict(row) if row else None

    @staticmethod
    def get_file_by_id(file_id: int) -> Optional[Dict[str, Any]]:
        conn = get_db_connection()
        row = conn.execute("SELECT * FROM files WHERE id = ?", (file_id,)).fetchone()
        return dict(row) if row else None

    @staticmethod
    def delete_file_by_path(path: str):
        try:
            conn = get_db_connection()
            rows = conn.execute("""
                SELECT id FROM chunks 
                WHERE file_id = (SELECT id FROM files WHERE path = ?)
            """, (path,)).fetchall()
            chunk_ids = [r["id"] for r in rows]

            if chunk_ids:
                placeholders = ",".join("?" for _ in chunk_ids)
                conn.execute(f"DELETE FROM chunks_fts WHERE chunk_id IN ({placeholders})", chunk_ids)

            conn.execute("DELETE FROM files WHERE path = ?", (path,))
            conn.commit()
        except Exception as e:
            print(f"Error deleting file {path}: {e}")

    @staticmethod
    def get_all_files() -> List[Dict[str, Any]]:
        conn = get_db_connection()
        rows = conn.execute("SELECT * FROM files ORDER BY indexed_at DESC").fetchall()
        return [dict(r) for r in rows]

    @staticmethod
    def get_files_count() -> int:
        conn = get_db_connection()
        return conn.execute("SELECT COUNT(*) FROM files").fetchone()[0]

    @staticmethod
    def record_access(file_id: int):
        """Increment access count and update last_accessed timestamp."""
        conn = get_db_connection()
        now = time.time()
        conn.execute("""
            UPDATE files SET access_count = COALESCE(access_count, 0) + 1, last_accessed = ?
            WHERE id = ?
        """, (now, file_id))
        conn.commit()

    # ── Chunk CRUD ──

    @staticmethod
    def insert_chunk(file_id: int, index: int, content: str, chunk_hash: str) -> int:
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("""
            INSERT INTO chunks (file_id, chunk_index, content, hash)
            VALUES (?, ?, ?, ?)
            """, (file_id, index, content, chunk_hash))
            chunk_id = cursor.lastrowid

            cursor.execute("""
            INSERT INTO chunks_fts (chunk_id, content)
            VALUES (?, ?)
            """, (chunk_id, content))

            conn.commit()
            return chunk_id
        except Exception as e:
            print(f"Error inserting chunk: {e}")
            return -1

    @staticmethod
    def keyword_search(query_str: str, limit: int = 20, file_id: Optional[int] = None) -> List[Dict[str, Any]]:
        conn = get_db_connection()
        sanitized = re.sub(r'[^\w\s]', ' ', query_str).strip()
        if not sanitized:
            return []

        try:
            if file_id is not None:
                rows = conn.execute("""
                    SELECT 
                        f.path, f.filename, c.file_id, c.chunk_index, c.content, fts.rank
                    FROM chunks_fts fts
                    JOIN chunks c ON fts.chunk_id = c.id
                    JOIN files f ON c.file_id = f.id
                    WHERE chunks_fts MATCH ? AND c.file_id = ?
                    ORDER BY rank
                    LIMIT ?
                """, (sanitized, file_id, limit)).fetchall()
            else:
                rows = conn.execute("""
                    SELECT 
                        f.path, f.filename, c.file_id, c.chunk_index, c.content, fts.rank
                    FROM chunks_fts fts
                    JOIN chunks c ON fts.chunk_id = c.id
                    JOIN files f ON c.file_id = f.id
                    WHERE chunks_fts MATCH ?
                    ORDER BY rank
                    LIMIT ?
                """, (sanitized, limit)).fetchall()
            return [dict(r) for r in rows]
        except Exception as e:
            print(f"FTS Search error: {str(e)}. Falling back to LIKE query.")
            like_query = f"%{query_str}%"
            if file_id is not None:
                rows = conn.execute("""
                    SELECT 
                        f.path, f.filename, c.file_id, c.chunk_index, c.content, 0 as rank
                    FROM chunks c
                    JOIN files f ON c.file_id = f.id
                    WHERE c.content LIKE ? AND c.file_id = ?
                    LIMIT ?
                """, (like_query, file_id, limit)).fetchall()
            else:
                rows = conn.execute("""
                    SELECT 
                        f.path, f.filename, c.file_id, c.chunk_index, c.content, 0 as rank
                    FROM chunks c
                    JOIN files f ON c.file_id = f.id
                    WHERE c.content LIKE ?
                    LIMIT ?
                """, (like_query, limit)).fetchall()
        return [dict(r) for r in rows]

    @staticmethod
    def get_chunks_count() -> int:
        conn = get_db_connection()
        return conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
