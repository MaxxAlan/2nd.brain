import asyncio
import math
import time
from typing import List, Dict, Any
from app.db.sqlite import SQLiteDB, get_db_connection
from app.db.vector import VectorDB
from app.services.ollama_client import LLMService

class HybridSearch:
    @staticmethod
    async def search(query: str, limit: int = 10, k: int = 60, query_vector: List[float] = None, focus_file_path: str = None) -> List[Dict[str, Any]]:
        """
        Performs Graph-Augmented Hybrid Search (G-RAG) using RRF and Spread Activation.
        Combines SQLite FTS5 (Keyword), LanceDB (Semantic) and Graph activations.
        """
        if not query.strip():
            return []
            
        conn = get_db_connection()
        
        # Check if we should focus on a specific file path
        focused_file_id = None
        if focus_file_path:
            row = conn.execute("SELECT id FROM files WHERE path = ?", (focus_file_path,)).fetchone()
            if row:
                focused_file_id = row["id"]
        
        # 0. G-RAG: Entity Extraction
        all_nodes = conn.execute("SELECT id, label, type, parent_id FROM nodes").fetchall()
        matched_node_ids = []
        query_lower = query.lower()
        for node in all_nodes:
            label_lower = node["label"].lower()
            if len(label_lower) >= 3 and label_lower in query_lower:
                matched_node_ids.append(node["id"])
                
        # 0b. G-RAG: Spread Activation
        graph_file_activations = {}
        
        # Always seed spread activation with user profile node to personalise search context
        seed_nodes = list(matched_node_ids)
        user_node_exists = conn.execute("SELECT 1 FROM nodes WHERE id = ?", ("user:profile",)).fetchone()
        if user_node_exists:
            seed_nodes.append("user:profile")
 
        if seed_nodes:
            try:
                from app.core.neuron_network import NeuronNetwork
                activated = NeuronNetwork.activate(seed_nodes, intensity=1.0)
                for item in activated:
                    nid = item["id"]
                    activation = item["activation"]
                    
                    if nid.startswith("file:"):
                        file_path = nid.split("file:", 1)[1]
                        row = conn.execute("SELECT id FROM files WHERE path = ?", (file_path,)).fetchone()
                        if row:
                            fid = row["id"]
                            # If we are focused on a specific file, only keep activations for that file
                            if focused_file_id is None or fid == focused_file_id:
                                graph_file_activations[fid] = max(graph_file_activations.get(fid, 0.0), activation)
                    else:
                        p_row = conn.execute("SELECT parent_id FROM nodes WHERE id = ?", (nid,)).fetchone()
                        if p_row and p_row["parent_id"] and p_row["parent_id"].startswith("file:"):
                            file_path = p_row["parent_id"].split("file:", 1)[1]
                            row = conn.execute("SELECT id FROM files WHERE path = ?", (file_path,)).fetchone()
                            if row:
                                fid = row["id"]
                                if focused_file_id is None or fid == focused_file_id:
                                    graph_file_activations[fid] = max(graph_file_activations.get(fid, 0.0), activation * 0.9)
            except Exception as e:
                print(f"Error running G-RAG Spread Activation: {str(e)}")
            
        # 1. Fetch Keyword results (FTS5)
        keyword_results = SQLiteDB.keyword_search(query, limit=50, file_id=focused_file_id)
        
        # 2. Fetch Semantic results (Vector)
        if query_vector is None:
            query_vector = await LLMService.get_embedding(query)
            
        vector_where = f"file_id = {focused_file_id}" if focused_file_id is not None else None
        vector_results = VectorDB.search_similarity(query_vector, limit=50, where=vector_where)
        
        # 3. Perform Reciprocal Rank Fusion (RRF) with Graph score boost
        rrf_scores = {}
        chunk_details = {}
        
        # Rank keyword results
        for rank, res in enumerate(keyword_results, start=1):
            key = (res["file_id"], res["chunk_index"])
            rrf_scores[key] = rrf_scores.get(key, 0.0) + (1.0 / (k + rank))
            chunk_details[key] = {
                "file_id": res["file_id"],
                "chunk_index": res["chunk_index"],
                "content": res["content"],
                "path": res["path"],
                "filename": res["filename"],
                "search_types": ["keyword"]
            }
            
        # Rank vector results
        file_meta_cache = {}
        
        def get_file_meta(fid: int):
            if fid not in file_meta_cache:
                row = conn.execute("SELECT path, filename FROM files WHERE id = ?", (fid,)).fetchone()
                if row:
                    file_meta_cache[fid] = (row["path"], row["filename"])
                else:
                    file_meta_cache[fid] = ("", "")
            return file_meta_cache[fid]
            
        for rank, res in enumerate(vector_results, start=1):
            fid = res.get("file_id")
            c_idx = res.get("chunk_index")
            content = res.get("content", "")
            
            if fid is None or c_idx is None:
                continue
                
            key = (fid, c_idx)
            rrf_scores[key] = rrf_scores.get(key, 0.0) + (1.0 / (k + rank))
            
            if key in chunk_details:
                chunk_details[key]["search_types"].append("semantic")
            else:
                path, filename = get_file_meta(fid)
                chunk_details[key] = {
                    "file_id": fid,
                    "chunk_index": c_idx,
                    "content": content,
                    "path": path,
                    "filename": filename,
                    "search_types": ["semantic"]
                }
                
        # 3b. Apply Graph Score Booster
        for key in rrf_scores:
            fid, c_idx = key
            activation = graph_file_activations.get(fid, 0.0)
            if activation > 0:
                rrf_scores[key] += 1.5 * activation
                chunk_details[key]["search_types"].append("graph_boosted")

        # 3c. Apply Temporal Score Booster (access frequency + recency)
        file_ids = list({key[0] for key in rrf_scores})
        if file_ids:
            placeholders = ",".join("?" for _ in file_ids)
            temporal_rows = conn.execute(f"""
                SELECT id, access_count, last_accessed, indexed_at
                FROM files WHERE id IN ({placeholders})
            """, file_ids).fetchall()
            temporal_map = {r["id"]: (r["access_count"] or 0, r["last_accessed"] or 0, r["indexed_at"] or 0) for r in temporal_rows}

            now = time.time()
            for key in rrf_scores:
                fid = key[0]
                access_count, last_accessed, indexed_at = temporal_map.get(fid, (0, 0, 0))

                # Frequency boost: log scale, max ~0.3
                freq_boost = 0.3 * math.log(access_count + 1) / math.log(100)

                # Recency boost: files accessed in last 30 days get up to 0.2
                if last_accessed > 0:
                    days_since = (now - last_accessed) / 86400
                    recency_boost = 0.2 * max(0.0, 1.0 - days_since / 30)
                elif indexed_at > 0:
                    days_since = (now - indexed_at) / 86400
                    recency_boost = 0.1 * max(0.0, 1.0 - days_since / 60)
                else:
                    recency_boost = 0.0

                temporal_total = freq_boost + recency_boost
                if temporal_total > 0:
                    rrf_scores[key] += temporal_total
                    chunk_details[key]["search_types"].append("temporal_boosted")
                
        # 4. Sort by RRF score descending
        sorted_keys = sorted(rrf_scores.keys(), key=lambda x: rrf_scores[x], reverse=True)
        
        # 5. Compile top results
        top_results = []
        for key in sorted_keys[:limit]:
            detail = chunk_details[key]
            detail["rrf_score"] = rrf_scores[key]
            top_results.append(detail)
            
        # 6. G-RAG: Context Enrichment
        # If highly activated files are not present in top results, inject them as auxiliary context
        top_active_files = sorted(graph_file_activations.items(), key=lambda x: x[1], reverse=True)
        included_file_ids = {key[0] for key in sorted_keys[:limit]}
        
        enriched_chunks = []
        for fid, activation in top_active_files:
            if activation < 0.15:
                continue
            if fid in included_file_ids:
                continue
                
            # Fetch the first chunk of this highly relevant file
            enriched_row = conn.execute("""
                SELECT c.chunk_index, c.content, f.path, f.filename
                FROM chunks c
                JOIN files f ON c.file_id = f.id
                WHERE c.file_id = ?
                ORDER BY c.chunk_index ASC
                LIMIT 1
            """, (fid,)).fetchone()
            
            if enriched_row:
                enriched_chunks.append({
                    "file_id": fid,
                    "chunk_index": enriched_row["chunk_index"],
                    "content": enriched_row["content"],
                    "path": enriched_row["path"],
                    "filename": enriched_row["filename"],
                    "search_types": ["graph_augmented"],
                    "rrf_score": 1.5 * activation
                })
                # Only enrich up to 2 files to avoid context overflow
                if len(enriched_chunks) >= 2:
                    break
                    
        top_results.extend(enriched_chunks)
        
        return top_results
