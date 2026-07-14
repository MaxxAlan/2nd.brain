"""
GraphRepo — Knowledge Graph nodes and edges CRUD operations.
Extracted from the monolithic SQLiteDB class.
"""
import json
import time
from typing import List, Dict, Any, Optional
from app.db.connection import get_db_connection


class GraphRepo:
    """Repository for nodes and edges tables (Knowledge Graph)."""

    # ── Node CRUD ──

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
            conn.execute("""
            INSERT OR REPLACE INTO nodes (id, type, label, parent_id, path, depth, weight, properties, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (node_id, node_type, label, None, path, depth, weight, props_str, now, now))
            conn.commit()

    # ── Edge CRUD ──

    @staticmethod
    def add_edge(source: str, target: str, rel_type: str, weight: float = 1.0,
                 properties: Dict[str, Any] = None):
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

    # ── Graph Query ──

    @staticmethod
    def get_graph(node_type: str = None, limit: int = 200, offset: int = 0) -> Dict[str, Any]:
        conn = get_db_connection()

        if node_type:
            node_rows = conn.execute(
                "SELECT * FROM nodes WHERE type = ? LIMIT ? OFFSET ?",
                (node_type, limit, offset)
            ).fetchall()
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

        total_nodes = conn.execute("SELECT COUNT(*) FROM nodes").fetchone()[0]

        nodes = []
        for r in node_rows:
            nodes.append({
                "id": r["id"],
                "type": r["type"],
                "label": r["label"],
                "parent_id": r["parent_id"],
                "depth": r["depth"],
                "properties": json.loads(r["properties"] or "{}")
            })

        edges = []
        for r in edge_rows:
            edges.append({
                "source": r["source"],
                "target": r["target"],
                "type": r["type"],
                "weight": r["weight"]
            })

        return {"nodes": nodes, "edges": edges, "total": total_nodes}

    @staticmethod
    def get_node_counts_by_type() -> Dict[str, int]:
        conn = get_db_connection()
        rows = conn.execute("SELECT type, COUNT(*) as cnt FROM nodes GROUP BY type").fetchall()
        return {r["type"]: r["cnt"] for r in rows}

    @staticmethod
    def get_edge_count() -> int:
        conn = get_db_connection()
        return conn.execute("SELECT COUNT(*) FROM edges").fetchone()[0]
