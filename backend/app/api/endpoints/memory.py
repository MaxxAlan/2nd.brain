from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
from app.db.repos.memory_repo import MemoryRepo
from app.core.logger import activity_logger

router = APIRouter()

class MemoryModel(BaseModel):
    key: str
    value: str
    type: Optional[str] = "user_preference"

@router.get("")
def list_memories():
    return MemoryRepo.get_memories(limit=100)

@router.post("/backfill-embeddings")
async def backfill_embeddings():
    """Generate embeddings for all existing memories that lack them."""
    count = await MemoryRepo.backfill_memory_embeddings()
    return {"status": "success", "backfilled": count}

@router.post("")
async def memorize_endpoint(payload: MemoryModel):
    try:
        await MemoryRepo.add_memory(payload.type, payload.key, payload.value)
        activity_logger.info("memory", f"Memory saved: {payload.type}", {"key": payload.key[:50]})
        return {"status": "success", "message": "Memory saved successfully."}
    except Exception as e:
        activity_logger.error("memory", f"Failed to save memory: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/{memory_id}")
def delete_memory_endpoint(memory_id: int):
    try:
        MemoryRepo.delete_memory(memory_id)
        return {"status": "success", "message": "Memory deleted successfully."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
