# -*- coding: utf-8 -*-
r"""
2nd.brain — Self-Evolution Engine v2.0
Runs overnight: scans codebase → analyzes architecture → generates actionable suggest.md
So detailed that even Gemini Flash Lite can copy-paste the diffs.

Usage:  backend\venv\Scripts\python.exe evolution.py
Output: suggest.md (in project root)
"""

import os
import sys
import json
import sqlite3
import time
import textwrap
from pathlib import Path
from typing import Dict, Any, List, Optional
from dotenv import load_dotenv

load_dotenv()

# ── Config ──────────────────────────────────────────────────────────────────

ROOT = Path(__file__).parent.resolve()
MAX_FILE_CHARS = 12000  # per file cap to stay within context windows

# Files to scan — ordered by architectural importance
SCAN_FILES = [
    # Core engine
    "backend/app/main.py",
    "backend/app/config.py",
    "backend/app/core/indexer.py",
    "backend/app/core/chunker.py",
    "backend/app/core/reasoning_engine.py",
    "backend/app/core/neuron_network.py",
    "backend/app/core/concept_extractor.py",
    "backend/app/core/synthesis.py",
    "backend/app/core/conversation_memory.py",
    "backend/app/core/watcher.py",
    "backend/app/core/parser.py",
    "backend/app/core/tier5_topics.py",
    "backend/app/core/knowledge_tree.py",
    "backend/app/core/fast_metadata.py",
    # Services
    "backend/app/services/llm_providers.py",
    "backend/app/services/ollama_client.py",
    "backend/app/services/knowledge_service.py",
    "backend/app/services/search.py",
    "backend/app/services/model_router.py",
    "backend/app/services/user_model.py",
    # DB layer
    "backend/app/db/sqlite.py",
    "backend/app/db/vector.py",
    "backend/app/db/connection.py",
    "backend/app/db/repos/file_repo.py",
    "backend/app/db/repos/graph_repo.py",
    "backend/app/db/repos/memory_repo.py",
    "backend/app/db/repos/settings_repo.py",
    # API endpoints
    "backend/app/api/router.py",
    "backend/app/api/endpoints/files.py",
    "backend/app/api/endpoints/search.py",
    "backend/app/api/endpoints/chat.py",
    "backend/app/api/endpoints/insights.py",
    "backend/app/api/endpoints/synthesis.py",
    "backend/app/api/endpoints/stats.py",
    "backend/app/api/endpoints/topics.py",
    "backend/app/api/endpoints/memory.py",
    "backend/app/api/endpoints/feedback.py",
    "backend/app/api/endpoints/decision.py",
    "backend/app/api/endpoints/indexing.py",
    "backend/app/api/endpoints/opencode.py",
    # Frontend
    "frontend/src/App.tsx",
    "frontend/src/types.ts",
    "frontend/src/components/ChatTab.tsx",
    "frontend/src/components/SettingsTab.tsx",
    "frontend/src/components/FilesTab.tsx",
    "frontend/src/components/GraphTab.tsx",
    "frontend/src/components/DashboardTab.tsx",
    "frontend/src/components/TopicsTab.tsx",
    "frontend/src/components/ThinkingTab.tsx",
    "frontend/src/components/Sidebar.tsx",
    # Docs
    "plan.md",
    "README.md",
    "working.md",
    "windows_context.md",
]


# ── Database Introspection ──────────────────────────────────────────────────

def get_db_path() -> Path:
    home = os.environ.get("USERPROFILE") or os.environ.get("HOME")
    if not home:
        raise RuntimeError("Cannot find user home directory")
    return Path(home) / ".2ndbrain" / "data" / "db.sqlite"


