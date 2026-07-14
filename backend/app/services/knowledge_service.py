"""
KnowledgeService — Central orchestrator for all 2nd.brain intelligence operations.

This is the "nhạc trưởng" (conductor) that connects all features together:
- query(): Search → Enrich → Reason → Respond
- ingest(): Parse → Index → Extract concepts → Link → Learn
- learn(): Feedback → Strengthen edges → Update memories
- reflect(): Autonomous reasoning — find patterns, generate insights
"""
import asyncio
import json
import time
from pathlib import Path
from typing import Dict, Any, List, Optional

from app.db.repos.file_repo import FileRepo
from app.db.repos.graph_repo import GraphRepo
from app.db.repos.memory_repo import MemoryRepo
from app.db.repos.settings_repo import SettingsRepo
from app.db.vector import VectorDB
from app.services.search import HybridSearch
from app.services.ollama_client import LLMService
from app.core.logger import activity_logger


class QueryContext:
    """Context for a knowledge query — carries all relevant info."""
    def __init__(self, question: str, use_cloud: bool = False,
                 system_prompt: str = None, limit: int = 10,
                 focus_file_path: str = None, chat_context: str = None):
        self.question = question
        self.use_cloud = use_cloud
        self.system_prompt = system_prompt
        self.limit = limit
        self.focus_file_path = focus_file_path
        self.chat_context = chat_context
        self.query_vector: Optional[List[float]] = None


