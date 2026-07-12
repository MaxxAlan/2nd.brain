import asyncio
from fastapi import APIRouter, BackgroundTasks
from app.core.indexer import index_all, indexing_state

router = APIRouter()


@router.post("/start")
async def start_indexing(background_tasks: BackgroundTasks):
    """Start indexing all files in background."""
    if indexing_state.running:
        return {"status": "already_running", **indexing_state.snapshot()}

    background_tasks.add_task(index_all)
    return {"status": "started"}


@router.get("/status")
async def get_status():
    """Get current indexing progress."""
    return indexing_state.snapshot()


@router.post("/stop")
async def stop_indexing():
    """Request stop (finishes current file first)."""
    indexing_state.running = False
    return {"status": "stopping"}


@router.post("/summarize-all")
async def start_summarize_all(background_tasks: BackgroundTasks):
    """Start manual Tier 4: AI Summarize All files in background."""
    if indexing_state.running:
        return {"status": "already_running", **indexing_state.snapshot()}

    from app.core.indexer import summarize_all
    background_tasks.add_task(summarize_all)
    return {"status": "started"}
