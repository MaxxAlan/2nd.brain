import lancedb
import os
from typing import List, Dict, Any
from app.config import settings

class VectorDB:
    _db = None
    _table = None

    @classmethod
    def get_db(cls):
        if cls._db is None:
            os.makedirs(settings.LANCE_DB_PATH, exist_ok=True)
            cls._db = lancedb.connect(settings.LANCE_DB_PATH)
        return cls._db

    @classmethod
    def get_table(cls):
        db = cls.get_db()
        table_name = "chunks"
        
        if cls._table is None:
            # Check if table exists in database
            if table_name in db.table_names():
                cls._table = db.open_table(table_name)
        return cls._table

    @classmethod
    def add_chunks(cls, chunks_data: List[Dict[str, Any]]):
        """
        Adds or appends chunks with vectors to the LanceDB table.
        chunks_data: List of dicts, each containing:
          - id: str (e.g., "file_id::chunk_index")
          - file_id: int
          - chunk_index: int
          - content: str
          - vector: List[float]
        """
        if not chunks_data:
            return
            
        db = cls.get_db()
        table_name = "chunks"
        
        table = cls.get_table()
        if table is None:
            # Table doesn't exist, create it with the first batch of data
            cls._table = db.create_table(table_name, data=chunks_data)
        else:
            # Table exists, add data (LanceDB automatically appends and indexes)
            table.add(chunks_data)

    @classmethod
    def delete_chunks_by_file_id(cls, file_id: int):
        """Deletes all chunks belonging to a specific file ID."""
        table = cls.get_table()
        if table is not None:
            try:
                table.delete(f"file_id = {file_id}")
            except Exception as e:
                # If deletion fails or schema is empty, ignore
                pass

    @classmethod
    def search_similarity(cls, query_vector: List[float], limit: int = 5, where: str = None) -> List[Dict[str, Any]]:
        """Performs cosine/L2 vector similarity search with optional SQL-like where filter."""
        table = cls.get_table()
        if table is None:
            return []
            
        try:
            # Check if table has data (LanceDB throws on empty table search)
            if table.count_rows() == 0:
                return []
            # Performs vector search
            search_builder = table.search(query_vector).metric("cosine").limit(limit)
            if where:
                search_builder = search_builder.where(where)
            results = search_builder.to_list()
            return results
        except Exception as e:
            print(f"Error in vector search: {str(e)}")
            return []

    @classmethod
    def find_similar_files(cls, file_id: int, limit: int = 5, min_score: float = 0.65) -> List[Dict[str, Any]]:
        """
        Find files with similar content via average chunk vector.
        Returns list of {file_id, score, chunk_count} sorted by similarity desc.
        """
        table = cls.get_table()
        if table is None:
            return []

        try:
            if table.count_rows() == 0:
                return []

            # Get this file's chunks to compute average vector
            self_chunks = table.search().where(f"file_id = {file_id}").limit(50).to_list()
            if not self_chunks:
                return []

            # Average vector across chunks (file-level embedding)
            dim = len(self_chunks[0]["vector"])
            avg_vec = [0.0] * dim
            for c in self_chunks:
                v = c["vector"]
                for i in range(dim):
                    avg_vec[i] += v[i]
            n = len(self_chunks)
            for i in range(dim):
                avg_vec[i] /= n

            # Search for similar chunks across all files
            # Over-fetch to get diverse file coverage
            candidates = table.search(avg_vec).metric("cosine").limit(min(200, table.count_rows())).to_list()

            # Group by file_id, average score per file
            file_scores: Dict[int, List[float]] = {}
            for c in candidates:
                fid = c.get("file_id")
                if fid is None or fid == file_id:
                    continue
                # LanceDB cosine returns distance (lower = more similar)
                # Convert: score = 1 - distance
                dist = c.get("_distance", 1.0)
                score = max(0.0, 1.0 - dist)
                file_scores.setdefault(fid, []).append(score)

            # Rank files by average score
            results = []
            for fid, scores in file_scores.items():
                avg_score = sum(scores) / len(scores)
                if avg_score >= min_score:
                    results.append({"file_id": fid, "score": round(avg_score, 4), "chunk_count": len(scores)})

            results.sort(key=lambda x: -x["score"])
            return results[:limit]

        except Exception as e:
            print(f"Error in find_similar_files: {e}")
            return []
