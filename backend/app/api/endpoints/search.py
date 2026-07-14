from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
from app.services.search import HybridSearch
from app.services.knowledge_service import KnowledgeService, QueryContext
from app.core.logger import activity_logger

router = APIRouter()

from app.db.sqlite import SQLiteDB

class SearchQuery(BaseModel):
    query: str
    limit: Optional[int] = None

class QAQuery(BaseModel):
    query: str
    limit: Optional[int] = None
    use_cloud: Optional[bool] = False
    system_prompt: Optional[str] = None
    focus_file_path: Optional[str] = None

@router.post("")
async def search_endpoint(payload: SearchQuery):
    try:
        activity_logger.debug("search", f"Search query: {payload.query[:50]}...")
        limit_val = payload.limit if payload.limit is not None else int(SQLiteDB.get_setting("search_limit", "10"))
        results = await HybridSearch.search(payload.query, limit=limit_val)
        activity_logger.info("search", f"Search completed: {len(results)} results for '{payload.query[:30]}'")
        return results
    except Exception as e:
        activity_logger.error("search", f"Search failed: {str(e)}", {"query": payload.query[:50]})
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/qa")
async def qa_endpoint(payload: QAQuery):
    try:
        limit_val = payload.limit if payload.limit is not None else int(SQLiteDB.get_setting("rag_limit", "5"))
        ctx = QueryContext(
            question=payload.query,
            use_cloud=payload.use_cloud,
            system_prompt=payload.system_prompt,
            limit=limit_val,
            focus_file_path=payload.focus_file_path
        )
        result = await KnowledgeService.query(ctx)
        return result
    except Exception as e:
        activity_logger.error("qa", f"QA failed: {str(e)}", {"query": payload.query[:50]})
        raise HTTPException(status_code=500, detail=str(e))
