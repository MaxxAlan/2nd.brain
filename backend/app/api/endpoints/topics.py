import time
import json
from typing import Optional, List
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app.db.connection import get_db_connection
from app.db.repos.graph_repo import GraphRepo
from app.core.logger import activity_logger

router = APIRouter()

class TopicPayload(BaseModel):
    name: str
    description: Optional[str] = ""
    parent_id: Optional[str] = None
    color: Optional[str] = "#6366f1"
    icon: Optional[str] = "📁"

class AssignFilesPayload(BaseModel):
    file_ids: List[int]

class ReorderPayload(BaseModel):
    topic_ids: List[str]


def _build_topic_tree(topics):
    """Build nested tree from flat topic list."""
    by_id = {}
    for t in topics:
        t["children"] = []
        by_id[t["id"]] = t
    roots = []
    for t in topics:
        if t["parent_id"] and t["parent_id"] in by_id:
            by_id[t["parent_id"]]["children"].append(t)
        else:
            roots.append(t)
    return roots


# ── CRUD ──

@router.get("/")
async def list_topics():
    conn = get_db_connection()
    rows = conn.execute("SELECT * FROM topics ORDER BY sort_order, name").fetchall()
    topics = [dict(r) for r in rows]

    # Attach file counts
    for t in topics:
        t["file_count"] = conn.execute(
            "SELECT COUNT(*) FROM file_topics WHERE topic_id = ?", (t["id"],)
        ).fetchone()[0]

    return _build_topic_tree(topics)


@router.post("/")
async def create_topic(payload: TopicPayload):
    conn = get_db_connection()
    now = time.time()
    topic_id = f"topic:{payload.name.lower().replace(' ', '_').replace('/', '_')}"

    # Check duplicate
    existing = conn.execute("SELECT id FROM topics WHERE id = ?", (topic_id,)).fetchone()
    if existing:
        raise HTTPException(status_code=409, detail=f"Topic '{payload.name}' already exists")

    # Validate parent
    if payload.parent_id:
        parent = conn.execute("SELECT id FROM topics WHERE id = ?", (payload.parent_id,)).fetchone()
        if not parent:
            raise HTTPException(status_code=404, detail="Parent topic not found")

    conn.execute("""
        INSERT INTO topics (id, name, description, parent_id, color, icon, sort_order, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?)
    """, (topic_id, payload.name, payload.description, payload.parent_id, payload.color, payload.icon, now, now))
    conn.commit()

    # Also create node in knowledge graph
    GraphRepo.add_node(topic_id, "topic", payload.name,
                       properties={"color": payload.color, "icon": payload.icon},
                       parent_id=payload.parent_id)

    # Edge to parent topic if exists
    if payload.parent_id:
        GraphRepo.add_edge(payload.parent_id, topic_id, "contains", 1.0)

    activity_logger.info("topics", f"Created topic: {payload.name}")
    return {"id": topic_id, "name": payload.name, "status": "created"}


