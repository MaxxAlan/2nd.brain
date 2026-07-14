# 2nd.brain v2.0

Hệ thống "second brain" cục bộ — biến ổ cứng thành bộ nhớ AI. FastAPI + React + SQLite + LanceDB + Ollama.

---

## Khởi động

| Script | Dùng khi nào | Hiển thị CMD? | Cài dependencies? | Mở browser? |
|--------|-------------|----------------|-------------------|-------------|
| `AI-start.vbs` | **Hàng ngày** (⭐ cái này) | Ẩn | Không | Có |
| `set-up-AI.bat` | Lần đầu cài đặt / cần xem log | Có | Có (venv, npm, ollama) | Không |
| `restart-backend.bat` | Restart backend | Có | Có (pip MD5 check) | Không |
| `restart-frontend.bat` | Restart frontend | Có | Có (npm MD5 check) | Không |
| `exit-AI.bat` | Dừng tất cả services | Không | Không | Không |
| `index-all.bat` | Index lại toàn bộ files | Có | Không | Không |

### Lần đầu sử dụng

```batch
cd D:\2nd.brain
set-up-AI.bat
```

Script tự động:
1. Kiểm tra Python 3.10+ & Node.js 18+
2. Cài Ollama + 4 models: `llama3.2:3b`, `nomic-embed-text`, `qwen2.5:1.5b`, `moondream`
3. Tạo Python venv, cài dependencies
4. Cài Node.js packages
5. Khởi động Backend (:8000) + Frontend (:2406)
6. Monitor loop — tự restart nếu crash

### Khởi động hàng ngày

⭐ **Double-click `AI-start.vbs`** — silent, tự mở browser, không CMD.

### Cài FFmpeg (cho xử lý Video)

```batch
winget install Gyan.FFmpeg
ffmpeg -version
```

---

## Giao diện

### Sidebar (6 tabs)

| Tab | Chức năng |
|-----|-----------|
| **Dashboard** | Thống kê hệ thống, lỗi, **AI Insights** (tự tạo từ Reasoning Engine) |
| **Chat** | Trò chuyện RAG — multi-session, upload file, admin mode (opencode/shell) |
| **Files** | Quản lý thư mục giám sát, upload, indexing controls, progress bar |
| **Knowledge Graph** | Bản đồ tri thức force-directed graph |
| **Decision** | Thinking profile — paste prompt từ AI khác, phân tích cognitive profile |
| **Logs** | Timeline + System logs + Ollama model management + Hardware stats |

---

## Tính năng chính

### 1. G-RAG (Graph-Augmented RAG)

Search kết hợp 4 nguồn, xếp hạng bằng **G-RRF**:

```
User Query
    │
    ├── Entity Extraction → Identify concepts in query
    │
    ├── Spread Activation → Walk knowledge graph from seed nodes
    │
    ├── Hybrid Search
    │   ├── SQLite FTS5 (keyword/BM25)
    │   └── LanceDB (vector/cosine similarity)
    │
    └── G-RRF Ranking → Merge all scores → Top-K context → LLM
```

- **Spread Activation**: Seed graph nodes từ query → propagates qua edges với decay factor 0.6/hop → tìm context liên quan gián tiếp
- **Feedback Loop**: Click result → tăng weight edge, skip → giảm weight. Edge decay hàng ngày (factor 0.98) mô phỏng "quên"

### 2. Autonomous Reasoning Engine

Chạy ngầm mỗi 6 giờ (hoặc trigger thủ công):

```
Observe → Tìm concept clusters từ co-occurrence patterns
    │
Connect → Phát hiện missing links giữa files chưa liên kết
    │
Synthesize → LLM tạo trend/insight
    │
Propose → Hiển thị trên Dashboard, user Approve/Dismiss
```

### 3. User Model Evolution

