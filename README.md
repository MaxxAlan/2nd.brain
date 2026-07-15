# 2nd.brain — Technical Reference

Local AI knowledge base. FastAPI + React + SQLite + LanceDB + Ollama.

Turns filesystem into searchable, reasoning memory.

---

## System Overview

```
┌─────────────────────────────────────────────────────────┐
│                    React Frontend (:2406)                │
│  Dashboard │ Chat │ Files │ Topics │ Decision │ Logs    │
└─────────────────────┬───────────────────────────────────┘
                      │ REST API
┌─────────────────────▼───────────────────────────────────┐
│                  FastAPI Backend (:8000)                 │
│                                                         │
│  ┌─────────────────────────────────────────────────┐   │
│  │           KnowledgeService (Orchestrator)        │   │
│  │  query() → search → enrich → reason → respond    │   │
│  │  ingest() → parse → index → extract → link       │   │
│  │  learn() → feedback → strengthen → update        │   │
│  │  reflect() → patterns → insights → propose       │   │
│  └─────────────────────────────────────────────────┘   │
│                                                         │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐  │
│  │ Hybrid   │ │ Neuron   │ │ Reasoning│ │ Concept  │  │
│  │ Search   │ │ Network  │ │ Engine   │ │ Extractor│  │
│  │ (G-RRF)  │ │ (Spread) │ │ (6h)     │ │ (LLM)    │  │
│  └──────────┘ └──────────┘ └──────────┘ └──────────┘  │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐  │
│  │ Synthesis│ │ User     │ │ Model    │ │ Watcher  │  │
│  │ (Multi)  │ │ Model    │ │ Router   │ │ (FS)     │  │
│  └──────────┘ └──────────┘ └──────────┘ └──────────┘  │
└─────────────────────┬───────────────────────────────────┘
                      │
        ┌─────────────┼─────────────┐
        │             │             │
   ┌────▼────┐  ┌─────▼─────┐  ┌───▼───┐
   │ SQLite  │  │ LanceDB   │  │Ollama │
   │ (WAL)   │  │ (vectors) │  │ /Gemini│
   └─────────┘  └───────────┘  └───────┘
```

---

## Data Layer

### SQLite (WAL mode, thread-local connections)

```sql
-- File metadata + FTS5
files (id, path, filename, extension, hash, size_bytes, last_modified, indexed_at, summary)
chunks (id, file_id, chunk_index, content, hash)
chunks_fts (chunk_id, content)  -- FTS5 virtual table

-- Knowledge Graph
nodes (id TEXT PK, type, label, parent_id, path, depth, weight, properties, created_at, updated_at)
edges (source, target, type, weight, activation, properties, created_at)  -- PK(source,target,type)

-- Semantic Memory
memories (id, type, key, value, timestamp, embedding)

-- Settings (key-value)
settings (key, value)
```

### LanceDB

Schema: `id TEXT, file_id INT, chunk_index INT, content TEXT, vector VECTOR[768]`

Embedding model: `nomic-embed-text` via Ollama.

---

## Core Algorithms

### G-RRF Search (Graph-Augmented Reciprocal Rank Fusion)

```
Query
 ├─ Entity Extraction: match query tokens against node labels
 ├─ Spread Activation: BFS from matched nodes, decay=0.6/hop, max_hops=4
 ├─ SQLite FTS5: keyword BM25 scores
 ├─ LanceDB: cosine similarity vectors
 └─ G-RRF Ranking: merge all scores → Top-K
```

FTS5 weight: 1.0, Vector weight: 1.2 (vector slightly favored).

### Spread Activation (NeuronNetwork)

```python
DECAY_FACTOR = 0.6     # 60% decay per hop
MIN_ACTIVATION = 0.05  # stop threshold
MAX_HOPS = 4           # BFS depth limit
TOP_K = 15             # return top activated nodes
```

BFS from seed nodes. Each hop: activation *= edge_weight * decay. Below MIN_ACTIVATION → stop.

### Edge Decay

Scheduled every 24h. Unreinforced edges: `weight *= 0.98`. Models forgetting.

### Feedback Loop

- Click result → `weight += 0.1` on related edges
- Skip result → `weight -= 0.05`
- Creates personalized ranking over time

---

## Indexing Pipeline

```
File → T1 (instant, no LLM) → T2 (fast, embed) → T3 (slow, extract concepts)
```

| Tier | Time | What | LLM |
|------|------|------|-----|
| T1 | <5ms | SHA-256 hash, metadata, language detect, deps | No |
| T2 | 100-500ms | Chunk (1000 chars, overlap 150) + embed | nomic-embed-text |
| T3 | 1.5-5s | Concept extraction, graph linking | llama3.2:3b |

Max embed chunks per file: 50. Skip chunks beyond that (FTS only).

Cooldown: 300s between re-indexes of same file.

### Concept Extraction (T3)

LLM extracts: concepts, relationships, tags → creates graph nodes/edges.

Cross-linking: new concepts linked to existing nodes if similarity > `SEMANTIC_LINK_THRESHOLD` (0.65).

---

## Model Routing

Regex-based intent classifier → route to best model:

| Intent | Priority | Model | Notes |
|--------|----------|-------|-------|
| coding | 85-95 | qwen2.5:1.5b | Local, fast |
| security | 100 | qwen2.5:1.5b | Never cloud |
| math/analysis | 75-80 | gemini-3.1-flash-lite | Complex reasoning |
| japanese | 70 | llama3.2:3b | Multilingual |
| synthesis | 95 | gemini-3.1-flash-lite | Multi-source |
| default | — | llama3.2:3b | General |

---

## Reasoning Engine

Runs every 6h (or manual trigger). Pipeline:

