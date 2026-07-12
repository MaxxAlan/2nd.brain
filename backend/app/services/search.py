import asyncio
from typing import List, Dict, Any
from app.db.sqlite import SQLiteDB, get_db_connection
from app.db.vector import VectorDB
from app.services.ollama_client import LLMService

class HybridSearch:
    @staticmethod
    async def search(query: str, limit: int = 10, k: int = 60, query_vector: List[float] = None) -> List[Dict[str, Any]]:
        """
        Performs Hybrid Search using Reciprocal Rank Fusion (RRF).
        Combines SQLite FTS5 (Keyword) and LanceDB (Semantic) search.
        """
        if not query.strip():
            return []
            
        # 1. Fetch Keyword results (FTS5)
        keyword_results = SQLiteDB.keyword_search(query, limit=50)
        
        # 2. Fetch Semantic results (Vector)
        if query_vector is None:
            query_vector = await LLMService.get_embedding(query)
        vector_results = VectorDB.search_similarity(query_vector, limit=50)
        
        # 3. Perform Reciprocal Rank Fusion (RRF)
        # Unique key is (file_id, chunk_index)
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
        # VectorDB search results have fields: file_id, chunk_index, content
        # Note: Vector DB doesn't store file paths, so we'll look them up.
        file_meta_cache = {}
        
        # Helper to query path & filename by file_id
        def get_file_meta(fid: int):
            if fid not in file_meta_cache:
                conn = get_db_connection()
                row = conn.execute("SELECT path, filename FROM files WHERE id = ?", (fid,)).fetchone()
                conn.close()
                if row:
                    file_meta_cache[fid] = (row["path"], row["filename"])
                else:
                    file_meta_cache[fid] = ("", "")
            return file_meta_cache[fid]
            
        for rank, res in enumerate(vector_results, start=1):
            # VectorDB items might have keys depending on LanceDB serialization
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
                
        # 4. Sort by RRF score descending
        sorted_keys = sorted(rrf_scores.keys(), key=lambda x: rrf_scores[x], reverse=True)
        
        # 5. Compile top results
        top_results = []
        for key in sorted_keys[:limit]:
            detail = chunk_details[key]
            detail["rrf_score"] = rrf_scores[key]
            top_results.append(detail)
            
        return top_results