AI tự học từ hành vi người dùng:
- Phân tích chat history → cập nhật learning style
- Theo dõi file clicks → hiểu interests
- Đọc decisions → understand decision patterns
- Lưu vào node `user:profile` trên Knowledge Graph

### 4. Thinking Profile Analysis

Paste prompt từ AI khác → AI phân tích cognitive profile → inject vào system prompt → personalized responses.

### 5. Intent-Based Model Routing

Regex-based router chọn model phù hợp:

| Intent | Model | Lý do |
|--------|-------|-------|
| Coding | `qwen2.5:1.5b` | Nhạy code, local |
| Security | Local only | Không gửi cloud |
| Complex reasoning | Gemini Cloud | Cần能力强 hơn |
| Japanese content | `llama3.2:3b` | multilingual |
| Synthesis | Gemini Cloud | Tổng hợp nhiều nguồn |

### 6. Chat Sessions & Memory

- Multi-session chat với persistence (SQLite)
- 10-turn conversation history buffer
- Auto-save QA history vào semantic memory
- Admin mode: chạy opencode prompt hoặc shell command trực tiếp từ chat

### 7. 3-Tier Indexing Pipeline

```
T1 (instant)     → Hash, metadata, language detect, dependency extract
T2 (fast)        → Chunk + embed qua nomic-embed-text (LanceDB)
T3 (selective)    → Concept extraction + graph linking (chỉ file quan trọng)
```

| Tier | Thời gian | LLM? | Chi tiết |
|------|-----------|------|---------|
| T1 | <5ms/file | Không | SHA-256 hash, regex/AST, language detect |
| T2 | 100-500ms/file | nomic-embed-text | Chunk 1000 chars, overlap 150, max 50 chunks |
| T3 | 1.5-5s/file | llama3.2:3b | Concept nodes, graph edges, cross-linking |

### 8. Image & Diagram Understanding

- **Moondream vision model**: OCR ảnh, phân tích diagrams
- **PyMuPDF + moondream**: Scanned PDF extraction
- **Diagram-to-Knowledge Graph**: Trích xuất entities từ diagrams → tạo nodes/edges

### 9. Video Processing (FFmpeg + Whisper)

```
Video → FFmpeg (audio WAV 16kHz) → Whisper (transcript) → AI Summary + Embedding
```

- Metadata: duration, resolution, transcript
- Tối đa 80GB, temp files tự xóa

### 10. Knowledge Graph

Nodes types: `project`, `file`, `concept`, `technology`, `tag`, `keyword`, `user:profile`, `insight`

Force-directed visualization — kéo, zoom, click để xem properties.

### 11. Edge Decay

Scheduled mỗi 24h — edges không được reinforce sẽ yếu dần (factor 0.98). Mô phỏng quá trình "quên tự nhiên".

### 12. Logs & Monitoring

Tab Logs包含 4 sub-views:
- **Timeline**: File history theo thời gian
- **Logs**: Real-time activity (info/warn/error/debug, filterable)
- **Ollama**: Model management, pull progress, status
- **Hardware**: CPU, RAM, Disk, GPU (nvidia-smi)

---

## Cấu hình

### API Key (Google Gemini)
1. Tab Dashboard hoặc Settings
2. Nhập `AIzaSy...` vào ô API key
3. Bật "Bypass local LLM" khi chat

### Model names
- **LLM**: `llama3.2:3b` (default), `qwen2.5:1.5b` (coding)
- **Embed**: `nomic-embed-text`
- **Vision**: `moondream`

### Ký ức (Memories)
- User preferences (style, info cá nhân)
- Error alerts (từ .log files)
- Decision logs (quyết định kỹ thuật)
- Thinking profiles (từ AI khác)

Quản lý tại Settings > Memory Management.

---

## Prerequisites

| Thành phần | Version | Cài đặt |
|------------|---------|---------|
| Python | 3.10+ | `winget install Python.Python.3.12` |
| Node.js | 18+ | `winget install OpenJS.NodeJS.LTS` |
| Ollama | Latest | `winget install Ollama.Ollama` |
| FFmpeg | Latest | `winget install Gyan.FFmpeg` |

