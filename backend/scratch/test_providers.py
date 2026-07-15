# -*- coding: utf-8 -*-
r"""
Diagnostic test script for Multi-Provider AI system.
Run this script to verify your credentials and network connections for each AI Provider.
Usage: backend\venv\Scripts\python.exe backend\scratch\test_providers.py
"""

import sys
import os
import asyncio
from pathlib import Path
from dotenv import load_dotenv

# Add backend directory to path
sys.path.append(str(Path(__file__).parent.parent.resolve()))

load_dotenv()

from app.db.sqlite import SQLiteDB
from app.services.llm_providers import get_provider

async def test_provider(provider_name: str, model_override: str, expected_key_setting: str):
    print(f"\n--- Testing Provider: {provider_name} ---")
    
    # Check if key is configured
    if expected_key_setting and provider_name != "ollama":
        val = SQLiteDB.get_setting(expected_key_setting, "").strip()
        if not val:
            env_map = {
                "gemini_api_key": "GEMINI_API_KEY",
                "openrouter_api_key": "OPENROUTER_API_KEY",
                "groq_api_key": "GROQ_API_KEY",
                "github_token": "GITHUB_TOKEN",
                "cerebras_api_key": "CEREBRAS_API_KEY",
                "cloudflare_token": "CLAUDE_FLARE_WORKER_AI_API_KEY"
            }
            env_var = env_map.get(expected_key_setting)
            if env_var:
                val = os.environ.get(env_var, "").strip()
        if not val:
            print(f"[SKIP] {provider_name} key ({expected_key_setting}) is empty. Set it in Settings or .env first.")
            return
            
    p = get_provider(provider_name)
    print(f"Calling generation on {provider_name} (model: {model_override or 'default'})...")
    
    try:
        start_time = asyncio.get_event_loop().time()
        res = await p.generate("Say 'Hello' in exactly one word.", "You are a concise assistant.", model_override)
        elapsed = asyncio.get_event_loop().time() - start_time
        
        if res:
            print(f"[OK] Response ({round(elapsed, 2)}s): {res}")
        else:
            print(f"[FAILED] Provider {provider_name} returned empty or None response.")
    except Exception as e:
        print(f"[ERROR] Exception occurred testing {provider_name}: {e}")

async def main():
    # Set SQLiteDB database path manually if environment is sandbox-based
    user_profile = os.environ.get("USERPROFILE") or os.environ.get("HOME")
    if user_profile:
        db_path = Path(user_profile) / ".2ndbrain" / "data" / "db.sqlite"
        print(f"Using database path: {db_path}")
        
    print("Testing active configuration from database settings...")
    active_p = SQLiteDB.get_setting("active_llm_provider", "ollama")
    active_m = SQLiteDB.get_setting("active_llm_model", "")
    print(f"Active provider is set to: {active_p} (model: {active_m or 'default'})")
    
    await test_provider("ollama", "", "ollama_llm_model")
    await test_provider("gemini", "gemini-2.5-flash-lite", "gemini_api_key")
    await test_provider("openrouter", "meta-llama/llama-3.1-8b-instruct:free", "openrouter_api_key")
    await test_provider("groq", "llama-3.3-70b-versatile", "groq_api_key")
    await test_provider("github", "gpt-4o-mini", "github_token")
    await test_provider("cerebras", "gemma-4-31b", "cerebras_api_key")
    await test_provider("cloudflare", "@cf/meta/llama-3.1-8b-instruct", "cloudflare_token")

if __name__ == "__main__":
    asyncio.run(main())
