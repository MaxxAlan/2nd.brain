import asyncio
import sys
import os
import shutil
import subprocess
import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from contextlib import asynccontextmanager

from app.db.sqlite import init_db
from app.core.watcher import DirectoryWatcher
from app.core.logger import activity_logger
from app.core.drive_discovery import auto_discover_paths
from app.api.router import api_router
from app.api.endpoints import files
from app.config import settings

# Helper for database migration to sandbox folder
def migrate_old_data():
    old_data_dir = settings.BASE_DIR / "data"
    old_db = old_data_dir / "db.sqlite"
    old_db_wal = old_data_dir / "db.sqlite-wal"
    old_db_shm = old_data_dir / "db.sqlite-shm"
    old_lancedb = old_data_dir / "lancedb"
    
    target_data_dir = settings.DATA_DIR
    target_db = settings.SQLITE_PATH
    target_db_wal = target_data_dir / "db.sqlite-wal"
    target_db_shm = target_data_dir / "db.sqlite-shm"
    target_lancedb = settings.LANCE_DB_PATH
    
    # 1. SQLite migration
    if old_db.exists() and not target_db.exists():
        try:
            shutil.copy2(str(old_db), str(target_db))
            if old_db_wal.exists():
                shutil.copy2(str(old_db_wal), str(target_db_wal))
            if old_db_shm.exists():
                shutil.copy2(str(old_db_shm), str(target_db_shm))
            activity_logger.info("system", "Successfully migrated SQLite database to sandbox.")
        except Exception as e:
            activity_logger.error("system", f"Failed to migrate SQLite database: {str(e)}")
            
    # 2. LanceDB migration
    if old_lancedb.exists() and (not target_lancedb.exists() or not os.listdir(target_lancedb)):
        try:
            if target_lancedb.exists():
                shutil.rmtree(target_lancedb)
            shutil.copytree(str(old_lancedb), str(target_lancedb), dirs_exist_ok=True)
            activity_logger.info("system", "Successfully migrated LanceDB to sandbox.")
        except Exception as e:
            activity_logger.error("system", f"Failed to migrate LanceDB: {str(e)}")

# Helper to automatically boot Ollama if offline
async def ensure_ollama_running():
    try:
        async with httpx.AsyncClient(timeout=1.5) as client:
            resp = await client.get(f"{settings.OLLAMA_HOST}/api/tags")
            if resp.status_code == 200:
                activity_logger.info("ai_engine", "Ollama service is active and responsive.")
                return
    except Exception:
        pass
        
    activity_logger.info("ai_engine", "Ollama service not detected. Attempting background startup...")
    try:
        creationflags = 0
        if sys.platform.startswith("win"):
            # CREATE_NO_WINDOW | DETACHED_PROCESS
            creationflags = 0x08000000 | 0x00000008
            
        subprocess.Popen(
            ["ollama", "serve"],
            creationflags=creationflags
        )
        activity_logger.info("ai_engine", "Ollama process launched in background.")
    except Exception as e:
        activity_logger.error("ai_engine", f"Failed to auto-start Ollama: {str(e)}")

# Instantiate global watcher
watcher = DirectoryWatcher()