---

## API Endpoints (~45 endpoints)

### `/api/files` — File Management
| Method | Path | Mô tả |
|--------|------|-------|
| GET | `/monitored` | Danh sách thư mục giám sát |
| POST | `/monitored` | Thêm thư mục |
| DELETE | `/monitored` | Xoá thư mục |
| POST | `/scan` | Trigger scan thủ công |
| GET | `/list` | Danh sách files đã index |
| GET | `/settings` | App settings |
| POST | `/settings` | Lưu settings |
| POST | `/upload` | Upload file + auto-index |

### `/api/search` — Search & QA
| Method | Path | Mô tả |
|--------|------|-------|
| POST | `/` | Hybrid search (G-RRF) |
| POST | `/qa` | RAG Q&A full pipeline |

### `/api/chat` — Chat Sessions
| Method | Path | Mô tả |
|--------|------|-------|
| GET | `/sessions` | List sessions |
| POST | `/sessions` | Create/update session |
| DELETE | `/sessions/{id}` | Delete session |
| GET | `/sessions/{id}/messages` | Messages trong session |
| POST | `/sessions/{id}/messages` | Gửi tin nhắn, nhận AI response |

### `/api/stats` — Dashboard & System
| Method | Path | Mô tả |
|--------|------|-------|
| GET | `/dashboard` | Dashboard stats |
| GET | `/graph` | Knowledge graph data |
| GET | `/timeline` | Files sorted by time |
| GET | `/ollama` | Ollama status + pull progress |
| POST | `/ollama/pull` | Download Ollama model |
| GET | `/system-resources` | CPU, RAM, Disk, GPU stats |
| POST | `/database/vacuum` | SQLite VACUUM |
| GET | `/database/size` | DB file sizes |

### `/api/memory` — Semantic Memory
| Method | Path | Mô tả |
|--------|------|-------|
| GET | `/` | List memories |
| POST | `/` | Save memory |
| POST | `/backfill-embeddings` | Tạo embeddings cho memories |
| DELETE | `/{id}` | Delete memory |

### `/api/decision` — Decision & Thinking
| Method | Path | Mô tả |
|--------|------|-------|
| POST | `/` | Log decision |
| POST | `/analyze-prompt` | Phân tích thinking profile |

### `/api/feedback` — Feedback Loop
| Method | Path | Mô tả |
|--------|------|-------|
| POST | `/search-click` | Tăng weight edge |
| POST | `/search-skip` | Giảm weight edge |
| GET | `/decay` | Global edge decay |
| GET | `/stats` | Feedback statistics |

### `/api/indexing` — Indexing Control
| Method | Path | Mô tả |
|--------|------|-------|
| POST | `/start` | Start indexing |
| GET | `/status` | Indexing progress |
| POST | `/stop` | Stop indexing |
| POST | `/summarize-all` | AI summarize tất cả files |
| POST | `/extract-concepts` | Batch concept extraction |

### `/api/synthesize` — Multi-source Synthesis
| Method | Path | Mô tả |
|--------|------|-------|
| POST | `/` | Synthesize từ nhiều nguồn |
| GET | `/history` | Recent synthesis notes |

### `/api/insights` — Autonomous Reasoning
| Method | Path | Mô tả |
|--------|------|-------|
| GET | `/` | Recent AI insights |
| POST | `/run-cycle` | Trigger reasoning cycle |
| POST | `/dismiss` | Dismiss insight |

### `/api/opencode` — Code Execution
| Method | Path | Mô tả |
|--------|------|-------|
| POST | `/execute` | Chạy `opencode run "<prompt>"` |
| POST | `/shell` | Execute shell command |

