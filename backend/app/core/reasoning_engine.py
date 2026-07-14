"""
ReasoningEngine — Autonomous background thinker for 2nd.brain.

Runs periodically to:
1. OBSERVE: Detect concept clusters and trending topics
2. CONNECT: Find missing links between related files
3. SYNTHESIZE: Generate insights from patterns
4. PROPOSE: Save insights for user review on Dashboard

This is what transforms the tool from a passive RAG pipeline
into a proactive thinking partner.
"""
import asyncio
import json
import time
from typing import List, Dict, Any, Optional
from app.db.connection import get_db_connection
from app.db.repos.memory_repo import MemoryRepo
from app.db.repos.graph_repo import GraphRepo
from app.core.logger import activity_logger


class Insight:
    """A single AI-generated insight."""
    def __init__(self, type: str, title: str, description: str,
                 evidence: List[str] = None, actions: List[str] = None,
                 priority: float = 0.5):
        self.type = type  # "cluster", "missing_link", "contradiction", "trend"
        self.title = title
        self.description = description
        self.evidence = evidence or []
        self.actions = actions or []
        self.priority = priority  # 0-1, higher = more important
        self.created_at = time.time()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": self.type,
            "title": self.title,
            "description": self.description,
            "evidence": self.evidence,
            "actions": self.actions,
            "priority": self.priority,
            "created_at": self.created_at,
        }


