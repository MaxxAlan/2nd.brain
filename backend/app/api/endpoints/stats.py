from fastapi import APIRouter, Query, BackgroundTasks
import httpx
import json
import asyncio
from typing import Dict, Any
from app.db.sqlite import SQLiteDB, get_db_connection
from app.services.ollama_client import LLMService
from app.config import settings

router = APIRouter()

# Global dict to track model pull progress
pull_progress: Dict[str, Dict[str, Any]] = {}

async def pull_model_task(model_name: str):
    pull_progress[model_name] = {"status": "starting", "percentage": 0}
    url = f"{settings.OLLAMA_HOST}/api/pull"
    try:
        async with httpx.AsyncClient(timeout=600.0) as client:
            async with client.stream("POST", url, json={"name": model_name}) as response:
                if response.status_code == 200:
                    async for chunk in response.aiter_lines():
                        if not chunk:
                            continue
                        try:
                            data = json.loads(chunk)
                            status = data.get("status", "")
                            completed = data.get("completed", 0)
                            total = data.get("total", 0)
                            if total > 0:
                                percentage = int((completed / total) * 100)
                                pull_progress[model_name] = {
                                    "status": status,
                                    "completed": completed,
                                    "total": total,
                                    "percentage": percentage
                                }
                            else:
                                pull_progress[model_name] = {
                                    "status": status,
                                    "percentage": 0
                                }
                        except Exception:
                            pass
                    pull_progress[model_name] = {"status": "completed", "percentage": 100}
                else:
                    pull_progress[model_name] = {"status": "error", "error": f"Status {response.status_code}", "percentage": 0}
    except Exception as e:
        pull_progress[model_name] = {"status": "error", "error": str(e), "percentage": 0}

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
    status = await LLMService.verify_ollama_status()
    status["pull_progress"] = pull_progress
    return status

@router.post("/ollama/pull")
async def start_pull_model(payload: Dict[str, str], background_tasks: BackgroundTasks):
    model_name = payload.get("model_name")
    if not model_name:
        return {"status": "error", "message": "model_name is required"}
    
    if model_name in pull_progress and pull_progress[model_name]["status"] in ("starting", "downloading"):
        return {"status": "already_running", "progress": pull_progress[model_name]}
    
    background_tasks.add_task(pull_model_task, model_name)
    return {"status": "started", "model": model_name}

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
    ollama["pull_progress"] = pull_progress
    
    return {
        "files_count": files_count,
        "chunks_count": chunks_count,
        "projects_count": projects_count,
        "extensions": extensions,
        "ollama": ollama
    }
