from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from app.db.sqlite import SQLiteDB, get_db_connection
from app.core.neuron_network import NeuronNetwork
from app.core.logger import activity_logger
import time

router = APIRouter()


class SearchClickModel(BaseModel):
    file_path: str
    chunk_index: Optional[int] = None
    query: Optional[str] = None


class SearchSkipModel(BaseModel):
    file_paths: List[str]
    query: Optional[str] = None


def _get_file_edges(file_path: str):
    """Get all edges connected to a file node."""
    conn = get_db_connection()
    file_node = f"file:{file_path}"
    edges = conn.execute("""
        SELECT source, target, type FROM edges
        WHERE source = ? OR target = ?
    """, (file_node, file_node)).fetchall()
    return [dict(e) for e in edges]


@router.post("/search-click")
async def search_click(payload: SearchClickModel):
    """
    Strengthen graph edges when user clicks a search result.
    Also increments access_count for the file.
    """
    try:
        # 1. Increment access count
        conn = get_db_connection()
        conn.execute("""
            UPDATE files SET access_count = access_count + 1, last_accessed = ?
            WHERE path = ?
        """, (time.time(), payload.file_path))
        conn.commit()

        # 2. Strengthen all edges connected to this file
        edges = _get_file_edges(payload.file_path)
        strengthened = 0
        for e in edges:
            source = e["source"]
            target = e["target"]
            rel_type = e["type"]
            # Strengthen with direction-awareness
            NeuronNetwork.strengthen_edge(source, target, rel_type, amount=0.05)
            strengthened += 1

        activity_logger.info("feedback", f"Click strengthened {strengthened} edges",
                             {"file": payload.file_path, "query": payload.query})
        return {"status": "success", "strengthened_edges": strengthened}

    except Exception as e:
        activity_logger.error("feedback", f"Click feedback error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/search-skip")
async def search_skip(payload: SearchSkipModel):
    """
    Weaken graph edges for files user skipped in search results.
    """
    try:
        weakened = 0
        for file_path in payload.file_paths:
            edges = _get_file_edges(file_path)
            for e in edges:
                NeuronNetwork.weaken_edge(e["source"], e["target"], e["type"], amount=0.02)
                weakened += 1

        activity_logger.info("feedback", f"Skip weakened {weakened} edges",
                             {"files": len(payload.file_paths), "query": payload.query})
        return {"status": "success", "weakened_edges": weakened}

    except Exception as e:
        activity_logger.error("feedback", f"Skip feedback error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/decay")
async def trigger_decay():
    """
    Manual trigger: global edge decay (simulates forgetting).
    Normally runs on schedule via main.py lifespan.
    """
    try:
        NeuronNetwork.decay_all(factor=0.98)
        activity_logger.info("feedback", "Manual decay triggered")
        return {"status": "success", "message": "Decay applied to all edges"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/stats")
async def feedback_stats():
    """Show feedback-driven statistics."""
    conn = get_db_connection()
    most_accessed = conn.execute("""
        SELECT filename, path, access_count, last_accessed
        FROM files WHERE access_count > 0
        ORDER BY access_count DESC LIMIT 10
    """).fetchall()

    total_accesses = conn.execute(
        "SELECT SUM(access_count) FROM files"
    ).fetchone()[0] or 0

    return {
        "total_accesses": total_accesses,
        "most_accessed": [dict(r) for r in most_accessed],
    }