# Link the watcher instance to the files endpoint
files.watcher_instance = watcher

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup actions
    activity_logger.info("system", "2nd.brain Backend starting...")
    
    # 0. Migrate data to sandbox if needed
    try:
        migrate_old_data()
    except Exception as e:
        activity_logger.error("system", f"Data migration failed: {str(e)}")
        
    # 1. Initialize SQLite database
    init_db()
    activity_logger.info("system", "SQLite database initialized")
    
    # 2. Check and start local Ollama engine
    asyncio.create_task(ensure_ollama_running())
    
    # 3. Auto-discover drives and user folders
    try:
        discovered = auto_discover_paths()
        if discovered:
            activity_logger.info("drive_discovery", f"Auto-discovered {len(discovered)} new paths: {discovered[:5]}...")
    except Exception as e:
        activity_logger.error("drive_discovery", f"Failed to auto-discover paths: {str(e)}")
    
    # 4. Run directory scan and start watcher in background
    loop = asyncio.get_event_loop()
    asyncio.create_task(watcher.scan_all())
    watcher.start(loop)
    activity_logger.info("watcher", "File watcher started")
    
    # 5. Backfill memory embeddings in background
    async def _backfill():
        try:
            from app.db.sqlite import SQLiteDB
            count = await SQLiteDB.backfill_memory_embeddings()
            if count > 0:
                activity_logger.info("memory", f"Backfilled embeddings for {count} memories")
        except Exception as e:
            activity_logger.error("memory", f"Embedding backfill failed: {str(e)}")
    asyncio.create_task(_backfill())

    # 6. Auto-provision vision model for image parsing (if none present)
    async def _ensure_vision_model():
        await asyncio.sleep(10)  # Wait for Ollama to fully start
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(f"{settings.OLLAMA_HOST}/api/tags")
                if resp.status_code != 200:
                    return
                models = [m["name"] for m in resp.json().get("models", [])]
                has_vision = any(
                    v in m.lower()
                    for m in models
                    for v in ("llava", "bakllava", "moondream", "minicpm-v")
                )
                if not has_vision:
                    activity_logger.info("ai_engine", "No vision model found. Pulling moondream (small vision model)...")
                    pull_resp = await client.post(
                        f"{settings.OLLAMA_HOST}/api/pull",
                        json={"name": "moondream", "stream": False},
                        timeout=600.0,
                    )
                    if pull_resp.status_code == 200:
                        activity_logger.info("ai_engine", "Vision model 'moondream' pulled successfully.")
                    else:
                        activity_logger.warning("ai_engine", f"Failed to pull vision model: {pull_resp.status_code}")
        except Exception as e:
            activity_logger.debug("ai_engine", f"Vision model auto-provision skipped: {str(e)}")
    asyncio.create_task(_ensure_vision_model())

    # 7. Scheduled edge decay (every 24h, simulates forgetting)
    async def _scheduled_decay():
        while True:
            await asyncio.sleep(86400)  # 24 hours
            try:
                from app.core.neuron_network import NeuronNetwork
                NeuronNetwork.decay_all(factor=0.98)
                activity_logger.info("feedback", "Scheduled decay applied")
            except Exception as e:
                activity_logger.error("feedback", f"Decay failed: {e}")
    asyncio.create_task(_scheduled_decay())

    # 8. Autonomous reasoning engine (every 6h, generates insights)
    async def _scheduled_reasoning():
        await asyncio.sleep(300)  # Wait 5 min for system to stabilize
        while True:
            try:
                from app.core.reasoning_engine import ReasoningEngine
                insights = await ReasoningEngine.run_cycle()
                if insights:
                    activity_logger.info("reasoning", f"Generated {len(insights)} insights")
            except Exception as e:
                activity_logger.error("reasoning", f"Reasoning cycle failed: {e}")
            await asyncio.sleep(6 * 3600)  # 6 hours
    asyncio.create_task(_scheduled_reasoning())

    yield
    
    # Shutdown actions
    watcher.stop()
    activity_logger.info("system", "2nd.brain Backend stopped")

app = FastAPI(
    title="Personal 2nd.brain API",
    description="Local-first second brain watcher, metadata indexer and RAG engine.",
    version="2.0.0",
    lifespan=lifespan
)

# Setup CORS for local frontend communication
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API Router
app.include_router(api_router, prefix="/api")

# Static assets serving (SPA fallback)
DIST_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../frontend/dist"))

if os.path.exists(DIST_DIR):
    app.mount("/assets", StaticFiles(directory=os.path.join(DIST_DIR, "assets")), name="assets")

    @app.get("/{catchall:path}")
    async def serve_spa(catchall: str):
        # Ignore API endpoints
        if catchall.startswith("api") or catchall.startswith("docs") or catchall.startswith("openapi.json"):
            raise HTTPException(status_code=404, detail="API endpoint not found")
            
        # Serve exact file if it exists inside the dist folder (e.g. favicon.ico)
        file_path = os.path.join(DIST_DIR, catchall)
        if os.path.isfile(file_path):
            return FileResponse(file_path)
            
        # Fallback to index.html
        index_file = os.path.join(DIST_DIR, "index.html")
        if os.path.exists(index_file):
            return FileResponse(index_file)
        return {"error": "Frontend static files not found"}
else:
    @app.get("/")
    def read_root():
        return {"message": "Personal 2nd.brain Backend API is running.", "version": "2.0.0"}