def load_db_stats(db_path: Path) -> Dict[str, Any]:
    """Pull table counts, schema info, and settings from SQLite."""
    stats: Dict[str, Any] = {}
    if not db_path.exists():
        stats["error"] = "Database not found"
        return stats

    try:
        conn = sqlite3.connect(str(db_path))
        conn.row_factory = sqlite3.Row

        # Table row counts
        for table in ("files", "chunks", "chunks_fts", "nodes", "edges", "memories", "settings"):
            try:
                row = conn.execute(f"SELECT COUNT(*) as cnt FROM {table}").fetchone()
                stats[f"count_{table}"] = row["cnt"]
            except Exception:
                stats[f"count_{table}"] = "N/A"

        # Settings snapshot
        settings = {}
        try:
            rows = conn.execute("SELECT key, value FROM settings").fetchall()
            for r in rows:
                v = r["value"]
                # Mask API keys
                if any(k in r["key"] for k in ("key", "token", "secret")) and len(v) > 8:
                    v = v[:4] + "****" + v[-4:]
                settings[r["key"]] = v
        except Exception:
            pass
        stats["settings"] = settings

        # Schema for key tables
        schema = {}
        for table in ("files", "chunks", "nodes", "edges", "memories"):
            try:
                cols = conn.execute(f"PRAGMA table_info({table})").fetchall()
                schema[table] = [c["name"] for c in cols]
            except Exception:
                pass
        stats["schema"] = schema

        # Sample node types
        try:
            types = conn.execute(
                "SELECT type, COUNT(*) as cnt FROM nodes GROUP BY type ORDER BY cnt DESC"
            ).fetchall()
            stats["node_types"] = {r["type"]: r["cnt"] for r in types}
        except Exception:
            pass

        # Sample edge types
        try:
            types = conn.execute(
                "SELECT type, COUNT(*) as cnt FROM edges GROUP BY type ORDER BY cnt DESC"
            ).fetchall()
            stats["edge_types"] = {r["type"]: r["cnt"] for r in types}
        except Exception:
            pass

        # Memory types
        try:
            types = conn.execute(
                "SELECT type, COUNT(*) as cnt FROM memories GROUP BY type ORDER BY cnt DESC"
            ).fetchall()
            stats["memory_types"] = {r["type"]: r["cnt"] for r in types}
        except Exception:
            pass

        conn.close()
    except Exception as e:
        stats["error"] = str(e)

    return stats


def load_settings(db_path: Path) -> Dict[str, str]:
    """Retrieve LLM settings from SQLite."""
    settings = {}
    if not db_path.exists():
        return settings
    try:
        conn = sqlite3.connect(str(db_path))
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
        for r in rows:
            settings[r["key"]] = r["value"]
        conn.close()
    except Exception as e:
        print(f"[ERROR] Failed reading settings: {e}")
    return settings


# ── Codebase Scanner ────────────────────────────────────────────────────────

def scan_codebase() -> List[Dict[str, str]]:
    """Read key source files for LLM analysis."""
    codebase = []
    for rel_path in SCAN_FILES:
        f_path = ROOT / rel_path
        if not f_path.exists():
            continue
        try:
            raw = f_path.read_text(encoding="utf-8", errors="ignore")
            # Truncate very large files
            if len(raw) > MAX_FILE_CHARS:
                raw = raw[:MAX_FILE_CHARS] + f"\n\n... [TRUNCATED at {MAX_FILE_CHARS} chars] ..."
            codebase.append({"path": rel_path, "content": raw, "size": len(raw)})
        except Exception as e:
            print(f"[SCAN] Skip {rel_path}: {e}")
    return codebase


# ── LLM Caller (sync, all providers) ────────────────────────────────────────

