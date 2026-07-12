from fastapi import APIRouter
from app.api.endpoints import files, search, stats, logs, opencode, indexing

api_router = APIRouter()
api_router.include_router(files.router, prefix="/files", tags=["files"])
api_router.include_router(search.router, prefix="/search", tags=["search"])
api_router.include_router(stats.router, prefix="/stats", tags=["stats"])
api_router.include_router(logs.router, prefix="/logs", tags=["logs"])
api_router.include_router(opencode.router, prefix="/opencode", tags=["opencode"])
api_router.include_router(indexing.router, prefix="/indexing", tags=["indexing"])