```
Observe → detect concept clusters from co-occurrence
Connect → find missing links between related files
Synthesize → LLM generates insights
Propose → save to Dashboard (user approves/dismisses)
```

Max 5 insights per cycle. Min cluster size: 3 concepts.

---

## API Reference

13 routers, ~45 endpoints. Full docs at `http://127.0.0.1:8000/docs`.

| Prefix | Key Endpoints |
|--------|---------------|
| `/api/files` | `GET /monitored`, `POST /monitored`, `DELETE /monitored`, `POST /scan`, `GET /list`, `POST /upload` |
| `/api/search` | `POST /` (G-RRF), `POST /qa` (full RAG) |
| `/api/chat` | `GET /sessions`, `POST /sessions`, `DELETE /sessions/{id}`, `POST /sessions/{id}/messages` |
| `/api/stats` | `GET /dashboard`, `GET /graph`, `GET /timeline`, `GET /ollama`, `GET /system-resources` |
| `/api/memory` | `GET /`, `POST /`, `DELETE /{id}`, `POST /backfill-embeddings` |
| `/api/indexing` | `POST /start`, `GET /status`, `POST /stop` |
| `/api/feedback` | `POST /search-click`, `POST /search-skip`, `GET /decay` |
| `/api/synthesize` | `POST /`, `GET /history` |
| `/api/insights` | `GET /`, `POST /run-cycle`, `POST /dismiss` |
| `/api/decision` | `POST /`, `POST /analyze-prompt` |
| /api/topics | GET / (tree), GET /flat, POST / (create), PUT /reorder, PUT /{id}, DELETE /{id}, GET /{id}/files, POST /{id}/files |
| `/api/opencode` | `POST /execute`, `POST /shell` |
| `/api/logs` | `GET /`, `GET /stats`, `DELETE /` |

---

## Configuration

`.env` or `Settings` class (`backend/app/config.py`):

```python
DATA_DIR = ~/.2ndbrain/data
SQLITE_PATH = DATA_DIR/db.sqlite
LANCE_DB_PATH = DATA_DIR/lancedb
OLLAMA_HOST = http://localhost:11434
OLLAMA_EMBED_MODEL = nomic-embed-text
OLLAMA_LLM_MODEL = llama3.2:3b
SEMANTIC_LINK_THRESHOLD = 0.65
SEMANTIC_LINK_MAX = 5
GEMINI_API_KEY = ""  # optional, for cloud fallback
```

Runtime settings stored in SQLite `settings` table (key-value).

---

## Directory Structure

```
2nd.brain/
├── backend/app/
│   ├── api/router.py           # Central router
│   ├── api/endpoints/          # 13 endpoint modules
│   ├── core/                   # Business logic
│   │   ├── indexer.py          # 3-tier indexing
│   │   ├── neuron_network.py   # Spread activation
│   │   ├── reasoning_engine.py # Autonomous thinking
│   │   ├── concept_extractor.py
│   │   ├── synthesis.py
│   │   ├── watcher.py          # FS watchdog
│   │   ├── parser.py           # Document parsing
│   │   ├── chunker.py
│   │   ├── video_processor.py  # FFmpeg + Whisper
│   │   └── conversation_memory.py
│   ├── services/
│   │   ├── knowledge_service.py # Central orchestrator
│   │   ├── search.py           # G-RRF hybrid search
│   │   ├── ollama_client.py    # LLM/embed client
│   │   ├── model_router.py     # Intent routing
│   │   └── user_model.py       # Profile evolution
│   └── db/
│       ├── connection.py       # Thread-local SQLite
│       ├── sqlite.py           # DB facade
│       ├── vector.py           # LanceDB wrapper
│       └── repos/              # Data access layer
├── frontend/src/
│   ├── App.tsx                 # Root, state management
│   └── components/             # 13 UI components
├── AI-start.vbs               # Silent launcher
├── set-up-AI.bat              # First-time setup
└── .bat scripts               # Restart, exit, index
```

---

## Development & Launch Orchestration

You can either run the services using manual commands or use the pre-built silent launcher script.

### ⚡ Orchestrated Launch (Recommended for Windows)

1. **First-time Setup**: Double-click `set-up-AI.bat` (or run in console: `.\set-up-AI.bat`). This checks environment prerequisites, builds the python virtual environments, installs node dependencies, and initializes directories.
2. **Start Services**: Double-click `AI-start.vbs`. This runs the backend (port 8000), frontend (port 2406), and Ollama (port 11434) concurrently and silently in the background, then opens the dashboard in your default browser.
3. **Stop Services**: Double-click `exit-AI.bat` to cleanly terminate all processes and free the ports.

---

### 🛠️ Manual Development

#### Backend

```bash
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

#### Frontend

```bash
cd frontend
npm install
npm run dev    # Vite dev server → :2406
```

### Prerequisites

- Windows OS (for `.vbs` and `.bat` orchestrators)
- Python 3.10+
- Node.js 18+
- Ollama (with models: llama3.2:3b, nomic-embed-text, qwen2.5:1.5b, moondream)
- FFmpeg (optional, for video processing fallback)

---

## Debugging

**Ollama slow:**
```powershell
Measure-Command { curl http://localhost:11434/api/tags }
```
>2s → CPU overloaded or model loading into VRAM.

**VS Code import errors:**
```json
{
  "python.defaultInterpreterPath": "${workspaceFolder}/backend/venv/Scripts/python.exe"
}
```
Reload window.

**Check logs:**
```python
import json
with open("data/logs/activity.jsonl") as f:
    for line in f:
        log = json.loads(line)
        if log["level"] == "error":
            print(f"[{log['time_str']}] {log['message']}")
```
