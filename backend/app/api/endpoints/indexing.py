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


@router.post("/extract-concepts")
async def start_concept_extraction(background_tasks: BackgroundTasks):
    """Batch extract concepts from all indexed files."""
    if indexing_state.running:
        return {"status": "already_running", **indexing_state.snapshot()}

    from app.core.concept_extractor import batch_extract_concepts
    indexing_state.running = True
    indexing_state.done = 0
    indexing_state.started_at = asyncio.get_event_loop().time()

    async def _run():
        try:
            result = await batch_extract_concepts()
            indexing_state.done = result["processed"]
        finally:
            indexing_state.running = False

    background_tasks.add_task(_run)
    return {"status": "started"}