def call_llm(settings: Dict[str, str], prompt: str, system_prompt: str,
             temperature: float = 0.15, max_tokens: int = 12000) -> Optional[str]:
    """Call active LLM provider synchronously. Returns response text or None."""
    import requests

    provider = settings.get("active_llm_provider", "ollama").strip().lower()
    model = settings.get("active_llm_model", "").strip()

    def _post_json(url, payload, headers=None, timeout=180):
        r = requests.post(url, json=payload, headers=headers or {}, timeout=timeout)
        return r

    try:
        # ── Gemini ──
        if provider == "gemini":
            key = settings.get("gemini_api_keys", "").split(",")[0].strip() if settings.get("gemini_api_keys") else ""
            if not key:
                key = settings.get("gemini_api_key", "").strip()
            if not key:
                key = os.environ.get("GEMINI_API_KEY", "").strip()
            if not key:
                print("[LLM] Gemini: no key"); return None

            gemini_model = model or "gemini-2.5-flash-lite"
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{gemini_model}:generateContent?key={key}"
            payload = {
                "contents": [{"role": "user", "parts": [{"text": f"{system_prompt}\n\n{prompt}"}]}],
                "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens}
            }
            r = _post_json(url, payload, timeout=180)
            if r.status_code == 200:
                candidates = r.json().get("candidates", [])
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts", [])
                    if parts:
                        return parts[0].get("text", "")
            print(f"[LLM] Gemini HTTP {r.status_code}")

        # ── OpenRouter ──
        elif provider == "openrouter":
            key = settings.get("openrouter_api_key", "").strip() or os.environ.get("OPENROUTER_API_KEY", "").strip()
            if not key:
                print("[LLM] OpenRouter: no key"); return None
            openrouter_model = model or "meta-llama/llama-3.1-8b-instruct:free"
            headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json",
                       "HTTP-Referer": "https://github.com/MaxxAlan/2nd.brain", "X-Title": "2nd.brain"}
            payload = {"model": openrouter_model,
                       "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": prompt}],
                       "temperature": temperature, "max_tokens": max_tokens}
            r = _post_json("https://openrouter.ai/api/v1/chat/completions", payload, headers)
            if r.status_code == 200:
                return r.json().get("choices", [{}])[0].get("message", {}).get("content", "")
            print(f"[LLM] OpenRouter HTTP {r.status_code}: {r.text[:200]}")

        # ── Groq ──
        elif provider == "groq":
            key = settings.get("groq_api_key", "").strip() or os.environ.get("GROQ_API_KEY", "").strip()
            if not key:
                print("[LLM] Groq: no key"); return None
            groq_model = model or "llama-3.3-70b-versatile"
            headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
            payload = {"model": groq_model,
                       "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": prompt}],
                       "temperature": temperature, "max_tokens": max_tokens}
            r = _post_json("https://api.groq.com/openai/v1/chat/completions", payload, headers)
            if r.status_code == 200:
                return r.json().get("choices", [{}])[0].get("message", {}).get("content", "")
            print(f"[LLM] Groq HTTP {r.status_code}: {r.text[:200]}")

        # ── GitHub Models ──
        elif provider == "github":
            token = settings.get("github_token", "").strip() or os.environ.get("GITHUB_TOKEN", "").strip()
            if not token:
                print("[LLM] GitHub: no token"); return None
            gh_model = model or "gpt-4o-mini"
            headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
            payload = {"model": gh_model,
                       "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": prompt}],
                       "temperature": temperature, "max_tokens": max_tokens}
            r = _post_json("https://models.inference.ai.azure.com/chat/completions", payload, headers)
            if r.status_code == 200:
                return r.json().get("choices", [{}])[0].get("message", {}).get("content", "")
            print(f"[LLM] GitHub HTTP {r.status_code}: {r.text[:200]}")

        # ── Cerebras ──
        elif provider == "cerebras":
            key = settings.get("cerebras_api_key", "").strip() or os.environ.get("CEREBRAS_API_KEY", "").strip()
            if not key:
                print("[LLM] Cerebras: no key"); return None
            cb_model = model or "llama3.1-8b"
            headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
            payload = {"model": cb_model,
                       "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": prompt}],
                       "temperature": temperature, "max_tokens": max_tokens}
            r = _post_json("https://api.cerebras.ai/v1/chat/completions", payload, headers)
            if r.status_code == 200:
                return r.json().get("choices", [{}])[0].get("message", {}).get("content", "")
            print(f"[LLM] Cerebras HTTP {r.status_code}: {r.text[:200]}")

        # ── Cloudflare ──
        elif provider == "cloudflare":
            token = settings.get("cloudflare_token", "").strip() or os.environ.get("CLAUDE_FLARE_WORKER_AI_API_KEY", "").strip()
            if not token:
                print("[LLM] Cloudflare: no token"); return None
            acc_id = settings.get("cloudflare_account_id", "").strip() or os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
            if not acc_id:
                try:
                    ar = requests.get("https://api.cloudflare.com/client/v4/accounts",
                                      headers={"Authorization": f"Bearer {token}"}, timeout=10)
                    if ar.status_code == 200:
                        res = ar.json().get("result", [])
                        if res:
                            acc_id = res[0].get("id")
                except Exception:
                    pass
            if not acc_id:
                print("[LLM] Cloudflare: no account ID"); return None
            cf_model = model or "@cf/meta/llama-3.1-8b-instruct"
            url = f"https://api.cloudflare.com/client/v4/accounts/{acc_id}/ai/run/{cf_model}"
            headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
            payload = {"messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": prompt}]}
            r = _post_json(url, payload, headers)
            if r.status_code == 200:
                return r.json().get("result", {}).get("response", "").strip()
            print(f"[LLM] Cloudflare HTTP {r.status_code}: {r.text[:200]}")

        # ── Ollama (local fallback) ──
        else:
            ollama_model = model or settings.get("ollama_llm_model", "llama3.2:3b").strip()
            payload = {
                "model": ollama_model,
                "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": prompt}],
                "options": {"temperature": temperature, "num_ctx": 8192},
                "stream": False
            }
            r = _post_json("http://localhost:11434/api/chat", payload, timeout=600)
            if r.status_code == 200:
                return r.json().get("message", {}).get("content", "")
            print(f"[LLM] Ollama HTTP {r.status_code}")

    except Exception as e:
        print(f"[LLM] Provider '{provider}' error: {e}")

    return None