class KnowledgeService:
    """Orchestrates all intelligence operations — the conductor of the brain."""

    # ── QUERY: Search → Enrich → Reason → Respond ──

    @staticmethod
    async def query(ctx: QueryContext) -> Dict[str, Any]:
        """
        Full RAG pipeline with G-RAG, concept matching, and memory recall.
        Returns: {answer, sources, routing, memories_used}
        """
        from app.services.model_router import classify_prompt, get_best_model

        # 0. Route intent → pick best model
        routing = classify_prompt(ctx.question)

        # 0b. If synthesis intent, run the core synthesis pipeline directly
        if routing["intent"] == "synthesis":
            from app.core.synthesis import synthesize
            syn_result = await synthesize(ctx.question, limit=ctx.limit, system_prompt=ctx.system_prompt)
            return {
                "answer": syn_result["answer"],
                "routing": {**routing, "model": "gemini-3.1-flash-lite"},
                "sources": [
                    {
                        "filename": s["filename"],
                        "path": s["path"],
                        "chunk_index": 0,
                        "rrf_score": 1.0,
                        "search_types": ["synthesis"]
                    }
                    for s in syn_result["sources"]
                ],
                "memories_used": 0,
                "concepts_matched": 0,
                "synthesis_id": syn_result["memory_id"]
            }

        ollama_status = await LLMService.verify_ollama_status()
        available_models = ollama_status.get("models", [])
        
        if ctx.use_cloud:
            from app.services.ollama_client import _get_gemini_keys, _gemini_model
            if _get_gemini_keys():
                routing["model"] = f"{_gemini_model} (cloud)"
            else:
                routing["model"] = get_best_model(ctx.question, available_models) + " (local fallback - no keys)"
        else:
            routing["model"] = get_best_model(ctx.question, available_models)

        # 1. Generate query vector once (reused by search + memory)
        ctx.query_vector = await LLMService.get_embedding(ctx.question)

        # 2. Retrieve relevant chunks (G-RAG: keyword + vector + graph)
        search_results = await HybridSearch.search(
            ctx.question, limit=ctx.limit, query_vector=ctx.query_vector,
            focus_file_path=ctx.focus_file_path
        )

        # 3. Retrieve relevant memories (semantic)
        memories = await MemoryRepo.search_memories_semantic(
            ctx.question, limit=10, query_vector=ctx.query_vector
        )

        # 4. Separate memory types for structured injection
        user_memories = [m for m in memories if m["type"] != "error_alert"]
        error_memories = [m for m in memories if m["type"] == "error_alert"]
        thinking_profiles = [m for m in memories if m["type"] == "thinking_profile"]
        decision_memories = [m for m in memories if m["type"] == "decision_memory"]

        # 5. Concept boost: find concepts matching query, boost related files
        concept_matches = KnowledgeService._find_concept_matches(ctx.question)

        # Fetch evolved User Profile properties (style, decisions)
        try:
            from app.services.user_model import UserModel
            user_profile = UserModel.get_or_create_user_node()
        except Exception:
            user_profile = None

        # 6. Build prompt
        context_str = KnowledgeService._format_search_context(search_results)
        memories_str = KnowledgeService._format_memories(user_memories)
        errors_str = KnowledgeService._format_errors(error_memories)
        decisions_str = KnowledgeService._format_decisions(decision_memories)
        profiles_str = KnowledgeService._format_profiles(thinking_profiles)

        # Detect multi-source retrieval (>= 3 unique files) to trigger synthesis suggestions
        unique_files = {r["filename"] for r in search_results if r.get("filename")}
        suggest_synthesis = len(unique_files) >= 3

        sys_prompt = ctx.system_prompt or KnowledgeService._default_system_prompt(
            profiles_str, suggest_synthesis=suggest_synthesis, user_profile=user_profile
        )

        user_prompt = ""
        if memories_str:
            user_prompt += f"=== USER MEMORIES & PREFERENCES ===\n{memories_str}\n\n"
        if errors_str:
            user_prompt += f"=== PAST RESOLVED ERROR LOGS ===\n{errors_str}\n\n"
        if decisions_str:
            user_prompt += f"=== RELEVANT PAST DECISIONS ===\n{decisions_str}\n\n"
        if concept_matches:
            user_prompt += f"=== RELATED CONCEPTS ===\n{concept_matches}\n\n"

        # Task M2: Inject Conversation Memory Chain
        chat_context = ctx.chat_context
        if chat_context is None:
            from app.core.conversation_memory import ConversationMemory
            chat_context = ConversationMemory.get_context_string()
        if chat_context:
            user_prompt += f"{chat_context}\n\n"

        user_prompt += f"User Question: {ctx.question}\n\n=== RETRIEVED CONTEXT ===\n{context_str}"

        # 7. Generate response
        answer = await LLMService.generate_response(
            prompt=user_prompt,
            system_prompt=sys_prompt,
            use_cloud=ctx.use_cloud,
            model_override=routing["model"] if not ctx.use_cloud else None,
        )

        # Update Conversation Memory Chain
        from app.core.conversation_memory import ConversationMemory
        ConversationMemory.add_interaction(ctx.question, answer)

        # Persist chat turn to DB for long-term user model evolution
        try:
            await MemoryRepo.add_memory(
                "chat_turn",
                ctx.question,
                json.dumps({"question": ctx.question, "answer": answer}, ensure_ascii=False),
                generate_embedding=True
            )
        except Exception as e:
            activity_logger.error("memory", f"Failed to persist chat turn: {str(e)}")

        # 8. Record access for temporal scoring
        accessed_file_ids = {r["file_id"] for r in search_results if r.get("file_id")}
        for fid in accessed_file_ids:
            FileRepo.record_access(fid)

        return {
            "answer": answer,
            "routing": routing,
            "sources": [
                {
                    "filename": r["filename"],
                    "path": r["path"],
                    "chunk_index": r["chunk_index"],
                    "rrf_score": r["rrf_score"],
                    "search_types": r["search_types"]
                }
                for r in search_results
            ],
            "memories_used": len(user_memories) + len(decision_memories),
            "concepts_matched": len(concept_matches) if concept_matches else 0,
        }

    # ── LEARN: Feedback → Strengthen edges → Update memories ──

    @staticmethod
    async def learn_from_click(file_path: str, query: str):
        """User clicked a search result — strengthen relevant edges."""
        from app.core.neuron_network import NeuronNetwork
        from app.db.sqlite import get_db_connection

        file_node_id = f"file:{file_path}"

        # 1. Strengthen file edge
        conn = get_db_connection()
        file_row = conn.execute("SELECT id FROM files WHERE path = ?", (file_path,)).fetchone()
        if file_row:
            FileRepo.record_access(file_row["id"])

        # 2. Strengthen concept edges (not just file edges)
        concept_edges = conn.execute("""
            SELECT target FROM edges 
            WHERE source = ? AND type = 'discusses'
        """, (file_node_id,)).fetchall()

        for edge in concept_edges:
            NeuronNetwork.strengthen_edge(file_node_id, edge["target"], "discusses", amount=0.05)

        activity_logger.info("feedback", f"Learning from click: {file_path}")

    @staticmethod
    async def learn_from_skip(file_path: str, query: str):
        """User skipped a search result — weaken edges slightly."""
        from app.core.neuron_network import NeuronNetwork
        file_node_id = f"file:{file_path}"
        NeuronNetwork.weaken_edge(file_node_id, file_node_id, "related_to", amount=0.02)

    # ── HELPERS ──

    @staticmethod
    def _find_concept_matches(query: str) -> str:
        """Find concept nodes matching the query for context enrichment."""
        from app.db.sqlite import get_db_connection
        conn = get_db_connection()
        query_lower = query.lower()

        concepts = conn.execute("""
            SELECT DISTINCT n.label, n.id FROM nodes n 
            WHERE n.type = 'concept' AND LENGTH(n.label) >= 3
        """).fetchall()

        matched = []
        for c in concepts:
            if c["label"].lower() in query_lower or query_lower in c["label"].lower():
                # Find files discussing this concept
                files = conn.execute("""
                    SELECT DISTINCT e.source FROM edges e 
                    WHERE e.target = ? AND e.type = 'discusses'
                    LIMIT 3
                """, (c["id"],)).fetchall()
                file_list = ", ".join(f["source"].replace("file:", "") for f in files)
                matched.append(f"- Concept '{c['label']}' found in: {file_list}")

        return "\n".join(matched) if matched else ""

    @staticmethod
    def _format_search_context(results: List[Dict]) -> str:
        if not results:
            return "No relevant local documents found."
        return "\n\n".join([
            f"--- SOURCE: {r['filename']} (Path: {r['path']}) ---\n{r['content']}"
            for r in results
        ])

    @staticmethod
    def _format_memories(memories: List[Dict]) -> str:
        return "\n".join([
            f"- [{m.get('score', '?')}] {m['key']}: {m['value'][:200]}"
            for m in memories
        ])

    @staticmethod
    def _format_errors(errors: List[Dict]) -> str:
        return "\n".join([
            f"- [{m.get('score', '?')}] {m['key']} (Solution: {m['value'][:200]})"
            for m in errors
        ])

    @staticmethod
    def _format_decisions(decisions: List[Dict]) -> str:
        return "\n".join([
            f"- {m['key']}: {m['value'][:300]}"
            for m in decisions[:3]
        ])

    @staticmethod
    def _format_profiles(profiles: List[Dict]) -> str:
        return "\n".join([
            f"- {m['key']}: {m['value'][:300]}"
            for m in profiles[:3]
        ])

    @staticmethod
    def _default_system_prompt(profiles_str: str = "", suggest_synthesis: bool = False, user_profile: dict = None) -> str:
        prompt = (
            "Bạn là trợ lý tri thức cá nhân (2nd.brain). "
            "Ngôn ngữ giao tiếp chính: Tiếng Việt.\n\n"
            "QUY TẮC BẮT BUỘC:\n"
            "1. Trả lời bằng tiếng Việt.\n"
            "2. Thông tin phải chính xác, có nguồn gốc. KHÔNG BỊA ĐẶT.\n"
            "3. Khi giải Toán: giải thích cặn kẽ từng bước.\n"
            "4. Khi trả lời về lập trình/IT: WHY trước HOW.\n"
            "5. Khi user yêu cầu code → output [OPENCODE: task].\n"
            "6. Luôn trích dẫn tên file nguồn (nếu có).\n"
            "7. Câu trả lời rõ ràng: Heading, bullet points.\n"
            "8. Không chắc chắn → nói 'chưa xác nhận'."
        )
        if suggest_synthesis:
            prompt += (
                "\n9. HỆ THỐNG PHÁT HIỆN: Câu trả lời này được trích xuất từ nhiều nguồn tài liệu khác nhau (>= 3 nguồn). "
                "BẮT BUỘC bạn phải gợi ý cho người dùng thực hiện tổng hợp chuyên sâu bằng cách thêm câu này vào cuối cùng câu trả lời: "
                "\"Tôi thấy thông tin này được phân bố ở nhiều tài liệu khác nhau. Bạn có muốn tôi thực hiện tổng hợp chuyên sâu (synthesis) không?\""
            )
        if profiles_str:
            prompt += (
                "\n\nPHONG CÁCH TƯ DUY CỦA NGƯỜI DÙNG:\n"
                f"{profiles_str}\n"
                "→ Điều chỉnh góc độ, giọng văn theo các đặc điểm trên."
            )
        if user_profile:
            learning_style = user_profile.get("learning_style", "")
            decision_patterns = user_profile.get("decision_patterns", "")
            if learning_style or decision_patterns:
                prompt += "\n\nHỒ SƠ & THÓI QUEN CỦA NGƯỜI DÙNG (USER PROFILE):"
                if learning_style:
                    prompt += f"\n- Phong cách học tập/làm việc: {learning_style}"
                if decision_patterns:
                    prompt += f"\n- Tiêu chí ra quyết định: {decision_patterns}"
                prompt += "\n→ Hãy điều chỉnh câu trả lời của bạn cho phù hợp tối đa với phong cách học tập và thói quen ra quyết định nêu trên."
        return prompt
