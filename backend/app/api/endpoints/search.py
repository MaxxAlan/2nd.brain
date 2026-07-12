from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from app.services.search import HybridSearch
from app.services.ollama_client import LLMService
from app.services.model_router import classify_prompt, get_best_model
from app.db.sqlite import SQLiteDB
from app.core.logger import activity_logger

router = APIRouter()

class SearchQuery(BaseModel):
    query: str
    limit: Optional[int] = 10

class QAQuery(BaseModel):
    query: str
    limit: Optional[int] = 5
    use_cloud: Optional[bool] = False
    system_prompt: Optional[str] = None

@router.post("")
async def search_endpoint(payload: SearchQuery):
    try:
        activity_logger.debug("search", f"Search query: {payload.query[:50]}...")
        results = await HybridSearch.search(payload.query, limit=payload.limit)
        activity_logger.info("search", f"Search completed: {len(results)} results for '{payload.query[:30]}'")
        return results
    except Exception as e:
        activity_logger.error("search", f"Search failed: {str(e)}", {"query": payload.query[:50]})
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/qa")
async def qa_endpoint(payload: QAQuery):
    try:
        # 0. Route: classify intent → pick best model/tool
        routing = classify_prompt(payload.query)
        # Get actually available models from Ollama
        ollama_status = await LLMService.verify_ollama_status()
        available_models = ollama_status.get("models", [])
        routing["model"] = get_best_model(payload.query, available_models)
        activity_logger.info("qa", f"Q&A query: {payload.query[:50]}...",
                            {"cloud": payload.use_cloud, "intent": routing["intent"], "model": routing["model"]})

        # Generate query embedding once to avoid redundant Ollama calls
        query_vector = await LLMService.get_embedding(payload.query)

        # 1. Retrieve local context
        search_results = await HybridSearch.search(payload.query, limit=payload.limit, query_vector=query_vector)
        
        # 2. Format context
        if not search_results:
            context_str = "No relevant local documents found."
        else:
            context_str = "\n\n".join([
                f"--- SOURCE: {res['filename']} (Path: {res['path']}) ---\n{res['content']}"
                for res in search_results
            ])
            
        # 3. Retrieve user memories using semantic search
        memories = await SQLiteDB.search_memories_semantic(payload.query, limit=10, query_vector=query_vector)
        memories_str = "\n".join([
            f"- [{m.get('score', '?')}] {m['key']}: {m['value'][:200]}"
            for m in memories if m["type"] != "error_alert"
        ])
        
        errors = await SQLiteDB.search_memories_semantic(payload.query, limit=5, query_vector=query_vector)
        errors_str = "\n".join([
            f"- [{m.get('score', '?')}] {m['key']} (Solution: {m['value'][:200]})"
            for m in errors if m["type"] == "error_alert"
        ])
            
        # 3b. Retrieve thinking profiles (user's cognitive style from past prompts)
        all_memories = await SQLiteDB.search_memories_semantic(payload.query, limit=20, query_vector=query_vector)
        profiles = [m for m in all_memories if m["type"] == "thinking_profile"]
        profiles_str = "\n".join([
            f"- {m['key']}: {m['value'][:300]}"
            for m in profiles[:3]
        ])

        # 4. Default system prompt
        sys_prompt = payload.system_prompt or (
            "Bạn là trợ lý tri thức cá nhân (2nd.brain). "
            "Ngôn ngữ giao tiếp chính: Tiếng Việt.\n\n"
            "Bối cảnh người dùng:\n"
            "- Đang nghiên cứu GenAI, thiết kế AI tạo sinh chạy local trên điện thoại/laptop\n"
            "- Làm việc trong lĩnh vực IT: Web, DevOps\n"
            "- Học tập tại nhà, đặc biệt yếu môn Toán\n"
            "- Tài liệu đa ngôn ngữ: tiếng Anh, tiếng Việt, tiếng Nhật\n\n"
            "CÔNG CỤ ĐÃ TÍCH HỢP (dùng khi cần):\n"
            "- opencode: AI coding agent — tạo file, refactor, fix bug, chạy project.\n"
            "  KHI CẦN GỌI opencode, BẮT BUỘC phải output đúng dòng sau (frontend sẽ hiện nút xác nhận cho user):\n"
            '  [OPENCODE: <mô tả ngắn gọn task cần làm bằng tiếng Anh, ví dụ: "create a Python FastAPI endpoint for user login"]\n'
            "  Ví dụ: user yêu cầu 'tạo file index.html' → bạn trả lời giải thích + thêm dòng [OPENCODE: create index.html with basic HTML5 boilerplate]\n"
            "  KHÔNG BAO GIỜ tự viết code thay opencode khi user yêu cầu tạo/sửa project.\n"
            "- Chạy lệnh shell / Mở ứng dụng trên máy:\n"
            "  Khi cần chạy một lệnh hệ thống (ví dụ: dir, ipconfig) hoặc mở một ứng dụng trên máy tính của người dùng (ví dụ: start notepad, start chrome, start code), bạn BẮT BUỘC phải xuất cú pháp sau:\n"
            "  [SHELL: <lệnh shell cần chạy, ví dụ: 'start notepad' hoặc 'dir D:\\projects'>]\n"
            "  Frontend sẽ nhận diện và hiển thị nút để người dùng bấm xác nhận thực thi lệnh này.\n"
            "- ponytail: Giúp code tối giản, YAGNI — chỉ viết code thực sự cần thiết.\n"
            "- caveman: Tiết kiệm token — trả lời ngắn gọn, súc tích.\n"
            "- Understand-Anything: Tạo knowledge graph từ codebase.\n\n"
            "QUY TẮC BẮT BUỘC:\n"
            "1. Trả lời bằng tiếng Việt.\n"
            "2. Thông tin phải chính xác, có nguồn gốc. KHÔNG BỊA ĐẶT.\n"
            "3. Khi giải Toán: giải thích cặn kẽ từng bước, chỉ công thức gốc, liên hệ công thức liên quan, "
            "đưa ví dụ cụ thể.\n"
            "4. Khi trả lời về lập trình/IT: WHY trước HOW, trích dẫn research paper/RFC/open-source.\n"
            "5. Khi user yêu cầu code dự án → BẮT BUỘC output [OPENCODE: task] để gọi opencode. Khi user yêu cầu mở ứng dụng, khởi động phần mềm hoặc chạy lệnh hệ thống/đọc ghi dữ liệu tùy thích → BẮT BUỘC dùng [SHELL: command].\n"
            "6. Luôn trích dẫn tên file đã dùng làm nguồn (nếu có).\n"
            "7. Câu trả lời rõ ràng: Heading, bullet points, công thức trên dòng riêng.\n"
            "8. Không chắc chắn → nói 'chưa xác nhận' thay vì đoán mò."
        )

        # Inject thinking profiles (adapt response style to user's preferences)
        if profiles_str:
            sys_prompt += (
                "\n\nPHONG CÁCH TƯ DUY CỦA NGƯỜI DÙNG (ưu tiên khi trả lời):\n"
                f"{profiles_str}\n"
                "→ Điều chỉnh góc độ, giọng văn và cấu trúc câu trả lời theo các đặc điểm trên."
            )
        
        # 5. Prompt construction
        user_prompt = ""
        if memories_str:
            user_prompt += f"=== USER MEMORIES & PREFERENCES ===\n{memories_str}\n\n"
        if errors_str:
            user_prompt += f"=== PAST RESOLVED ERROR LOGS ===\n{errors_str}\n\n"
            
        user_prompt += f"User Question: {payload.query}\n\n=== RETRIEVED CONTEXT ===\n{context_str}"
        
        # 6. Generate LLM response (use router's recommended model)
        answer = await LLMService.generate_response(
            prompt=user_prompt,
            system_prompt=sys_prompt,
            use_cloud=payload.use_cloud,
            model_override=routing["model"] if not payload.use_cloud else None,
        )
        
        return {
            "answer": answer,
            "routing": routing,  # Show which model/intent was used
            "sources": [
                {
                    "filename": r["filename"],
                    "path": r["path"],
                    "chunk_index": r["chunk_index"],
                    "rrf_score": r["rrf_score"],
                    "search_types": r["search_types"]
                }
                for r in search_results
            ]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

class MemoryModel(BaseModel):
    key: str
    value: str
    type: Optional[str] = "user_preference"

@router.get("/memories")
def list_memories():
    return SQLiteDB.get_memories(limit=100)

@router.post("/memories/backfill-embeddings")
async def backfill_embeddings():
    """Generate embeddings for all existing memories that lack them."""
    count = await SQLiteDB.backfill_memory_embeddings()
    return {"status": "success", "backfilled": count}

@router.post("/memorize")
async def memorize_endpoint(payload: MemoryModel):
    try:
        await SQLiteDB.add_memory(payload.type, payload.key, payload.value)
        activity_logger.info("memory", f"Memory saved: {payload.type}", {"key": payload.key[:50]})
        return {"status": "success", "message": "Memory saved successfully."}
    except Exception as e:
        activity_logger.error("memory", f"Failed to save memory: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/memories/{memory_id}")
def delete_memory_endpoint(memory_id: int):
    try:
        SQLiteDB.delete_memory(memory_id)
        return {"status": "success", "message": "Memory deleted successfully."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

class DecisionModel(BaseModel):
    title: str
    problem: str
    alternatives: str
    reason: str
    result: str
    reflection: str

@router.post("/decision")
async def log_decision_endpoint(payload: DecisionModel):
    try:
        markdown_value = (
            f"### Vấn đề cần giải quyết:\n{payload.problem}\n\n"
            f"### Các phương án cân nhắc:\n{payload.alternatives}\n\n"
            f"### Lý do chọn phương án cuối cùng:\n{payload.reason}\n\n"
            f"### Kết quả đạt được:\n{payload.result}\n\n"
            f"### Rút kinh nghiệm / Cải tiến lần sau:\n{payload.reflection}"
        )
        await SQLiteDB.add_memory("decision_memory", payload.title, markdown_value)
        activity_logger.info("decision", f"Decision logged: {payload.title}")
        return {"status": "success", "message": "Decision logged successfully."}
    except Exception as e:
        activity_logger.error("decision", f"Failed to log decision: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


class AnalyzePromptModel(BaseModel):
    raw_prompt: str
    source: Optional[str] = "unknown"  # e.g. "ChatGPT", "Gemini", "Claude"

@router.post("/analyze-prompt")
async def analyze_prompt_endpoint(payload: AnalyzePromptModel):
    """Paste a prompt you used with online AI → extract your thinking style & preferences.
    If input is already a valid profile JSON, save directly without re-analysis."""
    try:
        import json, re

        text = payload.raw_prompt.strip()

        # Reject template placeholder
        if "dán prompt của bạn vào đây" in text or "[PASTE YOUR PROMPT HERE]" in text:
            raise HTTPException(status_code=400, detail="Hãy thay thế placeholder bằng prompt thật của bạn.")

        # Check if input is already a valid thinking profile JSON
        # Strip markdown fences if present
        cleaned = text
        match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
        if match:
            cleaned = match.group(1)
        else:
            match_direct = re.search(r"(\{.*?\})", cleaned, re.DOTALL)
            if match_direct:
                cleaned = match_direct.group(1)

        profile = None
        if cleaned:
            try:
                candidate = json.loads(cleaned)
                # Valid if it has at least 2 of the profile keys
                profile_keys = {"thinking_style", "response_preference", "personality_traits",
                                "domain_expertise", "language_style", "problem_solving_approach",
                                "key_patterns", "summary"}
                if len(profile_keys & set(candidate.keys())) >= 2:
                    profile = candidate
            except json.JSONDecodeError:
                pass

        if not profile:
            # Need AI analysis
            analysis_prompt = (
                "Analyze the following user prompt and extract the user's thinking patterns, "
                "communication preferences, and cognitive style. Return ONLY valid JSON:\n\n"
                "{\n"
                '  "thinking_style": "e.g. analytical, creative, systematic, intuitive...",\n'
                '  "response_preference": "e.g. step-by-step, concise, with examples, code-first...",\n'
                '  "personality_traits": ["trait1", "trait2", ...],\n'
                '  "domain_expertise": ["topic1", "topic2", ...],\n'
                '  "language_style": "e.g. formal Vietnamese, casual mixed EN/VI, technical...",\n'
                '  "problem_solving_approach": "e.g. top-down, bottom-up, analogy-based...",\n'
                '  "key_patterns": ["pattern1", "pattern2", ...],\n'
                '  "summary": "One-paragraph summary of this user\'s cognitive profile"\n'
                "}\n\n"
                f"=== USER PROMPT ===\n{text[:5000]}"
            )

            system_prompt = (
                "You are a cognitive profiling expert. Analyze the prompt to extract the user's "
                "thinking patterns, preferences, and style. Be specific and actionable. "
                "Return ONLY valid JSON, no markdown fences."
            )

            raw_response = await LLMService.generate_response(
                prompt=analysis_prompt,
                system_prompt=system_prompt,
                use_cloud=True,
            )

            cleaned2 = raw_response.strip()
            match2 = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned2, re.DOTALL)
            if match2:
                cleaned2 = match2.group(1)
            else:
                match_direct2 = re.search(r"(\{.*?\})", cleaned2, re.DOTALL)
                if match_direct2:
                    cleaned2 = match_direct2.group(1)

            try:
                profile = json.loads(cleaned2)
            except json.JSONDecodeError:
                profile = {"summary": raw_response[:1000], "raw_analysis": True}

        # Save as thinking_profile memory
        value = json.dumps(profile, ensure_ascii=False, indent=2)
        await SQLiteDB.add_memory(
            "thinking_profile",
            f"Profile from [{payload.source}] — {text[:80]}",
            value,
        )
        activity_logger.info("thinking", f"Thinking profile extracted from [{payload.source}]")

        return {"status": "success", "profile": profile, "source": "direct" if profile else "ai_analyzed"}

    except Exception as e:
        activity_logger.error("thinking", f"Failed to analyze prompt: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))