def call_llm_with_fallback(settings: Dict[str, str], prompt: str, system_prompt: str,
                           temperature: float = 0.15, max_tokens: int = 12000) -> Optional[str]:
    """Try active provider, then fallback through cheaper providers."""
    # Try active provider first
    result = call_llm(settings, prompt, system_prompt, temperature, max_tokens)
    if result:
        return result

    # Fallback chain: try other providers that have keys configured
    fallback_order = ["groq", "gemini", "openrouter", "github", "cerebras", "cloudflare", "ollama"]
    current = settings.get("active_llm_provider", "ollama").strip().lower()
    for fb in fallback_order:
        if fb == current:
            continue
        key_map = {
            "gemini": "gemini_api_key",
            "openrouter": "openrouter_api_key",
            "groq": "groq_api_key",
            "github": "github_token",
            "cerebras": "cerebras_api_key",
            "cloudflare": "cloudflare_token",
            "ollama": "__always__",
        }
        key_setting = key_map.get(fb, "")
        if key_setting == "__always__" or settings.get(key_setting, "").strip():
            print(f"[FALLBACK] Trying {fb}...")
            fb_settings = {**settings, "active_llm_provider": fb, "active_llm_model": ""}
            result = call_llm(fb_settings, prompt, system_prompt, temperature, max_tokens)
            if result:
                print(f"[FALLBACK] {fb} succeeded.")
                return result

    return None


# ── Evolution Phases ────────────────────────────────────────────────────────

SYSTEM_PROMPT_ARCHITECT = textwrap.dedent("""\
    You are an elite software architect specializing in AI systems.
    You are analyzing the FULL source code of '2nd.brain' — a local-first RAG + Knowledge Graph system.
    Your job: find every weakness, redundancy, missed opportunity, and produce UPGRADE RECIPES
    with EXACT file paths and line-by-line diffs so small/cheap AI models can apply them perfectly.
    No conversation. No fluff. Pure actionable diffs.
""")


