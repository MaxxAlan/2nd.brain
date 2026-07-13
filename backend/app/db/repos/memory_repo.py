"""
MemoryRepo — Memory CRUD + semantic search operations.
Extracted from the monolithic SQLiteDB class.
"""
import json
import time
from typing import List, Dict, Any, Optional
from app.db.connection import get_db_connection


class MemoryRepo:
    """Repository for the memories table — AI experiences, user preferences, decisions."""

    @staticmethod
    async def add_memory(mem_type: str, key: str, value: str, generate_embedding: bool = True):
        """Add a memory entry. Optionally generate embedding for semantic search."""
        embedding_json = None
        if generate_embedding:
            try:
                from app.services.ollama_client import LLMService
                text = f"{key}: {value}"[:2000]
                vector = await LLMService.get_embedding(text)
                if vector is not None:
                    embedding_json = json.dumps(vector)
            except Exception:
                pass

        conn = get_db_connection()
        conn.execute("""
        INSERT INTO memories (type, key, value, timestamp, embedding)
        VALUES (?, ?, ?, ?, ?)
        """, (mem_type, key, value, time.time(), embedding_json))
        conn.commit()

    @staticmethod
    def add_memory_sync(mem_type: str, key: str, value: str):
        """Sync version for contexts where async is not available (e.g. watcher error alerts)."""
        conn = get_db_connection()
        conn.execute("""
        INSERT INTO memories (type, key, value, timestamp, embedding)
        VALUES (?, ?, ?, ?, NULL)
        """, (mem_type, key, value, time.time()))
        conn.commit()

    @staticmethod
    def get_memories(limit: int = 50) -> List[Dict[str, Any]]:
        conn = get_db_connection()
        rows = conn.execute("SELECT * FROM memories ORDER BY timestamp DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    @staticmethod
    def delete_memory(mem_id: int):
        conn = get_db_connection()
        conn.execute("DELETE FROM memories WHERE id = ?", (mem_id,))
        conn.commit()

    @staticmethod
    async def search_memories_semantic(query: str, limit: int = 10, min_score: float = 0.3,
                                       query_vector: List[float] = None) -> List[Dict[str, Any]]:
        """
        Search memories by cosine similarity against query embedding.
        Returns memories ranked by relevance score.
        Falls back to timestamp-based retrieval if Ollama is offline.
        """
        # Get query embedding
        if query_vector is None:
            try:
                from app.services.ollama_client import LLMService
                query_vector = await LLMService.get_embedding(query)
            except Exception:
                query_vector = None

        if query_vector is None:
            return MemoryRepo.get_memories(limit=limit)

        # Load all memories with embeddings
        conn = get_db_connection()
        rows = conn.execute(
            "SELECT * FROM memories WHERE embedding IS NOT NULL ORDER BY timestamp DESC"
        ).fetchall()

        if not rows:
            return MemoryRepo.get_memories(limit=limit)

        # Compute cosine similarity
        scored = []
        query_norm = sum(x * x for x in query_vector) ** 0.5
        if query_norm == 0:
            return MemoryRepo.get_memories(limit=limit)

        for row in rows:
            try:
                mem_vector = json.loads(row["embedding"])
                if len(mem_vector) != len(query_vector):
                    continue
                dot = sum(a * b for a, b in zip(query_vector, mem_vector))
                mem_norm = sum(x * x for x in mem_vector) ** 0.5
                if mem_norm == 0:
                    continue
                score = dot / (query_norm * mem_norm)
                if score >= min_score:
                    mem = dict(row)
                    mem["score"] = round(score, 4)
                    scored.append(mem)
            except Exception:
                continue

        scored.sort(key=lambda x: (-x["score"], -x["timestamp"]))
        return scored[:limit]

    @staticmethod
    async def backfill_memory_embeddings() -> int:
        """Generate embeddings for existing memories that lack them."""
        from app.services.ollama_client import LLMService

        conn = get_db_connection()
        rows = conn.execute(
            "SELECT id, key, value FROM memories WHERE embedding IS NULL"
        ).fetchall()

        if not rows:
            return 0

        updated = 0
        for row in rows:
            try:
                text = f"{row['key']}: {row['value']}"[:2000]
                vector = await LLMService.get_embedding(text)
                if vector is not None:
                    conn.execute(
                        "UPDATE memories SET embedding = ? WHERE id = ?",
                        (json.dumps(vector), row["id"])
                    )
                    updated += 1
            except Exception:
                continue

        conn.commit()
        return updated
