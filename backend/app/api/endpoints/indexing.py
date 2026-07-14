import asyncio
import time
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
    """Get current indexing progress. Auto-resets stuck state after 10min."""
    if indexing_state.running and indexing_state.started_at:
        if time.time() - indexing_state.started_at > 600:
            indexing_state.running = False
            print("[INDEXING] Auto-reset stuck running state (>10min)")
    return indexing_state.snapshot()


@router.post("/stop")
async def stop_indexing():
    """Request stop (finishes current file first)."""
    indexing_state.running = False
    return {"status": "stopping"}


@router.post("/reset")
async def reset_indexing():
    """Force-reset stuck indexing state."""
    indexing_state.running = False
    indexing_state.total = 0
    indexing_state.done = 0
    indexing_state.current_file = ""
    indexing_state.errors = 0
    indexing_state.started_at = 0.0
    return {"status": "reset"}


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
    indexing_state.started_at = time.time()

    async def _run():
        try:
            result = await batch_extract_concepts()
            indexing_state.done = result["processed"]
        finally:
            indexing_state.running = False

    background_tasks.add_task(_run)
    return {"status": "started"}


@router.post("/generate-topics")
async def start_topic_generation(background_tasks: BackgroundTasks):
    """Tier 5: AI reads all indexed files and generates topic clusters. Manual trigger."""
    if indexing_state.running:
        return {"status": "already_running", **indexing_state.snapshot()}

    from app.core.tier5_topics import tier5_generate_topics
    indexing_state.running = True
    indexing_state.done = 0
    indexing_state.total = 0
    indexing_state.started_at = time.time()

    async def _run():
        try:
            result = await tier5_generate_topics()
        except Exception as e:
            print(f"[T5] Background error: {e}")
        finally:
            indexing_state.running = False

    background_tasks.add_task(_run)
    return {"status": "started"}
