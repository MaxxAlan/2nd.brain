import re
from typing import Dict, Any, List, Tuple

# ponytail: keyword router — ceiling is nuance/ambiguity, upgrade to small classifier LLM if accuracy matters
# All models assumed available via Ollama. Router picks best fit per prompt.

MODELS = {
    "qwen2.5:1.5b": {
        "tags": ["coding", "fast", "small", "local"],
        "strengths": ["code generation", "code review", "refactoring", "debugging", "function writing"],
        "ctx": 4096,
        "speed": "fast",
        "privacy": "local",
    },
    "llama3.2:3b": {
        "tags": ["general", "multilingual", "reasoning", "local"],
        "strengths": ["Q&A", "explanation", "math", "summarization", "Vietnamese", "Japanese"],
        "ctx": 8192,
        "speed": "medium",
        "privacy": "local",
    },
    "gemini-3.1-flash-lite": {
        "tags": ["cloud", "fast", "reasoning"],
        "strengths": ["complex reasoning", "long context", "multi-step", "creative writing"],
        "ctx": 1048576,
        "speed": "fast",
        "privacy": "cloud",
    },
}

# Keyword patterns → (intent, priority)
# Priority: higher = more specific match wins
INTENT_RULES: List[Tuple[str, float, str, str]] = [
    # Code-specific (highest priority — coding tasks go to qwen)
    (r"\b(code|function|class|method|implement|refactor|debug|fix bug|error|exception|traceback|stacktrace)\b", 90, "coding", "qwen2.5:1.5b"),
    (r"\b(tạo|viết|sửa|chỉnh sửa|code|đoạn code|hàm|class)\b", 90, "coding", "qwen2.5:1.5b"),
    (r"\b(python|javascript|typescript|rust|golang|java|c\+\+|html|css|sql|bash|powershell)\b", 85, "coding", "qwen2.5:1.5b"),
    (r"\b(bug|crash|exception|stacktrace|traceback|error|sai|lỗi)\b.*\b(fix|sửa|giải quyết|resolve)\b", 95, "coding", "qwen2.5:1.5b"),
    (r"\b(file|create|write|save|tạo file|ghi file)\b.*\.(py|js|ts|html|css|json|yaml|md|sh|bat)\b", 85, "coding", "qwen2.5:1.5b"),

    # Security-sensitive → always local, never cloud
    (r"\b(password|secret|token|api.key|credential|private.key|auth)\b", 100, "security", "qwen2.5:1.5b"),
    (r"\b(mật khẩu|khóa|bảo mật|token|key)\b", 100, "security", "qwen2.5:1.5b"),

    # Complex reasoning → cloud
    (r"\b(prove|proof|mathematical|theorem|calculus|derivative|integral|linear algebra)\b", 80, "math", "gemini-3.1-flash-lite"),
    (r"\b(giải thích|phân tích|so sánh|đánh giá|evaluation)\b.*\b(chi tiết|detail|sâu|deep)\b", 75, "analysis", "gemini-3.1-flash-lite"),
    (r"\b(multi.?step|multi.?turn|complex|phức tạp|nhiều bước)\b", 75, "complex", "gemini-3.1-flash-lite"),

    # Japanese language → llama (better multilingual)
    (r"[\u3040-\u309f\u30a0-\u30ff]", 70, "japanese", "llama3.2:3b"),
    (r"\b(japanese|nihongo|日本語| JLPT)\b", 70, "japanese", "llama3.2:3b"),

    # Synthesis trigger
    (r"\b(synthesis|tổng hợp chuyên sâu|tổng hợp tài liệu|tổng hợp từ nhiều nguồn)\b", 95, "synthesis", "gemini-3.1-flash-lite"),
]


def classify_prompt(prompt: str) -> Dict[str, Any]:
    """
    Classify user prompt and route to best model/tool.
    Returns: { intent, model, confidence, reasoning, tool }
    """
    prompt_lower = prompt.lower().strip()

    best_match: Tuple[float, str, str] = (0, "general", "llama3.2:3b")
    matches: List[Dict[str, str]] = []

    for pattern, priority, intent, model in INTENT_RULES:
        if re.search(pattern, prompt_lower):
            matches.append({"intent": intent, "model": model, "priority": priority})
            if priority > best_match[0]:
                best_match = (priority, intent, model)

    # Default: general Q&A → llama3.2:3b
    if best_match[0] == 0:
        return {
            "intent": "general",
            "model": "llama3.2:3b",
            "confidence": "high",
            "reasoning": "Default: general Q&A → llama3.2:3b",
            "tool": "rag",
            "all_matches": [],
        }

    _, intent, model = best_match
    confidence = "high" if best_match[0] >= 85 else "medium" if best_match[0] >= 70 else "low"

    # Pick tool based on intent
    tool = "rag"  # default: search knowledge base + answer
    if intent == "coding":
        tool = "code"  # suggest opencode for file-level changes
    elif intent == "synthesis":
        tool = "synthesis"
    elif intent in ("math", "analysis", "complex"):
        tool = "rag"  # use retrieved context + strong reasoning

    return {
        "intent": intent,
        "model": model,
        "confidence": confidence,
        "reasoning": f"Matched '{intent}' (priority {best_match[0]}) → {model}",
        "tool": tool,
        "all_matches": matches,
    }


def get_available_models(downloaded: List[str]) -> List[Dict[str, Any]]:
    """Returns models info, filtered by what's actually downloaded."""
    result = []
    for name, info in MODELS.items():
        available = any(name in m or name.split(":")[0] in m for m in downloaded)
        result.append({"name": name, **info, "available": available})
    return result


def get_best_model(prompt: str, downloaded: List[str]) -> str:
    """Get best available model for prompt, fallback to whatever's installed."""
    routing = classify_prompt(prompt)
    preferred = routing["model"]
    # Check if preferred model is available
    if any(preferred in m or preferred.split(":")[0] in m for m in downloaded):
        return preferred
    # Fallback: first available LLM (not embed model)
    for m in downloaded:
        if "embed" not in m and "nomic" not in m:
            return m
    return "llama3.2:3b"  # last resort


# Quick self-check
if __name__ == "__main__":
    tests = [
        "viết function sort trong Python",
        "chào mày, thế nào rồi",
        "fix bug null pointer exception",
        "giải thích integral by parts chi tiết",
        "tạo file index.html với boilerplate",
        "mật khẩu của tôi bị leak",
        "日本語の JLPT N3 単語",
        "so sánh React vs Vue",
    ]
    for t in tests:
        r = classify_prompt(t)
        print(f"[{r['intent']:>10}] {r['model']:<20} | {t}")
