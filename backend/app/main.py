import asyncio
import sys
from fastapi import FastAPI

if sys.platform.startswith("win"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.db.sqlite import init_db
from app.core.watcher import DirectoryWatcher
from app.core.logger import activity_logger
from app.core.drive_discovery import auto_discover_paths
from app.api.router import api_router
from app.api.endpoints import files

# Instantiate global watcher
watcher = DirectoryWatcher()

# Link the watcher instance to the files endpoint so it can trigger manual rescans / observer restarts
files.watcher_instance = watcher

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup actions
    activity_logger.info("system", "2nd.brain Backend starting...")
    init_db()
    activity_logger.info("system", "SQLite database initialized")
    
    # Auto-discover drives and user folders
    try:
        discovered = auto_discover_paths()
        if discovered:
            activity_logger.info("drive_discovery", f"Auto-discovered {len(discovered)} new paths: {discovered[:5]}...")
    except Exception as e:
        activity_logger.error("drive_discovery", f"Failed to auto-discover paths: {str(e)}")
    
    # Run directory scan and start watcher in background to keep start-up instantaneous
    loop = asyncio.get_event_loop()
    asyncio.create_task(watcher.scan_all())
    watcher.start(loop)
    activity_logger.info("watcher", "File watcher started")
    
    # Backfill memory embeddings in background (non-blocking)
    async def _backfill():
        try:
            from app.db.sqlite import SQLiteDB
            count = await SQLiteDB.backfill_memory_embeddings()
            if count > 0:
                activity_logger.info("memory", f"Backfilled embeddings for {count} memories")
        except Exception as e:
            activity_logger.error("memory", f"Embedding backfill failed: {str(e)}")
    asyncio.create_task(_backfill())
    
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

app.include_router(api_router, prefix="/api")

@app.get("/")
def read_root():
    return {"message": "Personal 2nd.brain Backend API is running.", "version": "2.0.0"}
