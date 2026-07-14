import json
import time
import uuid
from typing import List, Dict, Any, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.db.connection import get_db_connection
from app.db.sqlite import SQLiteDB
from app.services.knowledge_service import KnowledgeService, QueryContext
from app.core.logger import activity_logger

router = APIRouter()

class SessionPayload(BaseModel):
    id: Optional[str] = None
    title: str

class MessagePayload(BaseModel):
    query: str
    use_cloud: Optional[bool] = False
    focus_file_path: Optional[str] = None

@router.get("/sessions")
async def get_sessions():
    try:
        conn = get_db_connection()
        rows = conn.execute("""
            SELECT id, title, created_at FROM chat_sessions 
            ORDER BY created_at DESC
        """).fetchall()
        return [dict(r) for r in rows]
    except Exception as e:
        activity_logger.error("chat", f"Failed to get chat sessions: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/sessions")
async def create_session(payload: SessionPayload):
    try:
        conn = get_db_connection()
        session_id = payload.id or str(uuid.uuid4())
        created_at = time.time()
        
        # Check if session exists
        existing = conn.execute("SELECT 1 FROM chat_sessions WHERE id = ?", (session_id,)).fetchone()
        if existing:
            # Update title
            conn.execute("UPDATE chat_sessions SET title = ? WHERE id = ?", (payload.title, session_id))
        else:
            conn.execute("""
                INSERT INTO chat_sessions (id, title, created_at) 
                VALUES (?, ?, ?)
            """, (session_id, payload.title, created_at))
            
        conn.commit()
        return {"id": session_id, "title": payload.title, "created_at": created_at}
    except Exception as e:
        activity_logger.error("chat", f"Failed to create/update chat session: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/sessions/{session_id}")
async def delete_session(session_id: str):
    try:
        conn = get_db_connection()
        conn.execute("DELETE FROM chat_sessions WHERE id = ?", (session_id,))
        conn.commit()
        return {"status": "ok", "message": f"Session {session_id} deleted."}
    except Exception as e:
        activity_logger.error("chat", f"Failed to delete session {session_id}: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/sessions/{session_id}/messages")
async def get_session_messages(session_id: str):
    try:
        conn = get_db_connection()
        rows = conn.execute("""
            SELECT role, content, timestamp, sources, focus_file_path 
            FROM chat_messages 
            WHERE session_id = ? 
            ORDER BY timestamp ASC
        """, (session_id,)).fetchall()
        
        results = []
        for r in rows:
            sources_val = []
            if r["sources"]:
                try:
                    sources_val = json.loads(r["sources"])
                except Exception:
                    pass
            results.append({
                "role": r["role"],
                "content": r["content"],
                "timestamp": r["timestamp"],
                "sources": sources_val,
                "focus_file_path": r["focus_file_path"]
            })
        return results
    except Exception as e:
        activity_logger.error("chat", f"Failed to get messages for session {session_id}: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/sessions/{session_id}/messages")
async def add_message(session_id: str, payload: MessagePayload):
    try:
        conn = get_db_connection()
        now = time.time()
        
        # 1. Insert user message
        conn.execute("""
            INSERT INTO chat_messages (session_id, role, content, timestamp, focus_file_path)
            VALUES (?, 'user', ?, ?, ?)
        """, (session_id, payload.query, now, payload.focus_file_path))
        
        # 2. Retrieve history context (last 50 messages before current AI response)
        history_rows = conn.execute("""
            SELECT role, content FROM chat_messages 
            WHERE session_id = ? 
            ORDER BY id DESC LIMIT 50
        """, (session_id,)).fetchall()
        
        # Reverse chronological to chronological order
        history_rows = list(reversed(history_rows))
        
        # Exclude the user message we just added to prevent duplicate rendering in context
        # (KnowledgeService will receive it as ctx.question anyway)
        history_for_context = [r for r in history_rows if r["content"] != payload.query]
        
        # Build short-term conversational prompt context (up to hardware / context limits)
        lines = []
        for r in history_for_context:
            role_label = "User" if r["role"] == "user" else "AI"
            lines.append(f"{role_label}: {r['content']}")
        chat_context_str = "\n".join(lines) if lines else None
        
        # 3. Call KnowledgeService RAG Pipeline
        limit_val = int(SQLiteDB.get_setting("rag_limit", "5"))
        ctx = QueryContext(
            question=payload.query,
            use_cloud=payload.use_cloud,
            limit=limit_val,
            focus_file_path=payload.focus_file_path,
            chat_context=chat_context_str
        )
        
        result = await KnowledgeService.query(ctx)
        
        # 4. Insert Assistant response
        sources_str = json.dumps(result.get("sources", []))
        conn.execute("""
            INSERT INTO chat_messages (session_id, role, content, timestamp, sources, focus_file_path)
            VALUES (?, 'assistant', ?, ?, ?, ?)
        """, (session_id, result["answer"], time.time(), sources_str, payload.focus_file_path))
        
        # 5. Commit database transactions
        conn.commit()
        
        # 6. Auto save to general long-term semantic memory (SQLite + LanceDB vector indexing)
        try:
            from app.db.repos.memory_repo import MemoryRepo
            await MemoryRepo.add_memory(
                mem_type="qa_history",
                key=payload.query,
                value=result["answer"],
                generate_embedding=True
            )
        except Exception as mem_err:
            print(f"[chat] Failed to add semantic QA memory: {mem_err}")
            
        return {
            "answer": result["answer"],
            "sources": result.get("sources", []),
            "routing": result.get("routing", None)
        }
    except Exception as e:
        activity_logger.error("chat", f"Failed to add message/generate response: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))
