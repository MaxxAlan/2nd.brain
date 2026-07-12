from fastapi import APIRouter, Query
from app.db.sqlite import SQLiteDB, get_db_connection
from app.services.ollama_client import LLMService

router = APIRouter()

@router.get("/graph")
def get_knowledge_graph(
    node_type: str = Query(None, description="Filter by node type"),
    limit: int = Query(200, ge=1, le=1000),
    offset: int = Query(0, ge=0)
):
    return SQLiteDB.get_graph(node_type=node_type, limit=limit, offset=offset)

@router.get("/timeline")
def get_timeline():
    conn = get_db_connection()
    # Sort files chronologically by modification time or indexing time
    rows = conn.execute("""
        SELECT id, path, filename, extension, size_bytes, last_modified, indexed_at 
        FROM files 
        ORDER BY last_modified DESC
        LIMIT 100
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]

@router.get("/ollama")
async def get_ollama_status():
    return await LLMService.verify_ollama_status()

@router.get("/dashboard")
async def get_dashboard_stats():
    conn = get_db_connection()
    
    # Counts
    files_count = conn.execute("SELECT COUNT(*) FROM files").fetchone()[0]
    chunks_count = conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
    
    # Unique extensions count
    ext_rows = conn.execute("SELECT extension, COUNT(*) as count FROM files GROUP BY extension").fetchall()
    extensions = {r["extension"]: r["count"] for r in ext_rows}
    
    # Count project nodes
    projects_count = conn.execute("SELECT COUNT(*) FROM nodes WHERE type = 'project'").fetchone()[0]
    
    conn.close()
    
    ollama = await LLMService.verify_ollama_status()
    
    return {
        "files_count": files_count,
        "chunks_count": chunks_count,
        "projects_count": projects_count,
        "extensions": extensions,
        "ollama": ollama
    }
