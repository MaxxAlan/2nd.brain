"""
Knowledge Tree — B-tree-like hierarchical structure for knowledge graph.

Tree hierarchy:
  Root
  ├── Projects
  │   ├── Project A
  │   │   ├── Files
  │   │   │   ├── file1.py
  │   │   │   └── file2.js
  │   │   └── Concepts
  │   │       ├── Authentication
  │   │       └── Database
  │   └── Project B
  ├── Technologies
  │   ├── Python
  │   │   └── Libraries
  │   │       ├── FastAPI
  │   │       └── SQLAlchemy
  │   └── JavaScript
  └── Topics
      ├── Machine Learning
      └── Web Development

Uses materialized path for O(1) ancestor/descendant queries.
"""
import time
from typing import Dict, Any, List, Optional
from app.db.sqlite import get_db_connection


class KnowledgeTree:
    """B-tree-like hierarchical knowledge structure."""

    # Node type hierarchy (child types allowed under parent types)
    TYPE_HIERARCHY = {
        "root": ["project", "technology", "topic"],
        "project": ["file", "concept", "module"],
        "file": ["section", "function", "class"],
        "technology": ["library", "framework", "tool"],
        "topic": ["subtopic", "concept"],
        "concept": [],
        "module": ["file", "class", "function"],
        "section": ["function", "class"],
        "class": ["function"],
        "function": [],
        "library": [],
        "framework": [],
        "tool": [],
        "subtopic": ["concept"],
        "tag": [],
        "keyword": [],
        "author": [],
        "commit": [],
    }

    @staticmethod
    def build_tree_from_files():
        """Build knowledge tree from existing files in database."""
        conn = get_db_connection()
        
        # Get all files grouped by project (parent directory)
        files = conn.execute("""
            SELECT id, path, filename, extension 
            FROM files 
            ORDER BY path
        """).fetchall()
        
        if not files:
            return
        
        projects = {}
        for f in files:
            # Extract project from path (parent directory)
            parts = f["path"].split("/")
            if len(parts) >= 3:
                project = parts[-2]  # parent directory
            else:
                project = "root"
            
            if project not in projects:
                projects[project] = []
            projects[project].append(dict(f))
        
        # Create tree nodes
        now = time.time()
        
        # Root node
        conn.execute("""
            INSERT OR REPLACE INTO nodes (id, type, label, parent_id, path, depth, weight, properties, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, ("root", "root", "Knowledge Base", None, "/", 0, 1.0, "{}", now, now))
        
        for project_name, project_files in projects.items():
            # Project node
            project_id = f"project:{project_name.lower().replace(' ', '_')}"
            project_path = f"/{project_name.lower().replace(' ', '_')}"
            
            conn.execute("""
                INSERT OR REPLACE INTO nodes (id, type, label, parent_id, path, depth, weight, properties, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (project_id, "project", project_name, "root", project_path, 1, 1.0, "{}", now, now))
            
            conn.execute("""
                INSERT OR IGNORE INTO edges (source, target, type, weight, activation, properties, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, ("root", project_id, "contains", 1.0, 1.0, None, now))
            
            for f in project_files:
                # File node
                file_id = f"file:{f['path']}"
                file_path = f"{project_path}/{f['filename'].lower().replace(' ', '_')}"
                
                conn.execute("""
                    INSERT OR REPLACE INTO nodes (id, type, label, parent_id, path, depth, weight, properties, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (file_id, "file", f["filename"], project_id, file_path, 2, 0.8, 
                      f'{{"extension": "{f["extension"]}"}}', now, now))
                
                conn.execute("""
                    INSERT OR IGNORE INTO edges (source, target, type, weight, activation, properties, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (project_id, file_id, "contains", 0.8, 0.8, None, now))
        
        conn.commit()

    @staticmethod
    def get_children(node_id: str) -> List[Dict[str, Any]]:
        """Get direct children of a node (O(1) with index)."""
        conn = get_db_connection()
        rows = conn.execute("""
            SELECT id, type, label, path, depth, weight, properties
            FROM nodes WHERE parent_id = ?
            ORDER BY label
        """, (node_id,)).fetchall()
        return [dict(r) for r in rows]

    @staticmethod
    def get_descendants(node_id: str, max_depth: int = 10) -> List[Dict[str, Any]]:
        """Get all descendants using materialized path (B-tree range query)."""
        conn = get_db_connection()
        node = conn.execute("SELECT path FROM nodes WHERE id = ?", (node_id,)).fetchone()
        if not node or not node["path"]:
            return []
        
        rows = conn.execute("""
            SELECT id, type, label, path, depth, weight, properties
            FROM nodes 
            WHERE path LIKE ? AND id != ?
            AND depth <= ?
            ORDER BY path
        """, (f"{node['path']}%", node_id, node["depth"] + max_depth)).fetchall()
        return [dict(r) for r in rows]

    @staticmethod
    def get_ancestors(node_id: str) -> List[Dict[str, Any]]:
        """Get all ancestors from node to root."""
        conn = get_db_connection()
        ancestors = []
        current_id = node_id
        
        for _ in range(20):  # max depth safety
            row = conn.execute("""
                SELECT id, type, label, parent_id, path, depth, weight
                FROM nodes WHERE id = ?
            """, (current_id,)).fetchone()
            
            if not row or not row["parent_id"]:
                break
            
            ancestors.append(dict(row))
            current_id = row["parent_id"]
        
        ancestors.reverse()
        return ancestors

    @staticmethod
    def find_by_path(path: str) -> Optional[Dict[str, Any]]:
        """Find node by materialized path (exact match)."""
        conn = get_db_connection()
        row = conn.execute("""
            SELECT id, type, label, path, depth, weight, properties
            FROM nodes WHERE path = ?
        """, (path,)).fetchone()
        return dict(row) if row else None

    @staticmethod
    def find_by_type(node_type: str, limit: int = 100) -> List[Dict[str, Any]]:
        """Find all nodes of a given type."""
        conn = get_db_connection()
        rows = conn.execute("""
            SELECT id, type, label, path, depth, weight, properties
            FROM nodes WHERE type = ?
            ORDER BY weight DESC, label
            LIMIT ?
        """, (node_type, limit)).fetchall()
        return [dict(r) for r in rows]

    @staticmethod
    def search_nodes(query: str, limit: int = 20) -> List[Dict[str, Any]]:
        """Search nodes by label (fuzzy match)."""
        conn = get_db_connection()
        rows = conn.execute("""
            SELECT id, type, label, path, depth, weight, properties
            FROM nodes 
            WHERE label LIKE ? OR id LIKE ?
            ORDER BY weight DESC
            LIMIT ?
        """, (f"%{query}%", f"%{query}%", limit)).fetchall()
        return [dict(r) for r in rows]

    @staticmethod
    def get_tree_stats() -> Dict[str, Any]:
        """Get tree statistics."""
        conn = get_db_connection()
        
        total = conn.execute("SELECT COUNT(*) FROM nodes").fetchone()[0]
        by_type = conn.execute("""
            SELECT type, COUNT(*) as count 
            FROM nodes 
            GROUP BY type 
            ORDER BY count DESC
        """).fetchall()
        
        max_depth = conn.execute("SELECT MAX(depth) FROM nodes").fetchone()[0] or 0
        
        total_edges = conn.execute("SELECT COUNT(*) FROM edges").fetchone()[0]
        avg_weight = conn.execute("SELECT AVG(weight) FROM edges").fetchone()[0] or 0
        
        return {
            "total_nodes": total,
            "total_edges": total_edges,
            "max_depth": max_depth,
            "avg_edge_weight": round(avg_weight, 3),
            "by_type": {r["type"]: r["count"] for r in by_type},
        }

    @staticmethod
    def get_context_for_node(node_id: str, depth: int = 2) -> Dict[str, Any]:
        """Get full context: ancestors + self + children + siblings."""
        ancestors = KnowledgeTree.get_ancestors(node_id)
        children = KnowledgeTree.get_children(node_id)
        
        # Get siblings (same parent)
        siblings = []
        if ancestors:
            parent_id = ancestors[-1]["id"]
            all_children = KnowledgeTree.get_children(parent_id)
            siblings = [c for c in all_children if c["id"] != node_id]
        
        return {
            "ancestors": ancestors,
            "siblings": siblings,
            "children": children,
        }