### `/api/logs` — Activity Logs
| Method | Path | Mô tả |
|--------|------|-------|
| GET | `/` | Logs (filterable) |
| GET | `/stats` | Log statistics |
| DELETE | `/` | Clear logs |

---

## Kiến trúc

```
Frontend (React:2406) ──REST──> Backend (FastAPI:8000)
                                    │
                           KnowledgeService (orchestrator)
                            ├── HybridSearch (G-RRF)
                            ├── NeuronNetwork (spread activation)
                            ├── ReasoningEngine (background, 6h)
                            ├── ConceptExtractor (LLM)
                            ├── Synthesis (multi-source LLM)
                            ├── UserModel (profile evolution)
                            └── ConversationMemory (10-turn buffer)
                                    │
                    ┌───────────────┼───────────────┐
                SQLite(WAL)    LanceDB(vectors)   Ollama/Gemini
                    │                                   │
            ┌───────┴───────┐                   ┌───────┴───────┐
         repos/           FTS5             llama3.2:3b    Gemini Cloud
     (file,graph,      (keyword)          qwen2.5:1.5b   (fallback)
      memory,settings)                  nomic-embed-text
                                        moondream (vision)
```

### Backend Modules

```
backend/app/
├── api/
│   ├── router.py          # Central router — mount all sub-routers
│   ├── files.py           # File management, upload, monitored paths
│   ├── search.py          # Hybrid search endpoint
│   ├── chat.py            # Chat sessions + messages
│   ├── stats.py           # Dashboard, graph, timeline, ollama, hardware
│   ├── memory.py          # Semantic memory CRUD
│   ├── decision.py        # Decision logging + thinking profile
│   ├── feedback.py        # Search feedback loop
│   ├── indexing.py         # Indexing control
│   ├── synthesize.py      # Multi-source synthesis
│   ├── insights.py        # Autonomous reasoning
│   ├── opencode.py        # Code execution
│   └── logs.py            # Activity logs
├── core/
│   ├── indexer.py          # 3-tier indexing pipeline
│   ├── watcher.py          # Directory watchdog (debounced, cooldown)
│   ├── neuron_network.py   # Spread activation algorithm
│   ├── concept_extractor.py # LLM concept extraction
│   ├── synthesis.py        # Multi-source LLM synthesis
│   ├── reasoning_engine.py # Autonomous background thinker (6h)
│   ├── knowledge_tree.py   # Hierarchical knowledge structure
│   ├── parser.py           # Document parser (MarkItDown + moondream OCR)
│   ├── chunker.py          # Text chunking
│   ├── fast_metadata.py    # Fast metadata extraction
│   ├── drive_discovery.py  # Auto-discover drives
│   ├── video_processor.py  # FFmpeg + Whisper
│   ├── logger.py           # JSONL activity logging
│   └── conversation_memory.py # 10-turn session buffer
├── services/
│   ├── knowledge_service.py # Central orchestrator — G-RAG pipeline
│   ├── search.py            # HybridSearch — G-RRF ranking
│   ├── ollama_client.py     # Ollama + Gemini client (783 lines)
│   ├── model_router.py      # Intent-based model routing
│   └── user_model.py        # User profile evolution
└── db/
    ├── connection.py        # Thread-local SQLite connection (WAL)
    ├── sqlite.py            # Facade pattern wrapper
    ├── vector.py            # LanceDB wrapper
    └── repos/
        ├── file_repo.py     # File metadata + FTS
        ├── graph_repo.py    # Nodes/Edges CRUD
        ├── memory_repo.py   # Memory CRUD + semantic search
        └── settings_repo.py # Key-value settings
```

### Data Sandbox

Dữ liệu lưu tại `%USERPROFILE%/.2ndbrain/data/`:

| Đường dẫn | Mô tả |
|-----------|-------|
| `db.sqlite` | SQLite database (WAL mode) |
| `lancedb/` | Vector embeddings store |
| `logs/activity.jsonl` | System logs |
| `uploads/` | Uploaded files |

