from fastapi import APIRouter
from app.api.endpoints import files, search, stats, logs, opencode, indexing, feedback, synthesis, insights, memory, decision, chat, topics

api_router = APIRouter()
api_router.include_router(files.router, prefix="/files", tags=["files"])
api_router.include_router(search.router, prefix="/search", tags=["search"])
api_router.include_router(stats.router, prefix="/stats", tags=["stats"])
api_router.include_router(logs.router, prefix="/logs", tags=["logs"])
api_router.include_router(opencode.router, prefix="/opencode", tags=["opencode"])
api_router.include_router(indexing.router, prefix="/indexing", tags=["indexing"])
api_router.include_router(feedback.router, prefix="/feedback", tags=["feedback"])
api_router.include_router(synthesis.router, prefix="/synthesize", tags=["synthesis"])
api_router.include_router(insights.router, prefix="/insights", tags=["insights"])
api_router.include_router(memory.router, prefix="/memory", tags=["memory"])
api_router.include_router(decision.router, prefix="/decision", tags=["decision"])
api_router.include_router(chat.router, prefix="/chat", tags=["chat"])
api_router.include_router(topics.router, prefix="/topics", tags=["topics"])

