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
            async with httpx.AsyncClient(timeout=600.0) as client:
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

    @staticmethod
    async def describe_image(img_bytes: bytes, mime_type: str) -> Optional[str]:
        """
        Describes an image using local Ollama Vision model, 
        or falls back to Gemini Cloud API if local is offline.
        """
        import base64
        import httpx
        from app.config import settings

        img_b64 = base64.b64encode(img_bytes).decode("utf-8")
        prompt = "Describe this image in detail. Include text visible in the image, objects, colors, layout, and context."

        # 1. Try local Ollama Vision if online
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                tags_resp = await client.get(f"{settings.OLLAMA_HOST}/api/tags")
                if tags_resp.status_code == 200:
                    models = [m["name"] for m in tags_resp.json().get("models", [])]
                    vision_model = None
                    for m in models:
                        if any(v in m.lower() for v in ("llava", "bakllava", "moondream", "minicpm-v")):
                            vision_model = m
                            break
                    if vision_model:
                        print(f"Ollama Vision: Describing image via model '{vision_model}'...")
                        resp = await client.post(
                            f"{settings.OLLAMA_HOST}/api/generate",
                            json={
                                "model": vision_model,
                                "prompt": prompt,
                                "images": [img_b64],
                                "stream": False,
                            },
                            timeout=60.0,
                        )
                        if resp.status_code == 200:
                            description = resp.json().get("response", "").strip()
                            if description:
                                return description
        except Exception as e:
            print(f"Ollama Vision: Failed or skipped. ({str(e)})")

        # 2. Fallback to Gemini Cloud API
        print("Gemini Cloud: Attempting multimodal vision fallback...")
        keys = _get_gemini_keys()
        if not keys:
            print("Gemini Cloud: No API keys configured.")
            return None

        # Clean mime_type (e.g. image/jpg -> image/jpeg)
        clean_mime = mime_type.lower()
        if "jpg" in clean_mime:
            clean_mime = "image/jpeg"
        elif "png" in clean_mime:
            clean_mime = "image/png"
        elif "webp" in clean_mime:
            clean_mime = "image/webp"
        elif "gif" in clean_mime:
            clean_mime = "image/gif"
        else:
            clean_mime = "image/jpeg"

        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt},
                        {
                            "inlineData": {
                                "mimeType": clean_mime,
                                "data": img_b64
                            }
                        }
                    ]
                }
            ],
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 2048}
        }

        # Try keys starting from current index
        global _gemini_key_index
        for attempt in range(len(keys)):
            idx = (_gemini_key_index + attempt) % len(keys)
            key = keys[idx]
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={key}"
            try:
                async with httpx.AsyncClient(timeout=45.0) as client:
                    response = await client.post(url, json=payload)
                    if response.status_code == 200:
                        res_json = response.json()
                        candidates = res_json.get("candidates", [])
                        if candidates:
                            candidate = candidates[0]
                            parts = candidate.get("content", {}).get("parts", [])
                            if parts:
                                _gemini_key_index = (idx + 1) % len(keys)
                                return parts[0].get("text", "").strip()
                    elif response.status_code == 404 or response.status_code == 400:
                        # Fallback model in case 2.5-flash is not available on beta endpoint
                        fallback_url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={key}"
                        response = await client.post(fallback_url, json=payload)
                        if response.status_code == 200:
                            res_json = response.json()
                            candidates = res_json.get("candidates", [])
                            if candidates:
                                candidate = candidates[0]
                                parts = candidate.get("content", {}).get("parts", [])
                                if parts:
                                    _gemini_key_index = (idx + 1) % len(keys)
                                    return parts[0].get("text", "").strip()
                    print(f"Gemini Cloud Vision: Error {response.status_code} on key #{idx}")
            except Exception as e:
                print(f"Gemini Cloud Vision: Connection error on key #{idx}: {e}")
                continue

        return None

    @staticmethod
    def describe_image_sync(img_bytes: bytes, mime_type: str) -> Optional[str]:
        """
        Synchronous version of describe_image, using httpx.Client.
        """
        import base64
        import httpx
        from app.config import settings

        img_b64 = base64.b64encode(img_bytes).decode("utf-8")
        prompt = "Describe this image in detail. Include text visible in the image, objects, colors, layout, and context."

        # 1. Try local Ollama Vision
        try:
            with httpx.Client(timeout=3.0) as client:
                tags_resp = client.get(f"{settings.OLLAMA_HOST}/api/tags")
                if tags_resp.status_code == 200:
                    models = [m["name"] for m in tags_resp.json().get("models", [])]
                    vision_model = None
                    for m in models:
                        if any(v in m.lower() for v in ("llava", "bakllava", "moondream", "minicpm-v")):
                            vision_model = m
                            break
                    if vision_model:
                        print(f"Ollama Vision: Describing image via model '{vision_model}'...")
                        resp = client.post(
                            f"{settings.OLLAMA_HOST}/api/generate",
                            json={
                                "model": vision_model,
                                "prompt": prompt,
                                "images": [img_b64],
                                "stream": False,
                            },
                            timeout=60.0,
                        )
                        if resp.status_code == 200:
                            description = resp.json().get("response", "").strip()
                            if description:
                                return description
        except Exception as e:
            print(f"Ollama Vision: Failed or skipped. ({str(e)})")

        # 2. Fallback to Gemini Cloud API
        print("Gemini Cloud: Attempting multimodal vision fallback (sync)...")
        keys = _get_gemini_keys()
        if not keys:
            print("Gemini Cloud: No API keys configured.")
            return None

        # Clean mime_type (e.g. image/jpg -> image/jpeg)
        clean_mime = mime_type.lower()
        if "jpg" in clean_mime:
            clean_mime = "image/jpeg"
        elif "png" in clean_mime:
            clean_mime = "image/png"
        elif "webp" in clean_mime:
            clean_mime = "image/webp"
        elif "gif" in clean_mime:
            clean_mime = "image/gif"
        else:
            clean_mime = "image/jpeg"

        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt},
                        {
                            "inlineData": {
                                "mimeType": clean_mime,
                                "data": img_b64
                            }
                        }
                    ]
                }
            ],
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 2048}
        }

        # Try keys starting from current index
        global _gemini_key_index
        for attempt in range(len(keys)):
            idx = (_gemini_key_index + attempt) % len(keys)
            key = keys[idx]
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={key}"
            try:
                with httpx.Client(timeout=45.0) as client:
                    response = client.post(url, json=payload)
                    if response.status_code == 200:
                        res_json = response.json()
                        candidates = res_json.get("candidates", [])
                        if candidates:
                            candidate = candidates[0]
                            parts = candidate.get("content", {}).get("parts", [])
                            if parts:
                                _gemini_key_index = (idx + 1) % len(keys)
                                return parts[0].get("text", "").strip()
                    elif response.status_code == 404 or response.status_code == 400:
                        fallback_url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={key}"
                        response = client.post(fallback_url, json=payload)
                        if response.status_code == 200:
                            res_json = response.json()
                            candidates = res_json.get("candidates", [])
                            if candidates:
                                candidate = candidates[0]
                                parts = candidate.get("content", {}).get("parts", [])
                                if parts:
                                    _gemini_key_index = (idx + 1) % len(keys)
                                    return parts[0].get("text", "").strip()
                    print(f"Gemini Cloud Vision: Error {response.status_code} on key #{idx}")
            except Exception as e:
                print(f"Gemini Cloud Vision: Connection error on key #{idx}: {e}")
                continue

        return None

    @staticmethod
    def _parse_extracted_json(text: str) -> Dict[str, Any]:
        import re
        import json
        fallback = {"nodes": [], "edges": []}
        if not text:
            return fallback
        cleaned = text.strip()
        
        # Try direct parse
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            pass
            
        # Try extracting JSON block via regex (first {...})
        match = re.search(r'(\{.*\})', cleaned, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(1))
            except json.JSONDecodeError:
                pass
                
        # Try cleaning markdown codeblock indicator
        cleaned = re.sub(r'^```json\s*', '', cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r'\s*```$', '', cleaned)
        try:
            return json.loads(cleaned.strip())
        except json.JSONDecodeError:
            pass
            
        return fallback

    @staticmethod
    async def extract_diagram_graph(img_bytes: bytes, mime_type: str) -> Dict[str, Any]:
        """
        Analyzes a diagram/flowchart/architecture image and extracts nodes and edges.
        Uses local Ollama vision model, or falls back to Gemini Cloud JSON mode.
        """
        import base64
        import httpx
        from app.config import settings

        fallback = {"nodes": [], "edges": []}
        img_b64 = base64.b64encode(img_bytes).decode("utf-8")
        
        prompt = (
            "Analyze the provided flowchart/architecture diagram image.\n"
            "Identify all core nodes (components, servers, databases, actors, processes) and the directed relationships/connections between them.\n"
            "Respond ONLY with a valid JSON object matching this structure, without markdown backticks or commentary:\n"
            "{\n"
            "  \"nodes\": [\n"
            "    {\"id\": \"unique_lowercase_id\", \"label\": \"Short name\", \"type\": \"component|database|actor|network|process|user\"}\n"
            "  ],\n"
            "  \"edges\": [\n"
            "    {\"source\": \"source_node_id\", \"target\": \"target_node_id\", \"type\": \"calls|sends_to|depends_on|writes_to|reads_from\"}\n"
            "  ]\n"
            "}"
        )

        # 1. Try local Ollama Vision
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                tags_resp = await client.get(f"{settings.OLLAMA_HOST}/api/tags")
                if tags_resp.status_code == 200:
                    models = [m["name"] for m in tags_resp.json().get("models", [])]
                    vision_model = None
                    for m in models:
                        if any(v in m.lower() for v in ("llava", "bakllava", "moondream", "minicpm-v")):
                            vision_model = m
                            break
                    if vision_model:
                        print(f"Ollama Vision (Diagram): Extracting graph via model '{vision_model}'...")
                        resp = await client.post(
                            f"{settings.OLLAMA_HOST}/api/generate",
                            json={
                                "model": vision_model,
                                "prompt": prompt,
                                "images": [img_b64],
                                "stream": False,
                                "format": "json"
                            },
                            timeout=60.0,
                        )
                        if resp.status_code == 200:
                            res_text = resp.json().get("response", "").strip()
                            result = LLMService._parse_extracted_json(res_text)
                            if result.get("nodes") or result.get("edges"):
                                return result
        except Exception as e:
            print(f"Ollama Vision (Diagram): Failed or skipped. ({str(e)})")

        # 2. Fallback to Gemini Cloud API (with responseMimeType JSON)
        print("Gemini Cloud (Diagram): Attempting multimodal diagram extraction fallback...")
        keys = _get_gemini_keys()
        if not keys:
            print("Gemini Cloud (Diagram): No API keys configured.")
            return fallback

        clean_mime = mime_type.lower()
        if "jpg" in clean_mime:
            clean_mime = "image/jpeg"
        elif "png" in clean_mime:
            clean_mime = "image/png"
        elif "webp" in clean_mime:
            clean_mime = "image/webp"
        elif "gif" in clean_mime:
            clean_mime = "image/gif"
        else:
            clean_mime = "image/jpeg"

        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt},
                        {
                            "inlineData": {
                                "mimeType": clean_mime,
                                "data": img_b64
                            }
                        }
                    ]
                }
            ],
            "generationConfig": {
                "temperature": 0.1, 
                "maxOutputTokens": 2048,
                "responseMimeType": "application/json"
            }
        }

        global _gemini_key_index
        for attempt in range(len(keys)):
            idx = (_gemini_key_index + attempt) % len(keys)
            key = keys[idx]
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={key}"
            try:
                async with httpx.AsyncClient(timeout=45.0) as client:
                    response = await client.post(url, json=payload)
                    if response.status_code == 200:
                        res_json = response.json()
                        candidates = res_json.get("candidates", [])
                        if candidates:
                            candidate = candidates[0]
                            parts = candidate.get("content", {}).get("parts", [])
                            if parts:
                                _gemini_key_index = (idx + 1) % len(keys)
                                res_text = parts[0].get("text", "").strip()
                                return LLMService._parse_extracted_json(res_text)
                    elif response.status_code == 404 or response.status_code == 400:
                        fallback_url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={key}"
                        response = await client.post(fallback_url, json=payload)
                        if response.status_code == 200:
                            res_json = response.json()
                            candidates = res_json.get("candidates", [])
                            if candidates:
                                candidate = candidates[0]
                                parts = candidate.get("content", {}).get("parts", [])
                                if parts:
                                    _gemini_key_index = (idx + 1) % len(keys)
                                    res_text = parts[0].get("text", "").strip()
                                    return LLMService._parse_extracted_json(res_text)
                    print(f"Gemini Cloud (Diagram): Error {response.status_code} on key #{idx}")
            except Exception as e:
                print(f"Gemini Cloud (Diagram): Connection error on key #{idx}: {e}")
                continue

        return fallback

    @staticmethod
    def extract_diagram_graph_sync(img_bytes: bytes, mime_type: str) -> Dict[str, Any]:
        """
        Synchronous version of extract_diagram_graph, using httpx.Client.
        """
        import base64
        import httpx
        from app.config import settings

        fallback = {"nodes": [], "edges": []}
        img_b64 = base64.b64encode(img_bytes).decode("utf-8")
        
        prompt = (
            "Analyze the provided flowchart/architecture diagram image.\n"
            "Identify all core nodes (components, servers, databases, actors, processes) and the directed relationships/connections between them.\n"
            "Respond ONLY with a valid JSON object matching this structure, without markdown backticks or commentary:\n"
            "{\n"
            "  \"nodes\": [\n"
            "    {\"id\": \"unique_lowercase_id\", \"label\": \"Short name\", \"type\": \"component|database|actor|network|process|user\"}\n"
            "  ],\n"
            "  \"edges\": [\n"
            "    {\"source\": \"source_node_id\", \"target\": \"target_node_id\", \"type\": \"calls|sends_to|depends_on|writes_to|reads_from\"}\n"
            "  ]\n"
            "}"
        )

        # 1. Try local Ollama Vision
        try:
            with httpx.Client(timeout=3.0) as client:
                tags_resp = client.get(f"{settings.OLLAMA_HOST}/api/tags")
                if tags_resp.status_code == 200:
                    models = [m["name"] for m in tags_resp.json().get("models", [])]
                    vision_model = None
                    for m in models:
                        if any(v in m.lower() for v in ("llava", "bakllava", "moondream", "minicpm-v")):
                            vision_model = m
                            break
                    if vision_model:
                        print(f"Ollama Vision (Diagram): Extracting graph via model '{vision_model}'...")
                        resp = client.post(
                            f"{settings.OLLAMA_HOST}/api/generate",
                            json={
                                "model": vision_model,
                                "prompt": prompt,
                                "images": [img_b64],
                                "stream": False,
                                "format": "json"
                            },
                            timeout=60.0,
                        )
                        if resp.status_code == 200:
                            res_text = resp.json().get("response", "").strip()
                            result = LLMService._parse_extracted_json(res_text)
                            if result.get("nodes") or result.get("edges"):
                                return result
        except Exception as e:
            print(f"Ollama Vision (Diagram): Failed or skipped. ({str(e)})")

        # 2. Fallback to Gemini Cloud API
        print("Gemini Cloud (Diagram): Attempting multimodal diagram extraction fallback...")
        keys = _get_gemini_keys()
        if not keys:
            print("Gemini Cloud (Diagram): No API keys configured.")
            return fallback

        clean_mime = mime_type.lower()
        if "jpg" in clean_mime:
            clean_mime = "image/jpeg"
        elif "png" in clean_mime:
            clean_mime = "image/png"
        elif "webp" in clean_mime:
            clean_mime = "image/webp"
        elif "gif" in clean_mime:
            clean_mime = "image/gif"
        else:
            clean_mime = "image/jpeg"

        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt},
                        {
                            "inlineData": {
                                "mimeType": clean_mime,
                                "data": img_b64
                            }
                        }
                    ]
                }
            ],
            "generationConfig": {
                "temperature": 0.1, 
                "maxOutputTokens": 2048,
                "responseMimeType": "application/json"
            }
        }

        global _gemini_key_index
        for attempt in range(len(keys)):
            idx = (_gemini_key_index + attempt) % len(keys)
            key = keys[idx]
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={key}"
            try:
                with httpx.Client(timeout=45.0) as client:
                    response = client.post(url, json=payload)
                    if response.status_code == 200:
                        res_json = response.json()
                        candidates = res_json.get("candidates", [])
                        if candidates:
                            candidate = candidates[0]
                            parts = candidate.get("content", {}).get("parts", [])
                            if parts:
                                _gemini_key_index = (idx + 1) % len(keys)
                                res_text = parts[0].get("text", "").strip()
                                return LLMService._parse_extracted_json(res_text)
                    elif response.status_code == 404 or response.status_code == 400:
                        fallback_url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={key}"
                        response = client.post(fallback_url, json=payload)
                        if response.status_code == 200:
                            res_json = response.json()
                            candidates = response.json().get("candidates", [])
                            if candidates:
                                candidate = candidates[0]
                                parts = candidate.get("content", {}).get("parts", [])
                                if parts:
                                    _gemini_key_index = (idx + 1) % len(keys)
                                    res_text = parts[0].get("text", "").strip()
                                    return LLMService._parse_extracted_json(res_text)
                    print(f"Gemini Cloud (Diagram): Error {response.status_code} on key #{idx}")
            except Exception as e:
                print(f"Gemini Cloud (Diagram): Connection error on key #{idx}: {e}")
                continue

        return fallback
