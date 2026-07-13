import asyncio
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel
from typing import List, Optional
from app.db.sqlite import SQLiteDB, get_db_connection
from app.core.watcher import DirectoryWatcher
from app.core.logger import activity_logger

router = APIRouter()

# We need a reference to the global watcher to restart/rescan
watcher_instance: DirectoryWatcher = None

class PathModel(BaseModel):
    path: str

@router.get("/monitored")
def get_monitored_paths():
    return SQLiteDB.get_monitored_paths()

@router.post("/monitored")
async def add_monitored_path(payload: PathModel):
    path = payload.path.strip()
    if not path:
        raise HTTPException(status_code=400, detail="Path cannot be empty")
    paths = SQLiteDB.add_monitored_path(path)
    activity_logger.info("files", f"Added monitored path: {path}")
    
    # Restart watcher with new paths if active
    if watcher_instance:
        loop = asyncio.get_running_loop()
        watcher_instance.restart(loop)
        
    return paths

@router.delete("/monitored")
async def remove_monitored_path(payload: PathModel):
    path = payload.path.strip()
    paths = SQLiteDB.remove_monitored_path(path)
    activity_logger.info("files", f"Removed monitored path: {path}")
    
    # Restart watcher with new paths if active
    if watcher_instance:
        loop = asyncio.get_running_loop()
        watcher_instance.restart(loop)
        
    return paths

@router.post("/scan")
def trigger_scan(background_tasks: BackgroundTasks):
    if not watcher_instance:
        raise HTTPException(status_code=500, detail="Watcher service not running")
    
    activity_logger.info("scan", "Manual scan triggered")
        
    # Run scan in background so API remains responsive
    async def run_scan():
        await watcher_instance.scan_all()
        
    background_tasks.add_task(run_scan)
    return {"message": "Scan started in background."}

@router.get("/list")
def list_indexed_files():
    conn = get_db_connection()
    rows = conn.execute("""
        SELECT id, path, filename, extension, size_bytes, datetime(last_modified, 'unixepoch', 'localtime') as last_modified, datetime(indexed_at, 'unixepoch', 'localtime') as indexed_at, summary 
        FROM files 
        ORDER BY indexed_at DESC
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]

class SettingsModel(BaseModel):
    gemini_api_key: Optional[str] = None
    gemini_api_keys: Optional[str] = None  # comma-separated for rotation
    ollama_llm_model: Optional[str] = None
    ollama_embed_model: Optional[str] = None
    chunk_size: Optional[int] = None
    chunk_overlap: Optional[int] = None
    rag_limit: Optional[int] = None
    search_limit: Optional[int] = None

@router.get("/settings")
def get_settings():
    from app.config import settings as default_settings
    
    gemini_key = SQLiteDB.get_setting("gemini_api_key", "").strip() or default_settings.GEMINI_API_KEY
    gemini_keys = SQLiteDB.get_setting("gemini_api_keys", "").strip()
    if not gemini_keys:
        gemini_keys = gemini_key

    ollama_llm = SQLiteDB.get_setting("ollama_llm_model", "").strip() or default_settings.OLLAMA_LLM_MODEL
    ollama_embed = SQLiteDB.get_setting("ollama_embed_model", "").strip() or default_settings.OLLAMA_EMBED_MODEL

    return {
        "gemini_api_key": gemini_key,
        "gemini_api_keys": gemini_keys,
        "ollama_llm_model": ollama_llm,
        "ollama_embed_model": ollama_embed,
        "chunk_size": int(SQLiteDB.get_setting("chunk_size", "1000")),
        "chunk_overlap": int(SQLiteDB.get_setting("chunk_overlap", "100")),
        "rag_limit": int(SQLiteDB.get_setting("rag_limit", "5")),
        "search_limit": int(SQLiteDB.get_setting("search_limit", "10")),
    }

@router.post("/settings")
def save_settings(payload: SettingsModel):
    if payload.gemini_api_key is not None:
        SQLiteDB.set_setting("gemini_api_key", payload.gemini_api_key.strip())
    if payload.gemini_api_keys is not None:
        SQLiteDB.set_setting("gemini_api_keys", payload.gemini_api_keys.strip())
    if payload.ollama_llm_model is not None:
        SQLiteDB.set_setting("ollama_llm_model", payload.ollama_llm_model.strip())
    if payload.ollama_embed_model is not None:
        SQLiteDB.set_setting("ollama_embed_model", payload.ollama_embed_model.strip())
    if payload.chunk_size is not None:
        SQLiteDB.set_setting("chunk_size", str(payload.chunk_size))
    if payload.chunk_overlap is not None:
        SQLiteDB.set_setting("chunk_overlap", str(payload.chunk_overlap))
    if payload.rag_limit is not None:
        SQLiteDB.set_setting("rag_limit", str(payload.rag_limit))
    if payload.search_limit is not None:
        SQLiteDB.set_setting("search_limit", str(payload.search_limit))
    return {"status": "success", "message": "Settings saved successfully."}
