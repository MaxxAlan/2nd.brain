from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
from app.core.synthesis import synthesize, get_synthesis_history
from app.core.logger import activity_logger

router = APIRouter()


class SynthesizeModel(BaseModel):
    query: str
    limit: Optional[int] = 10
    system_prompt: Optional[str] = None


@router.post("")
async def synthesize_endpoint(payload: SynthesizeModel):
    """
    Multi-source synthesis: search + LLM tổng hợp → memory note.
    """
    try:
        result = await synthesize(
            query=payload.query,
            limit=payload.limit,
            system_prompt=payload.system_prompt,
        )
        return result
    except Exception as e:
        activity_logger.error("synthesis", f"Synthesis failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/history")
async def synthesis_history(limit: int = 20):
    """Get recent synthesis notes."""
    return get_synthesis_history(limit=limit)
