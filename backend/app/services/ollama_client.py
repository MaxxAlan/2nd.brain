import asyncio
import httpx
from typing import List, Dict, Any, Optional
from app.config import settings
from app.db.sqlite import SQLiteDB

# Key rotation state
_gemini_key_index = 0
_gemini_model = "gemini-3.1-flash-lite"


def _get_gemini_keys() -> List[str]:
    """Get all Gemini API keys (comma-separated in DB or .env)."""
    raw_keys = SQLiteDB.get_setting("gemini_api_keys", "").strip()
    raw_key = SQLiteDB.get_setting("gemini_api_key", "").strip()
    raw = raw_keys or raw_key or settings.GEMINI_API_KEY
    if not raw:
        return []
    # Support comma-separated or newline-separated keys
    keys = [k.strip() for k in raw.replace("\n", ",").split(",") if k.strip() and k.startswith("AIza")]
    return keys


async def _call_gemini(prompt: str, system_prompt: str, keys: List[str]) -> Optional[str]:
    """Try Gemini API with key rotation. Returns response or None."""
    global _gemini_key_index
    if not keys:
        return None

    payload = {
        "contents": [{"role": "user", "parts": [{"text": f"{system_prompt}\n\nUser Question: {prompt}"}]}],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 2048}
    }

    # Try each key starting from current index
    for attempt in range(len(keys)):
        idx = (_gemini_key_index + attempt) % len(keys)
        key = keys[idx]
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{_gemini_model}:generateContent?key={key}"
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(url, json=payload)
                if response.status_code == 200:
                    res_json = response.json()
                    candidates = res_json.get("candidates", [])
                    if candidates:
                        candidate = candidates[0]
                        if candidate.get("finishReason") == "SAFETY":
                            print(f"Gemini: Safety block on key #{idx}")
                            continue
                        parts = candidate.get("content", {}).get("parts", [])
                        if parts:
                            _gemini_key_index = (idx + 1) % len(keys)  # next key for next call
                            return parts[0].get("text", "")
                    print(f"Gemini: Empty response on key #{idx}")
                elif response.status_code == 429:
                    print(f"Gemini: Quota exceeded on key #{idx}, rotating...")
                    continue
                else:
                    print(f"Gemini: Error {response.status_code} on key #{idx}")
        except Exception as e:
            print(f"Gemini: Connection error on key #{idx}: {e}")
            continue

    return None  # all keys exhausted