@router.put("/{topic_id}")
async def update_topic(topic_id: str, payload: TopicPayload):
    conn = get_db_connection()
    existing = conn.execute("SELECT * FROM topics WHERE id = ?", (topic_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Topic not found")

    now = time.time()
    conn.execute("""
        UPDATE topics SET name = ?, description = ?, color = ?, icon = ?, updated_at = ?
        WHERE id = ?
    """, (payload.name, payload.description, payload.color, payload.icon, now, topic_id))
    conn.commit()

    # Update graph node label
    GraphRepo.add_node(topic_id, "topic", payload.name,
                       properties={"color": payload.color, "icon": payload.icon},
                       parent_id=existing["parent_id"])

    return {"id": topic_id, "status": "updated"}


@router.delete("/{topic_id}")
async def delete_topic(topic_id: str):
    conn = get_db_connection()
    existing = conn.execute("SELECT * FROM topics WHERE id = ?", (topic_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Topic not found")

    # Re-parent children to this topic's parent
    conn.execute("UPDATE topics SET parent_id = ? WHERE parent_id = ?",
                 (existing["parent_id"], topic_id))

    # Remove file assignments
    conn.execute("DELETE FROM file_topics WHERE topic_id = ?", (topic_id,))

    # Remove topic
    conn.execute("DELETE FROM topics WHERE id = ?", (topic_id,))
    conn.commit()

    activity_logger.info("topics", f"Deleted topic: {existing['name']}")
    return {"status": "deleted"}


# ── File assignment ──

@router.get("/{topic_id}/files")
async def get_topic_files(topic_id: str):
    conn = get_db_connection()
    existing = conn.execute("SELECT id FROM topics WHERE id = ?", (topic_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Topic not found")

    rows = conn.execute("""
        SELECT f.id, f.path, f.filename, f.extension, f.size_bytes, f.summary,
               ft.assigned_at
        FROM file_topics ft
        JOIN files f ON f.id = ft.file_id
        WHERE ft.topic_id = ?
        ORDER BY ft.assigned_at DESC
    """, (topic_id,)).fetchall()
    return [dict(r) for r in rows]


@router.post("/{topic_id}/files")
async def assign_files_to_topic(topic_id: str, payload: AssignFilesPayload):
    conn = get_db_connection()
    existing = conn.execute("SELECT id FROM topics WHERE id = ?", (topic_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Topic not found")

    now = time.time()
    assigned = 0
    for fid in payload.file_ids:
        file_row = conn.execute("SELECT id, path, filename FROM files WHERE id = ?", (fid,)).fetchone()
        if not file_row:
            continue
        try:
            conn.execute(
                "INSERT OR IGNORE INTO file_topics (file_id, topic_id, assigned_at) VALUES (?, ?, ?)",
                (fid, topic_id, now)
            )
            assigned += 1

            # Create graph edge: file -> topic
            file_node_id = f"file:{file_row['path']}"
            GraphRepo.add_edge(file_node_id, topic_id, "belongs_to", 0.9)
        except Exception:
            pass

    conn.commit()
    activity_logger.info("topics", f"Assigned {assigned} files to topic {topic_id}")
    return {"assigned": assigned}


@router.delete("/{topic_id}/files/{file_id}")
async def remove_file_from_topic(topic_id: str, file_id: int):
    conn = get_db_connection()
    conn.execute("DELETE FROM file_topics WHERE file_id = ? AND topic_id = ?", (file_id, topic_id))

    # Remove graph edge
    file_row = conn.execute("SELECT path FROM files WHERE id = ?", (file_id,)).fetchone()
    if file_row:
        conn.execute("""
            DELETE FROM edges WHERE source = ? AND target = ? AND type = 'belongs_to'
        """, (f"file:{file_row['path']}", topic_id))

    conn.commit()
    return {"status": "removed"}


# ── Cross-links between topics ──

@router.post("/{topic_id}/links/{target_topic_id}")
async def link_topics(topic_id: str, target_topic_id: str):
    conn = get_db_connection()
    t1 = conn.execute("SELECT id FROM topics WHERE id = ?", (topic_id,)).fetchone()
    t2 = conn.execute("SELECT id FROM topics WHERE id = ?", (target_topic_id,)).fetchone()
    if not t1 or not t2:
        raise HTTPException(status_code=404, detail="Topic not found")

    GraphRepo.add_edge(topic_id, target_topic_id, "links_to", 0.8)
    GraphRepo.add_edge(target_topic_id, topic_id, "links_to", 0.8)
    return {"status": "linked"}


@router.delete("/{topic_id}/links/{target_topic_id}")
async def unlink_topics(topic_id: str, target_topic_id: str):
    conn = get_db_connection()
    conn.execute("""
        DELETE FROM edges
        WHERE type = 'links_to'
        AND ((source = ? AND target = ?) OR (source = ? AND target = ?))
    """, (topic_id, target_topic_id, target_topic_id, topic_id))
    conn.commit()
    return {"status": "unlinked"}


# ── Reorder ──

@router.put("/reorder")
async def reorder_topics(payload: ReorderPayload):
    conn = get_db_connection()
    for idx, tid in enumerate(payload.topic_ids):
        conn.execute("UPDATE topics SET sort_order = ?, updated_at = ? WHERE id = ?",
                     (idx, time.time(), tid))
    conn.commit()
    return {"status": "reordered"}


# ── Get all topics flat (for dropdowns/assignment) ──

@router.get("/flat")
async def list_topics_flat():
    conn = get_db_connection()
    rows = conn.execute("SELECT id, name, parent_id, color, icon FROM topics ORDER BY sort_order, name").fetchall()
    return [dict(r) for r in rows]
