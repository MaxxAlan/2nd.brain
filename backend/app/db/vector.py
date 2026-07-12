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
    def search_similarity(cls, query_vector: List[float], limit: int = 5) -> List[Dict[str, Any]]:
        """Performs cosine/L2 vector similarity search."""
        table = cls.get_table()
        if table is None:
            return []
            
        try:
            # Check if table has data (LanceDB throws on empty table search)
            if table.count_rows() == 0:
                return []
            # Performs vector search
            results = table.search(query_vector).metric("cosine").limit(limit).to_list()
            return results
        except Exception as e:
            print(f"Error in vector search: {str(e)}")
            return []