---

## Công cụ tích hợp

| Tool | Mục đích |
|------|----------|
| **opencode** | AI coding agent — code, refactor, fix bug |
| **ponytail** | YAGNI code rules — chỉ viết code cần thiết |
| **caveman** | Tiết kiệm token — trả lời ngắn gọn |
| **Understand-Anything** | Knowledge graph từ codebase |

---

## Lệnh nhanh

```batch
# Khởi động silent
AI-start.vbs

# Setup lần đầu
set-up-AI.bat

# Index lại toàn bộ
index-all.bat

# Restart backend
restart-backend.bat

# Restart frontend
restart-frontend.bat

# Dừng tất cả
exit-AI.bat

# Kiểm tra backend
curl http://127.0.0.1:8000/

# API docs
http://127.0.0.1:8000/docs

# Indexing qua API
curl -X POST http://127.0.0.1:8000/api/indexing/start
curl http://127.0.0.1:8000/api/indexing/status
```

---

## Debugging

### Ollama phản hồi chậm?
```powershell
Measure-Command { curl http://localhost:11434/api/tags }
```
Quá 2s → CPU quá tải hoặc model đang tải vào VRAM.

### VS Code báo lỗi import đỏ?
Kiểm tra `.vscode/settings.json`:
```json
{
  "python.defaultInterpreterPath": "${workspaceFolder}/backend/venv/Scripts/python.exe",
  "python.analysis.venvPath": "${workspaceFolder}/backend",
  "python.analysis.extraPaths": ["${workspaceFolder}/backend"]
}
```
`Ctrl+Shift+P` → `Developer: Reload Window`

### Xem logs lỗi
```python
import json
with open("data/logs/activity.jsonl") as f:
    for line in f:
        log = json.loads(line)
        if log["level"] == "error":
            print(f"[{log['time_str']}] [{log['category']}] {log['message']}")
```

---

## Database Schema

### SQLite (WAL mode)

**`files`** — File metadata
```sql
CREATE TABLE files (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    path TEXT UNIQUE, filename TEXT, extension TEXT,
    hash TEXT, size_bytes INTEGER, last_modified REAL,
    indexed_at REAL, summary TEXT
);
```

**`chunks`** — Text chunks for embedding
```sql
CREATE TABLE chunks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    file_id INTEGER, chunk_index INTEGER, content TEXT, hash TEXT,
    FOREIGN KEY (file_id) REFERENCES files(id) ON DELETE CASCADE
);
```

**`chunks_fts`** — FTS5 virtual table for keyword search
```sql
CREATE VIRTUAL TABLE chunks_fts USING fts5(chunk_id, content);
```

**`nodes` & `edges`** — Knowledge Graph
```sql
CREATE TABLE nodes (
    id TEXT PRIMARY KEY, type TEXT NOT NULL, label TEXT NOT NULL,
    parent_id TEXT, path TEXT, depth INTEGER DEFAULT 0,
    weight REAL DEFAULT 1.0, properties TEXT,
    created_at REAL, updated_at REAL
);
CREATE TABLE edges (
    source TEXT, target TEXT, type TEXT NOT NULL,
    weight REAL DEFAULT 1.0, activation REAL DEFAULT 0.0,
    properties TEXT, created_at REAL,
    PRIMARY KEY (source, target, type)
);
```

**`memories`** — AI memories with vector embeddings
```sql
CREATE TABLE memories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    type TEXT NOT NULL, key TEXT NOT NULL, value TEXT NOT NULL,
    timestamp REAL NOT NULL, embedding TEXT
);
```

### LanceDB Vector Store

Schema: `id (TEXT)`, `file_id (INT)`, `chunk_index (INT)`, `content (TEXT)`, `vector (vector[768])`

Bảng spatial index trên filesystem — truy vấn O(1) không cần load toàn bộ vào RAM.
