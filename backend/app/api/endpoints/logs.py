from fastapi import APIRouter, Query
from typing import Optional
from app.core.logger import activity_logger

router = APIRouter()

@router.get("")
def get_logs(
    limit: int = Query(default=200, le=2000),
    level: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    since: Optional[float] = Query(default=None)
):
    return activity_logger.get_logs(limit=limit, level=level, category=category, since=since)

@router.get("/stats")
def get_log_stats():
    return activity_logger.get_stats()

@router.delete("")
def clear_logs():
    activity_logger.clear()
    return {"status": "success", "message": "Logs cleared."}
