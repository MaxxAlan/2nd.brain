import asyncio
import os
from fastapi import APIRouter, HTTPException, BackgroundTasks, UploadFile, File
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
    
    # Immediately clean up files from unmonitored paths
    from app.core.indexer import cleanup_stale_files
    cleanup_stale_files()
    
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
    from app.core.indexer import cleanup_stale_files
    cleanup_stale_files()
    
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
    active_llm_provider: Optional[str] = None
    active_llm_model: Optional[str] = None
    openrouter_api_key: Optional[str] = None
    groq_api_key: Optional[str] = None
    github_token: Optional[str] = None
    cloudflare_token: Optional[str] = None
    cloudflare_account_id: Optional[str] = None
    cerebras_api_key: Optional[str] = None

@router.get("/settings")
def get_settings():
    from app.config import settings as default_settings
    
    gemini_key = SQLiteDB.get_setting("gemini_api_key", "").strip() or default_settings.GEMINI_API_KEY
    gemini_keys = SQLiteDB.get_setting("gemini_api_keys", "").strip()
    if not gemini_keys:
        gemini_keys = gemini_key

    ollama_llm = SQLiteDB.get_setting("ollama_llm_model", "").strip() or default_settings.OLLAMA_LLM_MODEL
    ollama_embed = SQLiteDB.get_setting("ollama_embed_model", "").strip() or default_settings.OLLAMA_EMBED_MODEL

    # Fallback to .env configs if SQLite is empty for Cloudflare and Cerebras
    cf_token = SQLiteDB.get_setting("cloudflare_token", "").strip()
    if not cf_token:
        cf_token = os.environ.get("CLAUDE_FLARE_WORKER_AI_API_KEY", "").strip()
        
    cf_acc_id = SQLiteDB.get_setting("cloudflare_account_id", "").strip()
    if not cf_acc_id:
        cf_acc_id = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip()

    cerebras_key = SQLiteDB.get_setting("cerebras_api_key", "").strip()
    if not cerebras_key:
        cerebras_key = os.environ.get("CEREBRAS_API_KEY", "").strip()

    return {
        "gemini_api_key": gemini_key,
        "gemini_api_keys": gemini_keys,
        "ollama_llm_model": ollama_llm,
        "ollama_embed_model": ollama_embed,
        "chunk_size": int(SQLiteDB.get_setting("chunk_size", "1000")),
        "chunk_overlap": int(SQLiteDB.get_setting("chunk_overlap", "100")),
        "rag_limit": int(SQLiteDB.get_setting("rag_limit", "5")),
        "search_limit": int(SQLiteDB.get_setting("search_limit", "10")),
        "active_llm_provider": SQLiteDB.get_setting("active_llm_provider", "ollama").strip(),
        "active_llm_model": SQLiteDB.get_setting("active_llm_model", "").strip(),
        "openrouter_api_key": SQLiteDB.get_setting("openrouter_api_key", "").strip(),
        "groq_api_key": SQLiteDB.get_setting("groq_api_key", "").strip(),
        "github_token": SQLiteDB.get_setting("github_token", "").strip(),
        "cloudflare_token": cf_token,
        "cloudflare_account_id": cf_acc_id,
        "cerebras_api_key": cerebras_key,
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
    if payload.active_llm_provider is not None:
        SQLiteDB.set_setting("active_llm_provider", payload.active_llm_provider.strip())
    if payload.active_llm_model is not None:
        SQLiteDB.set_setting("active_llm_model", payload.active_llm_model.strip())
    if payload.openrouter_api_key is not None:
        SQLiteDB.set_setting("openrouter_api_key", payload.openrouter_api_key.strip())
    if payload.groq_api_key is not None:
        SQLiteDB.set_setting("groq_api_key", payload.groq_api_key.strip())
    if payload.github_token is not None:
        SQLiteDB.set_setting("github_token", payload.github_token.strip())
    if payload.cloudflare_token is not None:
        SQLiteDB.set_setting("cloudflare_token", payload.cloudflare_token.strip())
    if payload.cloudflare_account_id is not None:
        SQLiteDB.set_setting("cloudflare_account_id", payload.cloudflare_account_id.strip())
    if payload.cerebras_api_key is not None:
        SQLiteDB.set_setting("cerebras_api_key", payload.cerebras_api_key.strip())
    return {"status": "success", "message": "Settings saved successfully."}


@router.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    """Uploads a file to monitored uploads/ folder and indexes it immediately."""
    import shutil
    from pathlib import Path
    from app.config import settings
    from app.core.indexer import index_file_3tier

    # 1. Define upload folder in sandbox DATA_DIR / "uploads"
    upload_dir = settings.DATA_DIR / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    
    # 2. Save the uploaded file
    file_path = upload_dir / file.filename
    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        activity_logger.error("files", f"Failed to save uploaded file: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to save file: {str(e)}")
        
    # 3. Add uploads folder to monitored paths automatically if not present
    upload_dir_posix = str(upload_dir.resolve().as_posix())
    monitored = SQLiteDB.get_monitored_paths()
    if upload_dir_posix not in monitored:
        SQLiteDB.add_monitored_path(upload_dir_posix)
        activity_logger.info("files", f"Auto-added uploads directory to monitored paths: {upload_dir_posix}")
        
    # 4. Check if already indexed — skip re-indexing
    posix_path = str(file_path.resolve().as_posix())
    existing = SQLiteDB.get_file_by_path(posix_path)
    if existing:
        activity_logger.info("files", f"Uploaded file already indexed, skipping: {file.filename}")
        return {
            "status": "success",
            "file_path": posix_path,
            "indexing_result": {"status": "skipped", "reason": "already_indexed"}
        }

    # 5. Trigger indexing on the uploaded file immediately
    try:
        result = await index_file_3tier(file_path)
        activity_logger.info("files", f"Uploaded and indexed file: {file.filename}")
        return {
            "status": "success",
            "file_path": posix_path,
            "indexing_result": result
        }
    except Exception as e:
        activity_logger.error("files", f"Uploaded file indexing failed: {str(e)}")
        return {
            "status": "partial_success",
            "message": f"File uploaded but indexing failed: {str(e)}",
            "file_path": posix_path
        }