class LLMService:
    @staticmethod
    async def get_embedding(text: str, retries: int = 3) -> Optional[List[float]]:
        """
        Fetches text embedding from local Ollama service with retry.
        Returns a list of floats (vector) or None on failure.
        """
        embed_model = SQLiteDB.get_setting("ollama_embed_model", "").strip() or settings.OLLAMA_EMBED_MODEL
        url = f"{settings.OLLAMA_HOST}/api/embeddings"
        payload = {
            "model": embed_model,
            "prompt": text
        }
        
        for attempt in range(retries):
            try:
                async with httpx.AsyncClient(timeout=15.0) as client:
                    response = await client.post(url, json=payload)
                    if response.status_code == 200:
                        data = response.json()
                        return data.get("embedding", [])
                    elif response.status_code == 503:
                        # Ollama busy — wait and retry
                        await asyncio.sleep(1 + attempt)
                        continue
                    else:
                        raise Exception(f"Ollama returned status {response.status_code}: {response.text}")
            except Exception as e:
                if attempt < retries - 1:
                    await asyncio.sleep(1 + attempt)
                    continue
                print(f"Error fetching embedding from Ollama (after {retries} retries): {str(e)}")
                return None

    @staticmethod
    async def generate_response(
        prompt: str, 
        system_prompt: str = "You are a helpful assistant.",
        use_cloud: bool = False,
        model_override: str = None,
    ) -> str:
        """
        Generates text completion. Uses local Ollama by default.
        Gemini Cloud only if use_cloud=True AND key is available AND quota OK.
        """
        # 1. Cloud (Gemini) with key rotation — ONLY when explicitly requested
        if use_cloud:
            keys = _get_gemini_keys()
            if keys:
                result = await _call_gemini(prompt, system_prompt, keys)
                if result:
                    return result
                print("Gemini: All keys exhausted, falling back to local Ollama.")
            else:
                print("Gemini: No API keys configured.")

        # 2. Local LLM (Ollama) - uses router-selected model
        llm_model = model_override or SQLiteDB.get_setting("ollama_llm_model", "").strip() or settings.OLLAMA_LLM_MODEL
        url = f"{settings.OLLAMA_HOST}/api/chat"
        payload = {
            "model": llm_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            "options": {
                "temperature": 0.2,
                "num_ctx": 8192
            },
            "stream": False
        }
        
        try:
            async with httpx.AsyncClient(timeout=180.0) as client:
                response = await client.post(url, json=payload)
                if response.status_code == 200:
                    data = response.json()
                    content = data.get("message", {}).get("content", "")
                    # Fix encoding issues: strip null bytes, replacement chars
                    content = content.replace("\x00", "")
                    content = content.replace("\ufffd", "")  # remove replacement chars
                    content = content.strip()
                    if not content or len(content) < 2:
                        return "Ollama returned empty response. Model may be unloaded — try again."
                    return content
                else:
                    return f"Error: Ollama returned status {response.status_code}"
        except httpx.ReadTimeout:
            return "Ollama đang bận (indexing/different task). Vui lòng thử lại sau hoặc chuyển sang Gemini Cloud."
        except Exception as e:
            return f"Error: Could not connect to local Ollama at {settings.OLLAMA_HOST}. ({str(e)})"
            
    @staticmethod
    async def verify_ollama_status() -> Dict[str, Any]:
        """Checks if Ollama is running and lists downloaded models."""
        url = f"{settings.OLLAMA_HOST}/api/tags"
        embed_model = SQLiteDB.get_setting("ollama_embed_model", "").strip() or settings.OLLAMA_EMBED_MODEL
        llm_model = SQLiteDB.get_setting("ollama_llm_model", "").strip() or settings.OLLAMA_LLM_MODEL
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                response = await client.get(url)
                if response.status_code == 200:
                    models = [m["name"] for m in response.json().get("models", [])]
                    return {
                        "status": "online",
                        "models": models,
                        "embed_loaded": embed_model in models or any(embed_model in m for m in models),
                        "llm_loaded": llm_model in models or any(llm_model in m for m in models)
                    }
        except Exception:
            pass
        return {"status": "offline", "models": [], "embed_loaded": False, "llm_loaded": False}

    @staticmethod
    async def analyze_document(text: str, filename: str, use_cloud: bool = False) -> Dict[str, Any]:
        """
        Analyzes a document's preview (first 3000 chars) to extract:
        summary, tags, and keywords in a structured JSON response.
        """
        import json
        import re
        
        fallback_res = {
            "summary": text[:200] + ("..." if len(text) > 200 else ""),
            "tags": [],
            "keywords": []
        }
        
        if not text.strip():
            return fallback_res
            
        # Truncate content to avoid model overflow/lag
        preview = text[:3000]
        
        prompt = (
            f"Analyze the document '{filename}' and extract:\n"
            "1. A brief 1-2 sentence summary.\n"
            "2. A list of 2-5 technology/topic tags (e.g. ['FastAPI', 'Docker', 'React']).\n"
            "3. A list of 4-8 keyword tags representing key terms.\n\n"
            "You MUST respond strictly in the following JSON format. Do not write any other explanations:\n"
            "{\n"
            '  "summary": "Your brief summary of the file...",\n'
            '  "tags": ["tag1", "tag2"],\n'
            '  "keywords": ["keyword1", "keyword2"]\n'
            "}\n\n"
            f"=== DOCUMENT PREVIEW ===\n{preview}"
        )
        
        system_prompt = "You are a professional metadata parser. Always return valid JSON only."
        
        try:
            # Use Gemini cloud if available, fall back to local Ollama
            raw_response = await LLMService.generate_response(
                prompt=prompt,
                system_prompt=system_prompt,
                use_cloud=use_cloud
            )
            
            # Clean up response in case LLM wraps it in markdown code fences
            cleaned = raw_response.strip()
            match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
            if match:
                cleaned = match.group(1)
            else:
                match_direct = re.search(r"(\{.*?\})", cleaned, re.DOTALL)
                if match_direct:
                    cleaned = match_direct.group(1)
            
            data = json.loads(cleaned)
            return {
                "summary": str(data.get("summary", fallback_res["summary"])),
                "tags": [str(t) for t in data.get("tags", [])],
                "keywords": [str(k) for k in data.get("keywords", [])]
            }
        except Exception as e:
            print(f"Error parsing metadata via LLM: {str(e)}")
            return fallback_res
