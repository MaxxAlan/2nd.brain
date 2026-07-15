import httpx
import json
import re
import os
from typing import Optional, List, Dict, Any
from dotenv import load_dotenv
from app.config import settings
from app.db.sqlite import SQLiteDB

load_dotenv()

class BaseLLMProvider:
    async def generate(self, prompt: str, system_prompt: str, model: str) -> Optional[str]:
        """Generate a response using the provider. Returns None on failure."""
        raise NotImplementedError()

class OllamaProvider(BaseLLMProvider):
    async def generate(self, prompt: str, system_prompt: str, model: str) -> Optional[str]:
        llm_model = model or SQLiteDB.get_setting("ollama_llm_model", "").strip() or settings.OLLAMA_LLM_MODEL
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
            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.post(url, json=payload)
                if response.status_code == 200:
                    data = response.json()
                    content = data.get("message", {}).get("content", "")
                    content = content.replace("\x00", "").replace("\ufffd", "").strip()
                    return content if content else None
                print(f"[OllamaProvider] Error status: {response.status_code}")
        except Exception as e:
            print(f"[OllamaProvider] Connection failed: {e}")
        return None

class GeminiProvider(BaseLLMProvider):
    def __init__(self):
        self.key_index = 0

    def _get_api_keys(self) -> List[str]:
        raw_keys = SQLiteDB.get_setting("gemini_api_keys", "").strip()
        raw_key = SQLiteDB.get_setting("gemini_api_key", "").strip()
        raw = raw_keys or raw_key or settings.GEMINI_API_KEY
        if not raw:
            return []
        return [k.strip() for k in raw.replace("\n", ",").split(",") if k.strip() and k.startswith("AIza")]

    async def generate(self, prompt: str, system_prompt: str, model: str) -> Optional[str]:
        keys = self._get_api_keys()
        if not keys:
            print("[GeminiProvider] No API keys configured.")
            return None

        gemini_model = model or "gemini-2.5-flash-lite"
        payload = {
            "contents": [{"role": "user", "parts": [{"text": f"{system_prompt}\n\nUser Question: {prompt}"}]}],
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 2048}
        }

        for attempt in range(len(keys)):
            idx = (self.key_index + attempt) % len(keys)
            key = keys[idx]
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{gemini_model}:generateContent?key={key}"
            try:
                async with httpx.AsyncClient(timeout=30.0) as client:
                    response = await client.post(url, json=payload)
                    if response.status_code == 200:
                        res_json = response.json()
                        candidates = res_json.get("candidates", [])
                        if candidates:
                            candidate = candidates[0]
                            if candidate.get("finishReason") == "SAFETY":
                                print(f"[GeminiProvider] Safety block on key #{idx}")
                                continue
                            parts = candidate.get("content", {}).get("parts", [])
                            if parts:
                                self.key_index = (idx + 1) % len(keys)
                                return parts[0].get("text", "").strip()
                        print(f"[GeminiProvider] Empty candidate response on key #{idx}")
                    elif response.status_code == 429:
                        print(f"[GeminiProvider] Quota exceeded on key #{idx}, rotating...")
                    else:
                        print(f"[GeminiProvider] HTTP {response.status_code} on key #{idx}")
            except Exception as e:
                print(f"[GeminiProvider] Request failed on key #{idx}: {e}")

        return None

class OpenRouterProvider(BaseLLMProvider):
    async def generate(self, prompt: str, system_prompt: str, model: str) -> Optional[str]:
        key = SQLiteDB.get_setting("openrouter_api_key", "").strip()
        if not key:
            print("[OpenRouterProvider] No API key configured.")
            return None

        router_model = model or "meta-llama/llama-3.1-8b-instruct:free"
        url = "https://openrouter.ai/api/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {key}",
            "HTTP-Referer": "https://github.com/MaxxAlan/2nd.brain",
            "X-Title": "2nd.brain",
            "Content-Type": "application/json"
        }
        payload = {
            "model": router_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.2
        }

        try:
            async with httpx.AsyncClient(timeout=45.0) as client:
                response = await client.post(url, json=payload, headers=headers)
                if response.status_code == 200:
                    data = response.json()
                    choices = data.get("choices", [])
                    if choices:
                        content = choices[0].get("message", {}).get("content", "").strip()
                        return content if content else None
                else:
                    print(f"[OpenRouterProvider] Error HTTP {response.status_code}: {response.text}")
        except Exception as e:
            print(f"[OpenRouterProvider] Request failed: {e}")
        return None

class GroqProvider(BaseLLMProvider):
    async def generate(self, prompt: str, system_prompt: str, model: str) -> Optional[str]:
        key = SQLiteDB.get_setting("groq_api_key", "").strip()
        if not key:
            print("[GroqProvider] No API key configured.")
            return None

        groq_model = model or "llama-3.3-70b-versatile"
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": groq_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.2
        }

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(url, json=payload, headers=headers)
                if response.status_code == 200:
                    data = response.json()
                    choices = data.get("choices", [])
                    if choices:
                        content = choices[0].get("message", {}).get("content", "").strip()
                        return content if content else None
                else:
                    print(f"[GroqProvider] Error HTTP {response.status_code}: {response.text}")
        except Exception as e:
            print(f"[GroqProvider] Request failed: {e}")
        return None