def phase1_scan_context(codebase: List[Dict], db_stats: Dict) -> str:
    """Build the full codebase context string for the LLM."""
    parts = []

    # DB stats header
    parts.append("=" * 60)
    parts.append("DATABASE STATE & STATISTICS")
    parts.append("=" * 60)
    parts.append(json.dumps(db_stats, indent=2, ensure_ascii=False, default=str))
    parts.append("")

    # File contents
    for f in codebase:
        parts.append("=" * 60)
        parts.append(f"FILE: {f['path']} ({f['size']} chars)")
        parts.append("=" * 60)
        parts.append(f["content"])
        parts.append("")

    return "\n".join(parts)


def phase2_architecture_audit(context: str, db_stats: Dict, settings: Dict) -> Optional[str]:
    """Phase 2: Deep architectural analysis → produces the audit report."""
    print("\n[PHASE 2] Architectural audit — asking LLM to find weaknesses...")

    audit_prompt = textwrap.dedent(f"""\
        === FULL CODEBASE + DATABASE STATE ===
        {context}

        === YOUR TASK: ARCHITECTURAL AUDIT ===

        Analyze every file above. For EACH weakness you find, write it as:

        ## WEAKNESS: [Short Title]
        - **File**: `exact/file/path.py`
        - **Lines**: approx line numbers or function name
        - **Problem**: What's wrong (be specific: "unused import", "O(n²) scan", "dead code path")
        - **Impact**: Why it matters for performance, maintainability, or features
        - **Fix difficulty**: easy / medium / hard
        - **Cost tier**: Can this be fixed by [A] cheapest free AI (Flash Lite/8B), [B] mid-tier (Llama 70B), [C] needs senior dev?

        Categories to audit:
        1. **Dead code**: Unused imports, unreachable branches, commented-out blocks, features wired but never called
        2. **Over-engineering**: Abstractions with one implementation, factories for one product, configs for constants
        3. **Performance**: N+1 queries, missing DB indexes, redundant API calls, unnecessary embedding generations
        4. **Security**: Hardcoded secrets, missing input validation at trust boundaries, SQL injection vectors
        5. **Architecture gaps**: Missing error handling, no retry logic, no rate limiting, missing type hints
        6. **Feature gaps**: What's planned in plan.md but NOT implemented? What would make the biggest user impact?
        7. **Frontend**: Unused components, missing loading states, accessibility issues, broken responsive design

        Be ruthless. List EVERYTHING. This audit feeds into Phase 3 upgrade recipes.
    """)

    return call_llm_with_fallback(settings, audit_prompt, SYSTEM_PROMPT_ARCHITECT, temperature=0.1, max_tokens=8000)


def phase3_upgrade_recipes(context: str, audit: str, db_stats: Dict, settings: Dict) -> Optional[str]:
    """Phase 3: Generate concrete upgrade recipes with exact diffs."""
    print("\n[PHASE 3] Generating upgrade recipes with exact diffs...")

    recipes_prompt = textwrap.dedent(f"""\
        === FULL CODEBASE ===
        {context}

        === AUDIT FINDINGS ===
        {audit}

        === YOUR TASK: GENERATE 5 UPGRADE RECIPES ===

        For each upgrade, produce a COMPLETE, COPY-PASTABLE recipe. Each recipe MUST follow this EXACT format:

        ---
        ## RECIPE [N]: [Title]
        **Impact**: [What changes for the user]
        **Difficulty**: easy/medium/hard
        **AI tier**: [Which model can apply this: Flash Lite, Llama 70B, or needs senior dev]
        **Files touched**: list of files

        ### Step 1: [Description]
        **File**: `exact/path/to/file.py`
        **Action**: CREATE / MODIFY / DELETE

        ```diff
        --- a/exact/path/to/file.py
        +++ b/exact/path/to/file.py
        @@ -START,END +START,END @@
        - old code line
        + new code line
         unchanged line
        ```

        ### Step 2: [Next change]
        (same format)

        ---

        RECIPE CATEGORIES (pick the 5 most impactful):
        1. **Zero-cost performance boost**: Add SQLite indexes, cache frequent queries, batch API calls
        2. **Dead code removal**: Delete unused functions, simplify over-engineered abstractions
        3. **New killer feature**: Something users would love (e.g., export knowledge graph as markdown, batch re-index button, auto-tag new files)
        4. **Reliability hardening**: Add retry logic, timeout handling, graceful degradation
        5. **Developer experience**: Add type hints, simplify imports, reduce God modules

        CRITICAL RULES FOR DIFFS:
        - Show EXACT line numbers (or function names if line numbers unclear)
        - Every diff must be small enough to copy-paste into an edit tool
        - Include 3 lines of surrounding context in each diff hunk
        - If creating a NEW file, show the ENTIRE file content in a code block
        - If the fix is in a section you can't see line numbers for, describe the exact function and the exact change
        - Write diffs for the CHEAPEST AI model that can handle it — be explicit, no "consider adding..."
    """)

    return call_llm_with_fallback(settings, recipes_prompt, SYSTEM_PROMPT_ARCHITECT, temperature=0.1, max_tokens=12000)


