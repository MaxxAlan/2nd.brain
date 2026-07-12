import sqlite3
import json
import time
import threading
from pathlib import Path
from typing import List, Dict, Any, Optional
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
    
    # Default settings if not exists (auto-seed project root as default monitored path)
    from app.config import settings
    base_path = str(settings.BASE_DIR.resolve().as_posix())
    
    cursor.execute("SELECT value FROM settings WHERE key = 'monitored_paths'")
    row = cursor.fetchone()
    if not row:
        cursor.execute("INSERT INTO settings (key, value) VALUES (?, ?)", 
                       ("monitored_paths", json.dumps([base_path])))
    elif json.loads(row[0]) == []:
        cursor.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", 
                       ("monitored_paths", json.dumps([base_path])))
    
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

# Helper SQLite interface
class SQLiteDB:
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
        paths = SQLiteDB.get_monitored_paths()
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
        paths = SQLiteDB.get_monitored_paths()
        normalized = str(Path(path).resolve().as_posix())
        if normalized in paths:
            paths.remove(normalized)
            conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
                         ("monitored_paths", json.dumps(paths)))
            conn.commit()
        return paths

    @staticmethod
    def insert_file(path: str, filename: str, ext: str, file_hash: str, size: int, mtime: float, summary: Optional[str] = None) -> int:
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
    def keyword_search(query_str: str, limit: int = 20) -> List[Dict[str, Any]]:
        import re
        conn = get_db_connection()
        # Sanitize query to avoid FTS5 syntax errors
        sanitized = re.sub(r'[^\w\s]', ' ', query_str).strip()
        if not sanitized:
            return []
            
        try:
            # We want words to be searched as OR or relative proximity, default FTS5 matching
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
            pass
            return [dict(r) for r in rows]
        except Exception as e:
            print(f"FTS Search error: {str(e)}. Falling back to LIKE query.")
            # Fallback to simple LIKE
            like_query = f"%{query_str}%"
            rows = conn.execute("""
                SELECT 
                    f.path, f.filename, c.file_id, c.chunk_index, c.content, 0 as rank
                FROM chunks c
                JOIN files f ON c.file_id = f.id
                WHERE c.content LIKE ?
                LIMIT ?
            """, (like_query, limit)).fetchall()
            pass
        return [dict(r) for r in rows]

    @staticmethod
    async def search_memories_semantic(query: str, limit: int = 10, min_score: float = 0.3, query_vector: List[float] = None) -> List[Dict[str, Any]]:
        """
        Search memories by cosine similarity against query embedding.
        Returns memories ranked by relevance score.
        Falls back to timestamp-based retrieval if Ollama is offline.
        """
        import json as _json
        
        # Get query embedding
        if query_vector is None:
            try:
                from app.services.ollama_client import LLMService
                query_vector = await LLMService.get_embedding(query)
            except Exception:
                query_vector = None
        
        # If no embedding available, fall back to recency
        if query_vector is None:
            return SQLiteDB.get_memories(limit=limit)
        
        # Load all memories with embeddings
        conn = get_db_connection()
        rows = conn.execute(
            "SELECT * FROM memories WHERE embedding IS NOT NULL ORDER BY timestamp DESC"
        ).fetchall()
        pass
        
        if not rows:
            return SQLiteDB.get_memories(limit=limit)
        
        # Compute cosine similarity
        scored = []
        query_norm = sum(x*x for x in query_vector) ** 0.5
        if query_norm == 0:
            return SQLiteDB.get_memories(limit=limit)
        
        for row in rows:
            try:
                mem_vector = _json.loads(row["embedding"])
                if len(mem_vector) != len(query_vector):
                    continue
                # Cosine similarity = dot(a,b) / (|a| * |b|)
                dot = sum(a * b for a, b in zip(query_vector, mem_vector))
                mem_norm = sum(x*x for x in mem_vector) ** 0.5
                if mem_norm == 0:
                    continue
                score = dot / (query_norm * mem_norm)
                if score >= min_score:
                    mem = dict(row)
                    mem["score"] = round(score, 4)
                    scored.append(mem)
            except Exception:
                continue
        
        # Sort by score descending, then by timestamp
        scored.sort(key=lambda x: (-x["score"], -x["timestamp"]))
        
        # Also include recent memories without embeddings (recency boost)
        no_embed = [dict(r) for r in conn.execute(
            "SELECT * FROM memories WHERE embedding IS NULL ORDER BY timestamp DESC LIMIT 5"
        ).fetchall()] if False else []  # Already closed conn, skip
        
        results = scored[:limit]
        return results

    @staticmethod
    async def backfill_memory_embeddings():
        """Generate embeddings for existing memories that lack them."""
        import json as _json
        from app.services.ollama_client import LLMService
        
        conn = get_db_connection()
        rows = conn.execute(
            "SELECT id, key, value FROM memories WHERE embedding IS NULL"
        ).fetchall()
        
        if not rows:
            pass
            return 0
        
        updated = 0
        for row in rows:
            try:
                text = f"{row['key']}: {row['value']}"[:2000]
                vector = await LLMService.get_embedding(text)
                if vector is not None:
                    conn.execute(
                        "UPDATE memories SET embedding = ? WHERE id = ?",
                        (_json.dumps(vector), row["id"])
                    )
                    updated += 1
            except Exception:
                continue
        
        conn.commit()
        pass
        return updated

    @staticmethod
    def add_node(node_id: str, node_type: str, label: str, properties: Dict[str, Any] = None,
                 parent_id: str = None, weight: float = 1.0):
        """Add or update a node with tree structure support."""
        conn = get_db_connection()
        now = time.time()
        props_str = json.dumps(properties or {})
        
        # Compute materialized path
        path = label.lower().replace(" ", "_").replace("/", "_")
        depth = 0
        if parent_id:
            parent = conn.execute("SELECT path, depth FROM nodes WHERE id = ?", (parent_id,)).fetchone()
            if parent:
                path = f"{parent['path']}/{path}"
                depth = (parent['depth'] or 0) + 1
        
        try:
            conn.execute("""
            INSERT OR REPLACE INTO nodes (id, type, label, parent_id, path, depth, weight, properties, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (node_id, node_type, label, parent_id, path, depth, weight, props_str, now, now))
            conn.commit()
        except Exception:
            # FK constraint failed — parent doesn't exist yet, insert without parent
            conn.execute("""
            INSERT OR REPLACE INTO nodes (id, type, label, parent_id, path, depth, weight, properties, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (node_id, node_type, label, None, path, depth, weight, props_str, now, now))
            conn.commit()

    @staticmethod
    def add_edge(source: str, target: str, rel_type: str, weight: float = 1.0, properties: Dict[str, Any] = None):
        """Add or update an edge with weight for neuron network."""
        conn = get_db_connection()
        now = time.time()
        props_str = json.dumps(properties or {}) if properties else None
        
        existing = conn.execute(
            "SELECT weight FROM edges WHERE source = ? AND target = ? AND type = ?",
            (source, target, rel_type)
        ).fetchone()
        
        try:
            if existing:
                new_weight = min(1.0, existing["weight"] + weight * 0.1)
                conn.execute("""
                UPDATE edges SET weight = ?, activation = ?, properties = ?, created_at = ?
                WHERE source = ? AND target = ? AND type = ?
                """, (new_weight, weight, props_str, now, source, target, rel_type))
            else:
                conn.execute("""
                INSERT INTO edges (source, target, type, weight, activation, properties, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (source, target, rel_type, weight, weight, props_str, now)
            )
            conn.commit()
        except Exception:
            pass  # FK constraint — node doesn't exist yet, skip edge

    @staticmethod
    def get_graph(node_type: str = None, limit: int = 200, offset: int = 0) -> Dict[str, List[Dict[str, Any]]]:
        conn = get_db_connection()
        
        # Filter by node type if specified
        if node_type:
            node_rows = conn.execute(
                "SELECT * FROM nodes WHERE type = ? LIMIT ? OFFSET ?",
                (node_type, limit, offset)
            ).fetchall()
            # Get edges only for returned nodes
            node_ids = [r["id"] for r in node_rows]
            if node_ids:
                placeholders = ",".join("?" for _ in node_ids)
                edge_rows = conn.execute(
                    f"SELECT * FROM edges WHERE source IN ({placeholders}) OR target IN ({placeholders})",
                    node_ids + node_ids
                ).fetchall()
            else:
                edge_rows = []
        else:
            node_rows = conn.execute("SELECT * FROM nodes LIMIT ? OFFSET ?", (limit, offset)).fetchall()
            node_ids = [r["id"] for r in node_rows]
            if node_ids:
                placeholders = ",".join("?" for _ in node_ids)
                edge_rows = conn.execute(
                    f"SELECT * FROM edges WHERE source IN ({placeholders}) OR target IN ({placeholders})",
                    node_ids + node_ids
                ).fetchall()
            else:
                edge_rows = []
        
        # Get total count for pagination
        total_nodes = conn.execute("SELECT COUNT(*) FROM nodes").fetchone()[0]
        pass
        
        nodes = []
        for r in node_rows:
            nodes.append({
                "id": r["id"],
                "type": r["type"],
                "label": r["label"],
                "properties": json.loads(r["properties"] or "{}")
            })
            
        edges = []
        for r in edge_rows:
            edges.append({
                "source": r["source"],
                "target": r["target"],
                "type": r["type"]
            })
            
        return {"nodes": nodes, "edges": edges, "total": total_nodes}

    @staticmethod
    async def add_memory(mem_type: str, key: str, value: str, generate_embedding: bool = True):
        """Add a memory entry. Optionally generate embedding for semantic search."""
        import json as _json
        embedding_json = None
        if generate_embedding:
            try:
                from app.services.ollama_client import LLMService
                # Embed the combined key+value for richer semantic signal
                text = f"{key}: {value}"[:2000]  # Truncate to avoid Ollama overload
                vector = await LLMService.get_embedding(text)
                if vector is not None:
                    embedding_json = _json.dumps(vector)
            except Exception:
                pass  # Offline or error — store without embedding
        
        conn = get_db_connection()
        conn.execute("""
        INSERT INTO memories (type, key, value, timestamp, embedding)
        VALUES (?, ?, ?, ?, ?)
        """, (mem_type, key, value, time.time(), embedding_json))
        conn.commit()
        pass

    @staticmethod
    def add_memory_sync(mem_type: str, key: str, value: str):
        """Sync version for contexts where async is not available (e.g. watcher error alerts)."""
        conn = get_db_connection()
        conn.execute("""
        INSERT INTO memories (type, key, value, timestamp, embedding)
        VALUES (?, ?, ?, ?, NULL)
        """, (mem_type, key, value, time.time()))
        conn.commit()
        pass

    @staticmethod
    def get_memories(limit: int = 50) -> List[Dict[str, Any]]:
        conn = get_db_connection()
        rows = conn.execute("SELECT * FROM memories ORDER BY timestamp DESC LIMIT ?", (limit,)).fetchall()
        pass
        return [dict(r) for r in rows]

    @staticmethod
    def get_setting(key: str, default: str = "") -> str:
        conn = get_db_connection()
        row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        pass
        return row[0] if row else default

    @staticmethod
    def set_setting(key: str, value: str):
        conn = get_db_connection()
        conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value))
        conn.commit()
        pass

    @staticmethod
    def delete_memory(mem_id: int):
        conn = get_db_connection()
        conn.execute("DELETE FROM memories WHERE id = ?", (mem_id,))
        conn.commit()
        pass