class GitHubModelsProvider(BaseLLMProvider):
    async def generate(self, prompt: str, system_prompt: str, model: str) -> Optional[str]:
        token = SQLiteDB.get_setting("github_token", "").strip()
        if not token:
            print("[GitHubModelsProvider] No GitHub Token configured.")
            return None

        github_model = model or "gpt-4o-mini"
        url = "https://models.inference.ai.azure.com/chat/completions"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": github_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.2
        }

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(url, json=payload, headers=headers)
                if response.status_code == 200:
                    data = response.json()
                    choices = data.get("choices", [])
                    if choices:
                        content = choices[0].get("message", {}).get("content", "").strip()
                        return content if content else None
                else:
                    print(f"[GitHubModelsProvider] Error HTTP {response.status_code}: {response.text}")
        except Exception as e:
            print(f"[GitHubModelsProvider] Request failed: {e}")
        return None

class CerebrasProvider(BaseLLMProvider):
    async def generate(self, prompt: str, system_prompt: str, model: str) -> Optional[str]:
        key = SQLiteDB.get_setting("cerebras_api_key", "").strip()
        if not key:
            key = os.environ.get("CEREBRAS_API_KEY", "").strip()
        if not key:
            print("[CerebrasProvider] No API key configured.")
            return None

        cerebras_model = model or "llama3.1-8b"
        if not model and "gemma" in cerebras_model:
            cerebras_model = "gemma-4-31b"

        url = "https://api.cerebras.ai/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": cerebras_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            "temperature": 1.0,
            "max_tokens": 8192
        }

        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(url, json=payload, headers=headers)
                if response.status_code == 200:
                    data = response.json()
                    choices = data.get("choices", [])
                    if choices:
                        content = choices[0].get("message", {}).get("content", "").strip()
                        return content if content else None
                else:
                    print(f"[CerebrasProvider] Error HTTP {response.status_code}: {response.text}")
        except Exception as e:
            print(f"[CerebrasProvider] Request failed: {e}")
        return None

class CloudflareProvider(BaseLLMProvider):
    def __init__(self):
        self.account_id = None

    async def _get_account_id(self, token: str) -> Optional[str]:
        if self.account_id:
            return self.account_id
        url = "https://api.cloudflare.com/client/v4/accounts"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(url, headers=headers)
                if response.status_code == 200:
                    data = response.json()
                    result = data.get("result", [])
                    if result:
                        self.account_id = result[0].get("id")
                        return self.account_id
                print(f"[CloudflareProvider] Failed to fetch accounts: {response.text}")
        except Exception as e:
            print(f"[CloudflareProvider] Error fetching accounts: {e}")
        return None

    async def generate(self, prompt: str, system_prompt: str, model: str) -> Optional[str]:
        token = SQLiteDB.get_setting("cloudflare_token", "").strip()
        if not token:
            token = os.environ.get("CLAUDE_FLARE_WORKER_AI_API_KEY", "").strip()
        if not token:
            print("[CloudflareProvider] No Cloudflare API token configured.")
            return None

        acc_id = SQLiteDB.get_setting("cloudflare_account_id", "").strip()
        if not acc_id:
            acc_id = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
            
        if not acc_id:
            acc_id = await self._get_account_id(token)
            
        if not acc_id:
            print("[CloudflareProvider] Could not retrieve Cloudflare Account ID. Please configure it in settings.")
            return None

        cf_model = model or "@cf/meta/llama-3.1-8b-instruct"
        url = f"https://api.cloudflare.com/client/v4/accounts/{acc_id}/ai/run/{cf_model}"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
        payload = {
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ]
        }

        try:
            async with httpx.AsyncClient(timeout=45.0) as client:
                response = await client.post(url, json=payload, headers=headers)
                if response.status_code == 200:
                    data = response.json()
                    result = data.get("result", {})
                    if result:
                        content = result.get("response", "").strip()
                        return content if content else None
                else:
                    print(f"[CloudflareProvider] Error HTTP {response.status_code}: {response.text}")
        except Exception as e:
            print(f"[CloudflareProvider] Request failed: {e}")
        return None

def get_provider(provider_name: str) -> BaseLLMProvider:
    """Factory to retrieve provider instance."""
    p_name = provider_name.lower().strip()
    if p_name == "gemini":
        return GeminiProvider()
    elif p_name == "openrouter":
        return OpenRouterProvider()
    elif p_name == "groq":
        return GroqProvider()
    elif p_name == "github":
        return GitHubModelsProvider()
    elif p_name == "cerebras":
        return CerebrasProvider()
    elif p_name == "cloudflare":
        return CloudflareProvider()
    else:
        return OllamaProvider()