def phase4_roadmap(audit: str, recipes: str, db_stats: Dict, settings: Dict) -> Optional[str]:
    """Phase 4: Generate prioritized execution roadmap."""
    print("\n[PHASE 4] Building execution roadmap...")

    roadmap_prompt = textwrap.dedent(f"""\
        === AUDIT FINDINGS ===
        {audit}

        === AVAILABLE UPGRADE RECIPES ===
        {recipes}

        === DATABASE STATE ===
        {json.dumps(db_stats, indent=2, ensure_ascii=False, default=str)}

        === YOUR TASK: EXECUTION ROADMAP ===

        Create a prioritized execution plan. Format:

        # 2nd.brain — Next Upgrade Batch

        ## Priority 1: Quick Wins (Can be done tonight with cheapest AI)
        List 3-5 small changes that any AI model (even Flash Lite) can apply in <5 minutes each.
        For each: file path, what to change, expected result.

        ## Priority 2: High-Impact Features (This week)
        List 2-3 medium changes that significantly improve the system.
        Include the recipe numbers from Phase 3.

        ## Priority 3: Architecture Improvements (Next sprint)
        List 1-2 larger refactors that improve long-term maintainability.

        ## Quick Reference: Provider Cost Matrix
        | Provider | Free Tier | Best For | Max Context |
        |----------|-----------|----------|-------------|
        | Gemini Flash Lite | Unlimited | Quick edits, small diffs | 1M tokens |
        | Groq Llama 3.3 70B | 14K RPM | Complex reasoning, architecture | 128K tokens |
        | OpenRouter :free | Varies | Model variety, fallback | Varies |
        | GitHub Models | 15K tokens/min | Code generation | 8K tokens |
        | Cerebras | Fast inference | Speed-critical tasks | 8K tokens |
        | Ollama Local | Unlimited | Privacy-sensitive, offline | Model-dependent |

        ## Applying Changes
        Instructions for feeding suggest.md to an AI:
        1. Open AI Flash / any cheap model
        2. Paste the specific RECIPE you want applied
        3. The AI will generate the exact code changes
        4. Apply changes, restart backend, test
    """)

    return call_llm_with_fallback(settings, roadmap_prompt, SYSTEM_PROMPT_ARCHITECT, temperature=0.15, max_tokens=6000)


# ── Main ────────────────────────────────────────────────────────────────────

