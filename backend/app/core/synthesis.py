import json
from typing import List, Dict, Any, Optional
from app.services.search import HybridSearch
from app.services.ollama_client import LLMService
from app.db.sqlite import SQLiteDB, get_db_connection
from app.core.logger import activity_logger


async def synthesize(
    query: str,
    limit: int = 10,
    system_prompt: str = None,
) -> Dict[str, Any]:
    """
    Multi-source synthesis: search → retrieve → LLM synthesizes → save as memory.
    Returns {answer, sources, memory_id}.
    """
    # 1. Retrieve relevant chunks
    results = await HybridSearch.search(query, limit=limit)

    if not results:
        return {
            "answer": "Không tìm thấy thông tin liên quan trong cơ sở tri thức.",
            "sources": [],
            "memory_id": None,
        }

    # 2. Format context
    context_parts = []
    source_files = []
    for r in results:
        path = r.get("path", "")
        filename = r.get("filename", "")
        content = r.get("content", "")
        context_parts.append(f"--- SOURCE: {filename} ({path}) ---\n{content}")
        if path and path not in source_files:
            source_files.append(path)

    context_str = "\n\n".join(context_parts)

    # 3. Synthesis prompt
    sys_prompt = system_prompt or (
        "Bạn là trợ lý tổng hợp tri thức. Nhiệm vụ: tổng hợp thông tin từ NHIỀU nguồn "
        "khác nhau thành một câu trả lời mạch lạc, có chiều sâu.\n"
        "QUY TẮC:\n"
        "1. Luôn trích dẫn tên file nguồn khi dùng thông tin từ nó.\n"
        "2. Tổng hợp, KHÔNG copy-paste nguyên văn.\n"
        "3. Chỉ ra mối liên hệ giữa các nguồn nếu có.\n"
        "4. Nếu thông tin mâu thuẫn giữa các nguồn, nêu rõ cả hai.\n"
        "5. Trả lời bằng tiếng Việt."
    )

    user_prompt = (
        f"Câu hỏi: {query}\n\n"
        f"=== {len(results)} NGUỒN ĐƯỢC TRÍCH XUẤT ===\n{context_str}"
    )

    # 4. Generate synthesis
    answer = await LLMService.generate_response(
        prompt=user_prompt,
        system_prompt=sys_prompt,
        use_cloud=False,
    )

    # 5. Save as memory
    memory_key = f"Synthesis: {query[:100]}"
    memory_value = json.dumps({
        "query": query,
        "answer": answer,
        "source_count": len(source_files),
        "sources": source_files[:10],
    }, ensure_ascii=False)

    await SQLiteDB.add_memory("synthesis", memory_key, memory_value, generate_embedding=True)

    # Get the memory ID (latest synthesis)
    conn = get_db_connection()
    mem = conn.execute(
        "SELECT id FROM memories WHERE type = 'synthesis' ORDER BY timestamp DESC LIMIT 1"
    ).fetchone()
    memory_id = mem["id"] if mem else None

    # 6. Link synthesis to source files in graph
    if memory_id:
        synthesis_node = f"synthesis:{memory_id}"
        SQLiteDB.add_node(synthesis_node, "synthesis", query[:100], weight=0.7, properties={
            "query": query,
            "source_count": len(source_files),
        })
        for path in source_files:
            file_node = f"file:{path}"
            SQLiteDB.add_edge(synthesis_node, file_node, "synthesized_from", weight=0.5)

    activity_logger.info("synthesis", f"Synthesized: {query[:50]}",
                         {"sources": len(source_files), "answer_len": len(answer)})

    return {
        "answer": answer,
        "sources": [{"path": p, "filename": p.split("/")[-1]} for p in source_files],
        "memory_id": memory_id,
    }


def get_synthesis_history(limit: int = 20) -> List[Dict[str, Any]]:
    """Get recent synthesis memories."""
    conn = get_db_connection()
    rows = conn.execute("""
        SELECT id, key, value, timestamp
        FROM memories
        WHERE type = 'synthesis'
        ORDER BY timestamp DESC
        LIMIT ?
    """, (limit,)).fetchall()

    results = []
    for r in rows:
        try:
            data = json.loads(r["value"])
            results.append({
                "id": r["id"],
                "query": data.get("query", ""),
                "answer": data.get("answer", ""),
                "sources": data.get("sources", []),
                "timestamp": r["timestamp"],
            })
        except Exception:
            results.append({"id": r["id"], "key": r["key"], "timestamp": r["timestamp"]})

    return results
