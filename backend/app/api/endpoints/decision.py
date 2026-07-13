import json
import re
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
from app.db.repos.memory_repo import MemoryRepo
from app.services.ollama_client import LLMService
from app.core.logger import activity_logger

router = APIRouter()

class DecisionModel(BaseModel):
    title: str
    problem: str
    alternatives: str
    reason: str
    result: str
    reflection: str

@router.post("")
async def log_decision_endpoint(payload: DecisionModel):
    try:
        markdown_value = (
            f"### Vấn đề cần giải quyết:\n{payload.problem}\n\n"
            f"### Các phương án cân nhắc:\n{payload.alternatives}\n\n"
            f"### Lý do chọn phương án cuối cùng:\n{payload.reason}\n\n"
            f"### Kết quả đạt được:\n{payload.result}\n\n"
            f"### Rút kinh nghiệm / Cải tiến lần sau:\n{payload.reflection}"
        )
        await MemoryRepo.add_memory("decision_memory", payload.title, markdown_value)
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
        await MemoryRepo.add_memory(
            "thinking_profile",
            f"Profile from [{payload.source}] — {text[:80]}",
            value,
        )
        activity_logger.info("thinking", f"Thinking profile extracted from [{payload.source}]")

        return {"status": "success", "profile": profile, "source": "direct" if profile else "ai_analyzed"}

    except Exception as e:
        activity_logger.error("thinking", f"Failed to analyze prompt: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))