def main():
    print("=" * 70)
    print("     2nd.brain — Self-Evolution Engine v2.0")
    print("     Runs overnight, produces suggest.md for cheap AI upgrade")
    print("=" * 70)

    # 1. Load settings
    db_path = get_db_path()
    print(f"\n[INIT] DB: {db_path}")
    db_settings = load_settings(db_path)
    provider = db_settings.get("active_llm_provider", "ollama").strip().lower()
    model = db_settings.get("active_llm_model", "default")
    print(f"[INIT] Provider: {provider} | Model: {model}")

    if provider == "ollama":
        print("\n" + "!" * 70)
        print(" WARNING: Using local Ollama for codebase analysis.")
        print(" Small models (3B) lack context capacity for ~50KB of source code.")
        print(" Recommend: Set a Cloud Provider (Gemini/Groq) in Settings tab")
        print(" with a free API key for best suggest.md results.")
        print("!" * 70 + "\n")
        time.sleep(3)

    # 2. Scan codebase
    print("[SCAN] Reading source files...")
    codebase = scan_codebase()
    total_chars = sum(f["size"] for f in codebase)
    print(f"[SCAN] Loaded {len(codebase)} files ({total_chars:,} chars / ~{total_chars // 4:,} tokens)")

    # 3. Load DB stats
    print("[DB] Introspecting database...")
    db_stats = load_db_stats(db_path)
    print(f"[DB] Files: {db_stats.get('count_files', '?')} | "
          f"Chunks: {db_stats.get('count_chunks', '?')} | "
          f"Nodes: {db_stats.get('count_nodes', '?')} | "
          f"Edges: {db_stats.get('count_edges', '?')} | "
          f"Memories: {db_stats.get('count_memories', '?')}")

    # 4. Build full context
    context = phase1_scan_context(codebase, db_stats)

    # 5. Phase 2: Architectural audit
    t2 = time.time()
    audit = phase2_architecture_audit(context, db_stats, db_settings)
    elapsed2 = time.time() - t2
    if not audit:
        print("[ERROR] Phase 2 audit failed. Check provider connection.")
        sys.exit(1)
    print(f"[PHASE 2] Done in {elapsed2:.1f}s — {len(audit):,} chars")

    # 6. Phase 3: Upgrade recipes
    t3 = time.time()
    recipes = phase3_upgrade_recipes(context, audit, db_stats, db_settings)
    elapsed3 = time.time() - t3
    if not recipes:
        print("[ERROR] Phase 3 recipe generation failed.")
        sys.exit(1)
    print(f"[PHASE 3] Done in {elapsed3:.1f}s — {len(recipes):,} chars")

    # 7. Phase 4: Roadmap
    t4 = time.time()
    roadmap = phase4_roadmap(audit, recipes, db_stats, db_settings)
    elapsed4 = time.time() - t4
    if not roadmap:
        print("[WARN] Phase 4 roadmap failed — will use audit + recipes only.")
        roadmap = "(Roadmap generation failed — use audit and recipes above)"

    # 8. Assemble final suggest.md
    total_time = elapsed2 + elapsed3 + elapsed4
    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")

    suggest_md = textwrap.dedent(f"""\
        # 2nd.brain — Self-Evolution Report
        **Generated**: {timestamp}
        **Provider**: {provider} ({model})
        **Analysis time**: {total_time:.1f}s
        **Codebase**: {len(codebase)} files, {total_chars:,} chars

        ---
        {audit}

        ---

        # UPGRADE RECIPES (Copy-Paste Ready)

        {recipes}

        ---

        # EXECUTION ROADMAP

        {roadmap}

        ---

        # HOW TO USE THIS FILE

        1. Pick a RECIPE above based on difficulty and your available AI model
        2. Open AI Flash, Groq, or any capable model
        3. Paste the recipe section and ask: "Apply these changes to my codebase"
        4. The AI will generate exact file edits
        5. Apply changes, restart backend (`restart-backend.bat`), test
        6. Repeat for next recipe

        **Provider Cost Reference**:
        - Flash Lite: Free unlimited — best for quick edits
        - Groq 70B: Free tier — best for complex architecture
        - Ollama: Free forever — best for privacy
    """)

    output_path = ROOT / "suggest.md"
    output_path.write_text(suggest_md, encoding="utf-8")
    print(f"\n{'=' * 70}")
    print(f"[DONE] suggest.md written to {output_path}")
    print(f"[DONE] Total time: {total_time:.1f}s | Provider: {provider}")
    print(f"[DONE] Read it in the morning and feed recipes to any cheap AI!")
    print(f"{'=' * 70}")


if __name__ == "__main__":
    main()