class ReasoningEngine:
    """Autonomous background thinker — finds patterns in your knowledge base."""

    # How often to run (6 hours)
    CYCLE_INTERVAL = 6 * 3600
    # Minimum concepts for cluster detection
    MIN_CLUSTER_SIZE = 3
    # Maximum insights per cycle
    MAX_INSIGHTS_PER_CYCLE = 5

    @staticmethod
    async def run_cycle() -> List[Dict[str, Any]]:
        """
        One reasoning cycle: Observe → Connect → Synthesize → Propose.
        Returns list of generated insights.
        """
        activity_logger.info("reasoning", "Starting autonomous reasoning cycle...")
        insights = []

        try:
            # 0. EVOLVE USER MODEL: Analyze chat logs & click patterns to update profile and graph connections
            try:
                from app.services.user_model import UserModel
                await UserModel.evolve_profile()
            except Exception as ue:
                activity_logger.error("reasoning", f"User Model Evolution failed during reasoning cycle: {str(ue)}")

            # 1. OBSERVE: Find concept clusters
            clusters = ReasoningEngine._find_concept_clusters()
            for cluster in clusters[:2]:
                insight = Insight(
                    type="cluster",
                    title=f"Chủ đề nổi bật: {', '.join(cluster['concepts'][:3])}",
                    description=(
                        f"{len(cluster['files'])} files gần đây đều liên quan đến "
                        f"các concepts: {', '.join(cluster['concepts'])}. "
                        f"Có vẻ bạn đang nghiên cứu chủ đề này."
                    ),
                    evidence=cluster['files'][:5],
                    actions=["Tổng hợp thành summary", "Xem graph", "Bỏ qua"],
                    priority=0.7,
                )
                insights.append(insight)

            # 2. CONNECT: Find missing links
            missing = ReasoningEngine._find_missing_connections()
            for link in missing[:2]:
                insight = Insight(
                    type="missing_link",
                    title=f"Kết nối tiềm năng: {link['file_a']} ↔ {link['file_b']}",
                    description=(
                        f"Hai files này cùng thảo luận concept '{link['shared_concept']}' "
                        f"nhưng chưa có liên kết trực tiếp."
                    ),
                    evidence=[link['file_a'], link['file_b']],
                    actions=["Tạo liên kết", "Xem chi tiết", "Bỏ qua"],
                    priority=0.5,
                )
                insights.append(insight)

            # 3. OBSERVE: Knowledge growth stats
            growth = ReasoningEngine._get_knowledge_growth()
            if growth["new_concepts"] > 0:
                insight = Insight(
                    type="trend",
                    title=f"Tri thức phát triển: +{growth['new_concepts']} concepts tuần này",
                    description=(
                        f"Tuần này bạn đã thêm {growth['new_files']} files mới, "
                        f"trích xuất {growth['new_concepts']} concepts mới. "
                        f"Chủ đề nổi bật: {', '.join(growth['top_topics'][:3])}"
                    ),
                    evidence=[],
                    actions=["Xem timeline"],
                    priority=0.3,
                )
                insights.append(insight)

            # 4. PROPOSE: Save insights as memories
            for insight in insights[:ReasoningEngine.MAX_INSIGHTS_PER_CYCLE]:
                await MemoryRepo.add_memory(
                    "insight",
                    insight.title,
                    json.dumps(insight.to_dict(), ensure_ascii=False),
                    generate_embedding=True,
                )

            activity_logger.info(
                "reasoning",
                f"Reasoning cycle complete: {len(insights)} insights generated",
                {"insights_count": len(insights)}
            )

        except Exception as e:
            activity_logger.error("reasoning", f"Reasoning cycle failed: {str(e)}")

        return [i.to_dict() for i in insights]

    @staticmethod
    def _find_concept_clusters() -> List[Dict[str, Any]]:
        """Find clusters of concepts that co-occur across multiple files."""
        conn = get_db_connection()

        # Get concept → files mapping
        concept_files = conn.execute("""
            SELECT n.label as concept, e.source as file_node
            FROM edges e
            JOIN nodes n ON e.target = n.id
            WHERE e.type = 'discusses' AND n.type = 'concept'
        """).fetchall()

        # Build concept → set of files
        concept_to_files: Dict[str, set] = {}
        for row in concept_files:
            concept = row["concept"]
            file_node = row["file_node"].replace("file:", "")
            concept_to_files.setdefault(concept, set()).add(file_node)

        # Find concepts that share files (co-occurring concepts)
        co_occur = conn.execute("""
            SELECT e.source as c1, e.target as c2, e.weight
            FROM edges e
            WHERE e.type = 'co_occurs'
            ORDER BY e.weight DESC
            LIMIT 50
        """).fetchall()

        # Build clusters via connected components (simple union-find)
        parent: Dict[str, str] = {}

        def find(x):
            while parent.get(x, x) != x:
                parent[x] = parent.get(parent[x], parent[x])
                x = parent[x]
            return x

        def union(a, b):
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[rb] = ra

        for row in co_occur:
            c1_label = row["c1"].replace("concept:", "").replace("_", " ")
            c2_label = row["c2"].replace("concept:", "").replace("_", " ")
            union(c1_label, c2_label)

        # Group concepts by cluster root
        clusters_map: Dict[str, List[str]] = {}
        for concept in concept_to_files:
            root = find(concept)
            clusters_map.setdefault(root, []).append(concept)

        # Filter to clusters with MIN_CLUSTER_SIZE+ concepts
        clusters = []
        for root, concepts in clusters_map.items():
            if len(concepts) >= ReasoningEngine.MIN_CLUSTER_SIZE:
                all_files = set()
                for c in concepts:
                    all_files.update(concept_to_files.get(c, set()))
                clusters.append({
                    "concepts": concepts,
                    "files": list(all_files),
                    "size": len(concepts),
                })

        clusters.sort(key=lambda x: -x["size"])
        return clusters

    @staticmethod
    def _find_missing_connections() -> List[Dict[str, Any]]:
        """Find files that share concepts but lack a direct related_to edge."""
        conn = get_db_connection()

        # Pairs of files discussing same concept
        shared = conn.execute("""
            SELECT e1.source as file_a, e2.source as file_b, n.label as concept
            FROM edges e1
            JOIN edges e2 ON e1.target = e2.target AND e1.source < e2.source
            JOIN nodes n ON e1.target = n.id
            WHERE e1.type = 'discusses' AND e2.type = 'discusses' AND n.type = 'concept'
            LIMIT 100
        """).fetchall()

        missing = []
        for row in shared:
            # Check if related_to edge already exists
            existing = conn.execute("""
                SELECT 1 FROM edges 
                WHERE (source = ? AND target = ?) OR (source = ? AND target = ?)
                AND type = 'related_to'
            """, (row["file_a"], row["file_b"], row["file_b"], row["file_a"])).fetchone()

            if not existing:
                missing.append({
                    "file_a": row["file_a"].replace("file:", "").split("/")[-1],
                    "file_b": row["file_b"].replace("file:", "").split("/")[-1],
                    "shared_concept": row["concept"],
                    "file_a_full": row["file_a"],
                    "file_b_full": row["file_b"],
                })

        return missing[:10]

    @staticmethod
    def _get_knowledge_growth() -> Dict[str, Any]:
        """Get knowledge growth statistics for the past week."""
        conn = get_db_connection()
        week_ago = time.time() - 7 * 86400

        new_files = conn.execute(
            "SELECT COUNT(*) FROM files WHERE indexed_at > ?", (week_ago,)
        ).fetchone()[0]

        new_concepts = conn.execute(
            "SELECT COUNT(*) FROM nodes WHERE type = 'concept' AND created_at > ?", (week_ago,)
        ).fetchone()[0]

        top_topics = conn.execute("""
            SELECT n.label, COUNT(e.source) as cnt
            FROM nodes n
            JOIN edges e ON e.target = n.id
            WHERE n.type = 'concept' AND n.created_at > ?
            GROUP BY n.label
            ORDER BY cnt DESC
            LIMIT 5
        """, (week_ago,)).fetchall()

        return {
            "new_files": new_files,
            "new_concepts": new_concepts,
            "top_topics": [r["label"] for r in top_topics],
        }

    @staticmethod
    def get_recent_insights(limit: int = 10) -> List[Dict[str, Any]]:
        """Get recent insights for Dashboard display."""
        conn = get_db_connection()
        rows = conn.execute("""
            SELECT id, key, value, timestamp
            FROM memories
            WHERE type = 'insight'
            ORDER BY timestamp DESC
            LIMIT ?
        """, (limit,)).fetchall()

        results = []
        for r in rows:
            try:
                data = json.loads(r["value"])
                results.append({
                    "id": r["id"],
                    "category": data.get("type", ""),
                    "title": data.get("title", ""),
                    "content": data.get("description", data.get("title", "")),
                    "related_files": data.get("evidence", []),
                    "actions": data.get("actions", []),
                    "priority": data.get("priority", 0.5),
                    "is_dismissed": False,
                    "timestamp": r["timestamp"],
                })
            except Exception:
                results.append({
                    "id": r["id"],
                    "category": "",
                    "title": r["key"],
                    "content": r["key"],
                    "related_files": [],
                    "actions": [],
                    "priority": 0.5,
                    "is_dismissed": False,
                    "timestamp": r["timestamp"],
                })

        return results

    @staticmethod
    async def dismiss_insight(insight_id: int):
        """User dismissed an insight — remove it."""
        MemoryRepo.delete_memory(insight_id)
