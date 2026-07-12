"""
Neuron Network — Weighted activation + spread for AI reasoning.

Each node is a "neuron" with activation level.
Each edge is a "synapse" with weight (connection strength).

Spread Activation Algorithm:
1. Start at query node(s)
2. Activate neighboring nodes based on edge weights
3. Decay activation over distance
4. Collect top-K activated nodes as "relevant context"

This mimics how human memory works:
  "Docker" → activates "Container" → activates "Kubernetes" → activates "DevOps"
"""
import time
import math
from typing import Dict, Any, List, Set, Tuple
from app.db.sqlite import get_db_connection


class NeuronNetwork:
    """Weighted activation network for AI reasoning."""

    DECAY_FACTOR = 0.6    # Activation decays by 60% per hop
    MIN_ACTIVATION = 0.05 # Below this, stop spreading
    MAX_HOPS = 4          # Maximum spread distance
    TOP_K = 15            # Return top-K activated neurons

    @staticmethod
    def activate(node_ids: List[str], query: str = "", intensity: float = 1.0) -> List[Dict[str, Any]]:
        """
        Spread activation from given nodes.
        Returns activated neurons sorted by activation level.
        """
        conn = get_db_connection()
        activated: Dict[str, float] = {}
        visited: Set[str] = set()
        
        # Seed activation
        for nid in node_ids:
            activated[nid] = intensity
            # Boost activation based on node weight
            node = conn.execute("SELECT weight FROM nodes WHERE id = ?", (nid,)).fetchone()
            if node:
                activated[nid] *= node["weight"]
        
        # BFS spread activation
        frontier = list(node_ids)
        hop = 0
        
        while frontier and hop < NeuronNetwork.MAX_HOPS:
            next_frontier = []
            
            for current_id in frontier:
                if current_id in visited:
                    continue
                visited.add(current_id)
                
                current_activation = activated.get(current_id, 0)
                if current_activation < NeuronNetwork.MIN_ACTIVATION:
                    continue
                
                # Get outgoing edges (strongest connections first)
                edges = conn.execute("""
                    SELECT target, weight, type 
                    FROM edges 
                    WHERE source = ? 
                    ORDER BY weight DESC
                    LIMIT 20
                """, (current_id,)).fetchall()
                
                # Get incoming edges (what points TO this node)
                incoming = conn.execute("""
                    SELECT source, weight, type 
                    FROM edges 
                    WHERE target = ? 
                    ORDER BY weight DESC
                    LIMIT 20
                """, (current_id,)).fetchall()
                
                for edge in edges:
                    neighbor_id = edge["target"]
                    if neighbor_id in visited:
                        continue
                    
                    # Activation = current × weight × decay
                    spread = current_activation * edge["weight"] * NeuronNetwork.DECAY_FACTOR
                    
                    # Edge type bonus (is_a > contains > related_to)
                    type_bonus = {"is_a": 1.2, "contains": 1.1, "imports": 1.05}.get(edge["type"], 1.0)
                    spread *= type_bonus
                    
                    if neighbor_id not in activated or activated[neighbor_id] < spread:
                        activated[neighbor_id] = spread
                        next_frontier.append(neighbor_id)
                
                for edge in incoming:
                    neighbor_id = edge["source"]
                    if neighbor_id in visited:
                        continue
                    
                    spread = current_activation * edge["weight"] * NeuronNetwork.DECAY_FACTOR * 0.8  # incoming slightly weaker
                    
                    if neighbor_id not in activated or activated[neighbor_id] < spread:
                        activated[neighbor_id] = spread
                        next_frontier.append(neighbor_id)
            
            frontier = next_frontier
            hop += 1
        
        # Collect results with node details
        results = []
        for nid, activation in sorted(activated.items(), key=lambda x: -x[1]):
            if nid in visited and activation >= NeuronNetwork.MIN_ACTIVATION:
                node = conn.execute("""
                    SELECT id, type, label, path, depth, weight, properties
                    FROM nodes WHERE id = ?
                """, (nid,)).fetchone()
                
                if node:
                    results.append({
                        "id": node["id"],
                        "type": node["type"],
                        "label": node["label"],
                        "path": node["path"],
                        "depth": node["depth"],
                        "activation": round(activation, 4),
                        "node_weight": node["weight"],
                        "properties": node["properties"],
                    })
        
        return results[:NeuronNetwork.TOP_K]

    @staticmethod
    def strengthen_edge(source: str, target: str, rel_type: str, amount: float = 0.1):
        """Strengthen a connection (learning)."""
        conn = get_db_connection()
        now = time.time()
        
        existing = conn.execute("""
            SELECT weight FROM edges 
            WHERE source = ? AND target = ? AND type = ?
        """, (source, target, rel_type)).fetchone()
        
        if existing:
            new_weight = min(1.0, existing["weight"] + amount)
            conn.execute("""
                UPDATE edges SET weight = ?, created_at = ?
                WHERE source = ? AND target = ? AND type = ?
            """, (new_weight, now, source, target, rel_type))
        else:
            conn.execute("""
                INSERT INTO edges (source, target, type, weight, activation, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (source, target, rel_type, min(1.0, amount), amount, now))
        
        conn.commit()

    @staticmethod
    def weaken_edge(source: str, target: str, rel_type: str, amount: float = 0.05):
        """Weaken a connection (forgetting)."""
        conn = get_db_connection()
        
        existing = conn.execute("""
            SELECT weight FROM edges 
            WHERE source = ? AND target = ? AND type = ?
        """, (source, target, rel_type)).fetchone()
        
        if existing:
            new_weight = max(0.01, existing["weight"] - amount)
            conn.execute("""
                UPDATE edges SET weight = ?
                WHERE source = ? AND target = ? AND type = ?
            """, (new_weight, source, target, rel_type))
            conn.commit()

    @staticmethod
    def get_strongest_connections(node_id: str, limit: int = 10) -> List[Dict[str, Any]]:
        """Get strongest connections from a node."""
        conn = get_db_connection()
        rows = conn.execute("""
            SELECT e.target, e.weight, e.type, n.label, n.type as node_type
            FROM edges e
            JOIN nodes n ON e.target = n.id
            WHERE e.source = ?
            ORDER BY e.weight DESC
            LIMIT ?
        """, (node_id, limit)).fetchall()
        
        return [dict(r) for r in rows]

    @staticmethod
    def find_related_concepts(query_nodes: List[str], max_results: int = 10) -> List[Dict[str, Any]]:
        """Find concepts related to given nodes via spread activation."""
        activated = NeuronNetwork.activate(query_nodes)
        
        # Filter out the query nodes themselves
        query_set = set(query_nodes)
        return [r for r in activated if r["id"] not in query_set][:max_results]

    @staticmethod
    def get_network_stats() -> Dict[str, Any]:
        """Get network statistics."""
        conn = get_db_connection()
        
        total_edges = conn.execute("SELECT COUNT(*) FROM edges").fetchone()[0]
        avg_weight = conn.execute("SELECT AVG(weight) FROM edges").fetchone()[0] or 0
        max_weight = conn.execute("SELECT MAX(weight) FROM edges").fetchone()[0] or 0
        min_weight = conn.execute("SELECT MIN(weight) FROM edges").fetchone()[0] or 0
        
        # Most connected nodes
        most_connected = conn.execute("""
            SELECT n.id, n.label, n.type, COUNT(e.source) as connections
            FROM nodes n
            LEFT JOIN edges e ON n.id = e.source OR n.id = e.target
            GROUP BY n.id
            ORDER BY connections DESC
            LIMIT 10
        """).fetchall()
        
        # Strongest edges
        strongest = conn.execute("""
            SELECT source, target, type, weight
            FROM edges
            ORDER BY weight DESC
            LIMIT 10
        """).fetchall()
        
        return {
            "total_edges": total_edges,
            "avg_weight": round(avg_weight, 3),
            "max_weight": round(max_weight, 3),
            "min_weight": round(min_weight, 3),
            "most_connected": [dict(r) for r in most_connected],
            "strongest_edges": [dict(r) for r in strongest],
        }

    @staticmethod
    def decay_all(factor: float = 0.99):
        """Global decay — weaken all edges slightly (simulates forgetting)."""
        conn = get_db_connection()
        conn.execute("""
            UPDATE edges SET weight = MAX(0.01, weight * ?)
        """, (factor,))
        conn.commit()
