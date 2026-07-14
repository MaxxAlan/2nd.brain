import sqlite3
import json
import time
import threading
from pathlib import Path
from typing import List, Dict, Any, Optional
from app.config import settings

# Re-export get_db_connection for backward compatibility
# Actual implementation lives in app.db.connection (breaks circular imports)
from app.db.connection import get_db_connection

def init_db():
    """Initializes SQLite database schema."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 1. Monitored paths config (stored inside a config/settings table)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT
    )
    """)
    
    # 2. Files metadata table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS files (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        path TEXT UNIQUE,
        filename TEXT,
        extension TEXT,
        hash TEXT,
        size_bytes INTEGER,
        last_modified REAL,
        indexed_at REAL,
        summary TEXT
    )
    """)
    
    # 3. Text chunks table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS chunks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        file_id INTEGER,
        chunk_index INTEGER,
        content TEXT,
        hash TEXT,
        FOREIGN KEY (file_id) REFERENCES files (id) ON DELETE CASCADE
    )
    """)
    
    # 3b. FTS5 Virtual Table for rapid text searches
    cursor.execute("""
    CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
        chunk_id,
        content
    )
    """)
    
    # Indexes for rapid lookups
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_files_path ON files (path)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_chunks_file_id ON chunks (file_id)")
    
    # 4. Knowledge Graph Nodes (with tree structure)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS nodes (
        id TEXT PRIMARY KEY,
        type TEXT NOT NULL,
        label TEXT NOT NULL,
        parent_id TEXT,
        path TEXT,
        depth INTEGER DEFAULT 0,
        weight REAL DEFAULT 1.0,
        properties TEXT,
        created_at REAL,
        updated_at REAL
    )
    """)
    
    # 5. Knowledge Graph Edges (with weight for neuron network)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS edges (
        source TEXT,
        target TEXT,
        type TEXT NOT NULL,
        weight REAL DEFAULT 1.0,
        activation REAL DEFAULT 0.0,
        properties TEXT,
        created_at REAL,
        PRIMARY KEY (source, target, type)
    )
    """)
    
    # Migration: add tree columns to nodes table (for existing DBs)
    for col, default in [("parent_id", None), ("path", None), ("depth", 0), ("weight", 1.0), ("created_at", 0), ("updated_at", 0)]:
        try:
            cursor.execute(f"SELECT {col} FROM nodes LIMIT 1")
        except Exception:
            if default is None:
                cursor.execute(f"ALTER TABLE nodes ADD COLUMN {col} TEXT")
            else:
                cursor.execute(f"ALTER TABLE nodes ADD COLUMN {col} REAL DEFAULT {default}")
    
    # Migration: add weight/activation to edges table (for existing DBs)
    for col, default in [("weight", 1.0), ("activation", 0.0), ("properties", None), ("created_at", 0)]:
        try:
            cursor.execute(f"SELECT {col} FROM edges LIMIT 1")
        except Exception:
            if default is None:
                cursor.execute(f"ALTER TABLE edges ADD COLUMN {col} TEXT")
            else:
                cursor.execute(f"ALTER TABLE edges ADD COLUMN {col} REAL DEFAULT {default}")
    
    # Migration: add access tracking to files table (for existing DBs)
    for col, default in [("access_count", 0), ("last_accessed", 0)]:
        try:
            cursor.execute(f"SELECT {col} FROM files LIMIT 1")
        except Exception:
            cursor.execute(f"ALTER TABLE files ADD COLUMN {col} REAL DEFAULT {default}")
    
    # Indexes (after migration ensures columns exist)
    for stmt in [
        "CREATE INDEX IF NOT EXISTS idx_nodes_parent ON nodes (parent_id)",
        "CREATE INDEX IF NOT EXISTS idx_nodes_path ON nodes (path)",
        "CREATE INDEX IF NOT EXISTS idx_nodes_type ON nodes (type)",
        "CREATE INDEX IF NOT EXISTS idx_nodes_depth ON nodes (depth)",
        "CREATE INDEX IF NOT EXISTS idx_edges_source ON edges (source)",
        "CREATE INDEX IF NOT EXISTS idx_edges_target ON edges (target)",
        "CREATE INDEX IF NOT EXISTS idx_edges_weight ON edges (weight DESC)",
    ]:
        try:
            cursor.execute(stmt)
        except Exception:
            pass
    
    # 6. Memories / AI experiences table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS memories (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        type TEXT NOT NULL,
        key TEXT NOT NULL,
        value TEXT NOT NULL,
        timestamp REAL NOT NULL,
        embedding TEXT
    )
    """)
    
    # Migration: add embedding column if missing (for existing DBs)
    try:
        cursor.execute("SELECT embedding FROM memories LIMIT 1")
    except Exception:
        cursor.execute("ALTER TABLE memories ADD COLUMN embedding TEXT")

    # 7. Persistent Chat History Tables
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS chat_sessions (
        id TEXT PRIMARY KEY,
        title TEXT NOT NULL,
        created_at REAL NOT NULL
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS chat_messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT,
        role TEXT NOT NULL,
        content TEXT NOT NULL,
        timestamp REAL NOT NULL,
        sources TEXT,
        focus_file_path TEXT,
        FOREIGN KEY (session_id) REFERENCES chat_sessions(id) ON DELETE CASCADE
    )
    """)
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_chat_messages_session ON chat_messages (session_id)")

    # 8. Topics — hierarchical knowledge bases
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS topics (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        description TEXT DEFAULT '',
        parent_id TEXT,
        color TEXT DEFAULT '#6366f1',
        icon TEXT DEFAULT '📁',
        sort_order INTEGER DEFAULT 0,
        created_at REAL NOT NULL,
        updated_at REAL NOT NULL
    )
    """)
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_topics_parent ON topics (parent_id)")

    # 9. File-Topic assignments
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS file_topics (
        file_id INTEGER NOT NULL,
        topic_id TEXT NOT NULL,
        assigned_at REAL NOT NULL,
        PRIMARY KEY (file_id, topic_id),
        FOREIGN KEY (file_id) REFERENCES files (id) ON DELETE CASCADE,
        FOREIGN KEY (topic_id) REFERENCES topics (id) ON DELETE CASCADE
    )
    """)

    # Default settings if not exists (initialize empty list for monitored paths)
    cursor.execute("SELECT value FROM settings WHERE key = 'monitored_paths'")
    row = cursor.fetchone()
    if not row:
        cursor.execute("INSERT INTO settings (key, value) VALUES (?, ?)", 
                       ("monitored_paths", json.dumps([])))
    
    # Ensure root node exists (tree root for knowledge graph)
    cursor.execute("SELECT id FROM nodes WHERE id = 'root'")
    if not cursor.fetchone():
        cursor.execute("""
            INSERT OR IGNORE INTO nodes (id, type, label, path, depth, weight, properties, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, ("root", "root", "Root", "/", 0, 1.0, "{}", time.time(), time.time()))
                       
    conn.commit()
    pass

def _cleanup_orphaned_fts():
    """Remove FTS entries that reference non-existent chunk IDs."""
    try:
        conn = get_db_connection()
        conn.execute("""
            DELETE FROM chunks_fts WHERE chunk_id NOT IN (SELECT id FROM chunks)
        """)
        conn.commit()
    except Exception:
        pass  # Silently ignore if FTS table doesn't exist yet

# Run cleanup on startup
_cleanup_orphaned_fts()

# ── Backward-compatible SQLiteDB facade ──
# Delegates to clean repo modules while maintaining the same API surface.
# Existing code that uses `from app.db.sqlite import SQLiteDB` continues to work unchanged.

from app.db.repos.file_repo import FileRepo
from app.db.repos.graph_repo import GraphRepo
from app.db.repos.memory_repo import MemoryRepo
from app.db.repos.settings_repo import SettingsRepo


class SQLiteDB:
    """Backward-compatible facade — delegates to specialized repo modules.
    
    New code should import from repos directly:
        from app.db.repos.file_repo import FileRepo
        from app.db.repos.graph_repo import GraphRepo
        from app.db.repos.memory_repo import MemoryRepo
        from app.db.repos.settings_repo import SettingsRepo
    """

    # ── Settings / Paths (→ SettingsRepo) ──
    get_setting = staticmethod(SettingsRepo.get_setting)
    set_setting = staticmethod(SettingsRepo.set_setting)
    get_monitored_paths = staticmethod(SettingsRepo.get_monitored_paths)
    add_monitored_path = staticmethod(SettingsRepo.add_monitored_path)
    remove_monitored_path = staticmethod(SettingsRepo.remove_monitored_path)

    # ── Files / Chunks (→ FileRepo) ──
    insert_file = staticmethod(FileRepo.insert_file)
    get_file_by_path = staticmethod(FileRepo.get_file_by_path)
    get_file_by_id = staticmethod(FileRepo.get_file_by_id)
    delete_file_by_path = staticmethod(FileRepo.delete_file_by_path)
    insert_chunk = staticmethod(FileRepo.insert_chunk)
    keyword_search = staticmethod(FileRepo.keyword_search)

    # ── Knowledge Graph (→ GraphRepo) ──
    add_node = staticmethod(GraphRepo.add_node)
    add_edge = staticmethod(GraphRepo.add_edge)
    get_graph = staticmethod(GraphRepo.get_graph)

    # ── Memories (→ MemoryRepo) ──
    add_memory = staticmethod(MemoryRepo.add_memory)
    add_memory_sync = staticmethod(MemoryRepo.add_memory_sync)
    get_memories = staticmethod(MemoryRepo.get_memories)
    delete_memory = staticmethod(MemoryRepo.delete_memory)
    search_memories_semantic = staticmethod(MemoryRepo.search_memories_semantic)
    backfill_memory_embeddings = staticmethod(MemoryRepo.backfill_memory_embeddings)
