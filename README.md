# 2nd.brain - Hướng dẫn Sử dụng

## Cách khởi động

Có 3 file, mỗi file phục vụ mục đích khác nhau:

| File | Khi nào dùng | CMD hiện ra? | Setup dependencies? | Mở browser? |
|------|---------------|--------------|---------------------|-------------|
| `start.vbs` | Khởi động hàng ngày (⭐ Dùng cái này) | ❌ Ẩn | ❌ Không | ✅ Có |
| `run.bat` | Lần đầu cài đặt hoặc cần xem log | ✅ Có | ✅ Có (venv, npm, ollama) | ❌ Không |
| `index-all.bat` | Index lại toàn bộ files | ✅ Có | ❌ Không | ❌ Không |

### Chi tiết

**`start.vbs`** - Khởi động silent hàng ngày (⭐ Dùng cái này)
- Kiểm tra backend đã chạy chưa → nếu rồi chỉ mở browser
- Nếu chưa → khởi động Ollama (nếu cần), Backend, Frontend
- CMD ẩn hoàn toàn, tự mở browser `http://localhost:2406`
- Nếu backend lỗi → hiện MsgBox báo lỗi

---

## Lần đầu sử dụng

```batch
cd D:\2nd.brain
run.bat
```

Script sẽ tự động:
1. Kiểm tra Python & Node.js
2. Cài đặt Ollama + models (llama3.2:3b, nomic-embed-text)
3. Tạo Python venv & cài dependencies
4. Cài Node.js packages
5. Khởi động Backend (port 8000) + Frontend (port 2406)

### Cài đặt FFmpeg (cho xử lý Video)

Video processing cần FFmpeg. Cài bằng 1 trong 2 cách:

```batch
# Cách 1: winget (Windows 10/11)
winget install Gyan.FFmpeg

# Cách 2: choco (Chocolatey)
choco install ffmpeg
```

Kiểm tra đã cài chưa:
```batch
ffmpeg -version
```

### Khởi động thường ngày

⭐ **Double-click `start.vbs`** - silent, tự mở browser, không CMD đen

Hoặc chạy `run.bat` nếu muốn xem log khởi động.

---

## Giao diện

### Sidebar (Thanh bên trái)
| Tab | Chức năng |
|-----|-----------|
| **Dashboard** | Tổng quan hệ thống: thống kê, lỗi, trạng thái AI |
| **AI Assistant** | Trò chuyện & hỏi đáp với Knowledge Base (RAG) |
| **Quản lý files** | Thêm/xoá thư mục giám sát, index files, tìm kiếm |
| **Knowledge Graph** | Bản đồ tri thức trực quan (force-directed graph) |
| **Timeline** | Lịch sử hoạt động file theo thời gian |
| **Nhật ký Quyết định** | Ghi nhận quá trình tư duy kỹ thuật |
| **Cấu hình** | API key, model names, quản lý ký ức |
| **Logs** | System logs real-time, theo dõi mọi hoạt động |

---

## Tính năng chính

### 1. Giám sát Files tự động

Hệ thống **tự động quét toàn bộ ổ đĩa** (C:\, D:\, ...) khi khởi động.

**Thêm thư mục thủ công:**
1. Tab "Quản lý files"
2. Nhập đường dẫn: `D:\projects\my-app`
3. Nhấn "Thêm thư mục"
4. Hệ thống tự động quét + index tất cả file

**Hỗ trợ định dạng:**
| Loại | Extensions | Xử lý |
|------|-----------|-------|
| Text | `.txt`, `.md`, `.json`, `.csv`, `.html`, `.xml`, `.yaml` | Đọc trực tiếp |
| Docs | `.pdf`, `.docx`, `.pptx`, `.xlsx` | MarkItDown |
| Code | `.py`, `.js`, `.ts`, `.go`, `.rs`, `.java`, `.cpp`, ... | AST + regex |
| LaTeX | `.tex`, `.sty`, `.cls`, `.bib` | Công thức → Unicode |
| Video | `.mp4`, `.avi`, `.mov`, `.mkv`, `.webm`, `.flv`, `.wmv`, `.m4v` | FFmpeg + Whisper |
| Log | `.log` | Tự động phát hiện lỗi |

### 2. Indexing Pipeline 3-Tier

Index files theo 3 tầng, tối ưu tốc độ + chi phí:

```
T1 (instant)     → Hash, metadata, language detect, dependency extract
T2 (fast)        → Chunk + embed qua nomic-embed-text
T3 (selective)    → AI summary — chỉ cho file quan trọng
```

**Tầng 1 — Metadata (instant, không dùng LLM):**
- File hash (SHA-256) — phát hiện thay đổi
- Language detection — tự động nhận diện ngôn ngữ lập trình
- Dependency extraction — trích xuất imports/dependencies
- Text preview — đọc 2000 ký tự đầu

**Tầng 2 — Embedding (nhanh, dùng nomic-embed-text):**
- Chunk text thành các đoạn 1000 ký tự
- Tạo vector embedding cho mỗi chunk
- Lưu vào LanceDB cho semantic search

**Tầng 3 — AI Summary (chỉ file quan trọng):**
- Chỉ chạy cho file匹配pattern: README, report, research, meeting, architecture, journal
- Tóm tắt, tags, keywords bằng LLM
- Code files → skip, chỉ generate summary từ filename

**Cách dùng:**

*Qua UI:*
1. Tab "Quản lý files"
2. Nhấn "Index All"
3. Theo dõi progress bar real-time

*Qua command line:*
```batch
index-all.bat
```

*Qua API:*
```batch
# Bắt đầu indexing
curl -X POST http://127.0.0.1:8000/api/indexing/start

# Xem tiến trình
curl http://127.0.0.1:8000/api/indexing/status

# Dừng
curl -X POST http://127.0.0.1:8000/api/indexing/stop
```

### 3. Xử lý Video (FFmpeg + Whisper)

Pipeline tự động khi phát hiện file video:

```
Video (.mp4, .avi, .mov, ...)
    │
    ▼
FFmpeg (trích audio → WAV 16kHz mono)
    │
    ▼
Whisper (transcript text)
    │
    ▼
AI Summary + Embedding
    │
    ▼
Second Brain (searchable)
```

**Metadata lưu trữ:**
- Duration (thời lượng)
- Resolution (độ phân giải)
- Transcript (phụ đề/bản dịch)

**Lưu ý:**
- File tối đa 80GB
- Whisper model "base" (~140MB, tải tự động lần đầu)
- Video không có speech → lưu metadata + "No speech detected"
- Temp audio files tự động xóa sau khi xử lý

### 4. Tìm kiếm Hybrid (FTS + Vector)

Kết hợp **tìm kiếm từ khoá** (SQLite FTS5) + **tìm kiếm ngữ nghĩa** (LanceDB vectors) với thuật toán **Reciprocal Rank Fusion (RRF)**.

**Cách dùng:**
1. Tab "Quản lý files" > nhập từ khoá
2. Hoặc hỏi trực tiếp trong tab Chat

### 5. AI Q&A (RAG)

Trò chuyện với dữ liệu cục bộ:
1. Tab "AI Assistant"
2. Nhập câu hỏi
3. AI tìm kiếm context từ files → generate câu trả lời

**Tùy chọn:**
- ☑️ Bypass local LLM → dùng Google Gemini Cloud (nhanh hơn, chính xác hơn)
- Nhấn "Ghi nhớ" trên câu trả lời AI để lưu vào ký ức

### 6. Knowledge Graph

Bản đồ trực quan mối quan hệ giữa:
- **Projects** (tím) - **Files** (xanh dương) - **Libraries** (cyan)
- **Classes** (xanh lá) - **Functions** (cam) - **Commits** (đỏ) - **Authors** (vàng)
- **Tags** (hồng) - **Keywords** (vàng nhạt)

- **Kéo** node để di chuyển
- **Scroll** để zoom in/out
- **Click** node để xem chi tiết properties

### 7. Nhật ký Quyết định (Decision Memory)

Ghi lại **quá trình tư duy** khi ra quyết định kỹ thuật:

| Field | Mô tả |
|-------|-------|
| Vấn đề | Bài toán cần giải quyết |
| Phương án | Các lựa chọn đã cân nhắc |
| Lý do | Vì sao chọn phương án cuối |
| Kết quả | Thực tế diễn ra thế nào |
| Reflection | Nếu làm lại sẽ đổi gì |

AI tự động đọc lại các quyết định này khi trả lời câu hỏi.

### 8. Logs & Hoạt động

Tab "Logs" hiển thị **mọi hoạt động** của hệ thống real-time:

- **Info** (xanh dương) - Hoạt động bình thường
- **Warn** (vàng) - Cảnh báo
- **Error** (đỏ) - Lỗi
- **Debug** (xám) - Chi tiết kỹ thuật

**Bộ lọc:**
- Level: Tất cả / INFO / WARN / ERROR / DEBUG
- Category: system, indexer, search, qa, watcher, git, drive_discovery...
- Auto-scroll: Tự động cuộn xuống khi có log mới

---

## Cấu hình

### API Key (Google Gemini)
1. Tab "Cấu hình"
2. Nhập `AIzaSy...` vào ô "Khoá Google Gemini API"
3. Nhấn "Lưu cài đặt"
4. Bật toggle "Bypass local LLM" khi chat

### Model names
- **LLM Model**: `llama3.2:3b` (mặc định)
- **Embed Model**: `nomic-embed-text` (mặc định)

### Ký ức (Memories)
AI lưu lại:
- **User preferences**: style trả lời, thông tin cá nhân
- **Error alerts**: Lỗi phát hiện từ .log files
- **Decision memories**: Quyết định kỹ thuật

Quản lý tại tab "Cấu hình" > "Ký ức & Phong cách học hỏi"

---

## Prerequisites

| Thành phần | Version | Mục đích | Cài đặt |
|------------|---------|----------|---------|
| Python | 3.10+ | Backend | `winget install Python.Python.3.12` |
| Node.js | 18+ | Frontend | `winget install OpenJS.NodeJS.LTS` |
| Ollama | Latest | Local LLM + Embedding | `winget install Ollama.Ollama` |
| FFmpeg | Latest | Video processing | `winget install Gyan.FFmpeg` |

---

## Công cụ tích hợp (AI Coding Tools)

| Tool | Mục đích | Cách dùng |
|------|----------|-----------|
| **opencode** | AI coding agent — code dự án, tạo file, refactor, fix bug | Yêu cầu AI: "tạo project X", "fix bug Y" |
| **ponytail** | Code tối giản YAGNI — chỉ viết code cần thiết | Tự động kích hoạt khi dùng opencode |
| **caveman** | Tiết kiệm token — trả lời ngắn gọn, súc tích | Tự động kích hoạt khi dùng opencode |
| **Understand-Anything** | Tạo knowledge graph từ codebase | Yêu cầu AI: "phân tích cấu trúc project" |

**Cách dùng:**
- Chat với AI và yêu cầu code → AI tự gọi opencode
- opencode dùng ponytail để code tối giản + caveman để tiết kiệm token
- Understand-Anything phân tích và visualise cấu trúc dự án

**Ví dụ:**
- "Tạo project React + FastAPI với auth" → opencode tự code
- "Phân tích codebase backend" → Understand-Anything tạo knowledge graph
- "Fix bug trong parser.py" → opencode tìm và fix

---

## Kiến trúc

```
start.vbs (daily) / run.bat (first time) / index-all.bat (re-index)
    │
    ├── Backend (FastAPI :8000)
    │   ├── SQLite (WAL mode) + FTS5
    │   │   ├── connection.py (Thread-local connection helper)
    │   │   ├── repos/ (Specialized repository modules: file, graph, memory, settings)
    │   │   └── sqlite.py (Facade pattern wrapper class)
    │   ├── LanceDB (vector embeddings)
    │   ├── Watchdog (file watcher real-time)
    │   ├── 3-Tier Indexing Pipeline
    │   │   ├── T1: fast_metadata.py (hash, lang, deps)
    │   │   ├── T2: indexer.py → nomic-embed-text
    │   │   └── T3: indexer.py → LLM summary (selective)
    │   ├── Video Processor
    │   │   ├── FFmpeg (audio extraction)
    │   │   └── Whisper (transcription)
    │   ├── Activity Logger → data/logs/activity.jsonl
    │   └── Drive Discovery (auto-scan all drives)
    │
    ├── Frontend (React + Vite :2406)
    │   └── 8 tabs: Dashboard (with AI Insights), Chat, Files, Graph, Timeline, Decision, Settings, Logs
    │
    └── AI Tools (opencode + plugins)
        ├── ponytail (YAGNI — code tối giản)
        ├── caveman (tiết kiệm token)
        └── Understand-Anything (knowledge graph từ code)
```

---

## Dữ liệu

| Đường dẫn | Mô tả |
|-----------|-------|
| `data/db.sqlite` | Database chính (files, chunks, graph, memories, settings) |
| `data/lancedb/` | Vector embeddings store |
| `data/logs/activity.jsonl` | System logs |
| `tools/` | AI coding tools (ponytail, caveman, Understand-Anything) |

---

## Lệnh nhanh

```batch
# Khởi động silent (không CMD, mở browser)
start.vbs

# Khởi động với log (lần đầu / debug)
run.bat

# Index lại toàn bộ files
index-all.bat

# Dừng tất cả services
taskkill /fi "WINDOWTITLE eq 2nd.brain*" /f

# Kiểm tra backend
curl http://127.0.0.1:8000/

# API docs
http://127.0.0.1:8000/docs

# Bắt đầu indexing qua API
curl -X POST http://127.0.0.1:8000/api/indexing/start

# Xem tiến trình indexing
curl http://127.0.0.1:8000/api/indexing/status
```

---

## TÀI LIỆU KỸ THUẬT & KIẾN TRÚC HỆ THỐNG AI (TECHNICAL SPECIFICATION)

Tài liệu này đặc tả chi tiết kiến trúc hệ thống, cấu trúc dữ liệu, thuật toán RAG và các cơ chế xử lý đồng thì của **2nd.brain v2.0**.

```
                           [ CLIENT BROWSER (Vite + React) ]
                                          │  ▲
                                          ▼  │ (REST API / CORS)
┌─────────────────────────────────[ BACKEND (FastAPI) ]──────────────────────────────────┐
│                                                                                        │
│   ┌───────────────────┐    ┌────────────────────┐    ┌─────────────────────────────┐   │
│   │ Watchdog Observer │───>│ 3-Tier Indexer     │───>│ Knowledge Graph Engine      │   │
│   │ (Debounced FS)    │    │ (Async Pipelines)  │    │ (Network Entity Relations)  │   │
│   └───────────────────┘    └────────────────────┘    └─────────────────────────────┘   │
│             │                        │                               │                 │
│             ▼                        ▼                               ▼                 │
│      ┌───────────────┐      ┌─────────────────┐             ┌─────────────────┐        │
│      │ Monitored     │      │ LanceDB         │             │ SQLite DB       │        │
│      │ Paths FileSys │      │ (Vector Store)  │             │ (WAL Mode, FTS) │        │
│      └───────────────┘      └─────────────────┘             └─────────────────┘        │
│                                      ▲                               ▲                 │
└──────────────────────────────────────┼───────────────────────────────┼─────────────────┘
                                       ▼                               ▼
                           ┌───────────────────────┐       ┌───────────────────────┐
                           │   OLLAMA LLM/EMBED    │       │   GEMINI CLOUD API    │
                           │   (Local Inference)   │       │   (Remote Fallback)   │
                           └───────────────────────┘       └───────────────────────┘
```

---

### 1. Kiến trúc Luồng Dữ liệu & Cơ sở Dữ liệu (Database Schema Spec)

Hệ thống sử dụng cơ chế lưu trữ kép (Dual-Storage Engine) kết hợp **SQLite** (Cơ sở dữ liệu quan hệ + FTS5) và **LanceDB** (Cơ sở dữ liệu Vector lưu trữ dạng tệp nhị phân cục bộ) để tối ưu hóa hiệu năng truy vấn thông tin phi cấu trúc.

Tầng Database Access được tách biệt thành các Repository Modules chuyên dụng:
* **`app/db/connection.py`**: Quản lý Thread-local connection SQLite (tránh lỗi circular imports).
* **`app/db/repos/file_repo.py`**: Quản lý metadata của files và chunks, thực hiện FTS Search.
* **`app/db/repos/graph_repo.py`**: Quản lý liên kết thực thể (Nodes/Edges) trên Knowledge Graph.
* **`app/db/repos/memory_repo.py`**: Quản lý memories (AI experiences, decisions, preferences).
* **`app/db/repos/settings_repo.py`**: Quản lý settings cấu hình và monitored paths.
* **`app/db/sqlite.py`**: Class Facade `SQLiteDB` bọc ngoài phục vụ các module cũ để đảm bảo backward compatibility.

#### A. Cấu trúc SQLite Schema (`data/db.sqlite`)


* **`settings`**: Lưu cấu hình hệ thống dạng Key-Value cặp.
  ```sql
  CREATE TABLE settings (
      key TEXT PRIMARY KEY,
      value TEXT
  );
  ```
* **`files`**: Siêu dữ liệu của tệp (Metadata) thu thập từ quét hệ thống.
  ```sql
  CREATE TABLE files (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      path TEXT UNIQUE,
      filename TEXT,
      extension TEXT,
      hash TEXT,
      size_bytes INTEGER,
      last_modified REAL,
      indexed_at REAL,
      summary TEXT
  );
  CREATE INDEX idx_files_path ON files (path);
  ```
* **`chunks`**: Các đoạn văn bản đã phân mảnh phục vụ đối chiếu ngữ nghĩa.
  ```sql
  CREATE TABLE chunks (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      file_id INTEGER,
      chunk_index INTEGER,
      content TEXT,
      hash TEXT,
      FOREIGN KEY (file_id) REFERENCES files (id) ON DELETE CASCADE
  );
  CREATE INDEX idx_chunks_file_id ON chunks (file_id);
  ```
* **`chunks_fts` (Virtual Table - FTS5)**: Bảng ảo hỗ trợ tìm kiếm toàn văn nhanh (Full-Text Search).
  ```sql
  CREATE VIRTUAL TABLE chunks_fts USING fts5(
      chunk_id,
      content
  );
  ```
* **`nodes` & `edges`**: Lưu trữ mạng lưới Knowledge Graph. `parent_id`, `path` và `depth` hỗ trợ cấu trúc dữ liệu dạng cây (Hierarchical Tree) và truy vấn cha-con nhanh chóng.
  ```sql
  CREATE TABLE nodes (
      id TEXT PRIMARY KEY,
      type TEXT NOT NULL,
      label TEXT NOT NULL,
      parent_id TEXT,
      path TEXT,
      depth INTEGER DEFAULT 0,
      weight REAL DEFAULT 1.0,
      properties TEXT,
      created_at REAL,
      updated_at REAL
  );
  CREATE TABLE edges (
      source TEXT,
      target TEXT,
      type TEXT NOT NULL,
      weight REAL DEFAULT 1.0,
      activation REAL DEFAULT 0.0,
      properties TEXT,
      created_at REAL,
      PRIMARY KEY (source, target, type)
  );
  ```
* **`memories`**: Lưu trữ ký ức ngắn hạn/dài hạn của tác nhân AI (User Preference, Alerts, Decision logs) dạng vector embedding JSON hóa.
  ```sql
  CREATE TABLE memories (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      type TEXT NOT NULL,
      key TEXT NOT NULL,
      value TEXT NOT NULL,
      timestamp REAL NOT NULL,
      embedding TEXT -- Lưu JSON representation của vector floats
  );
  ```

#### B. Cấu trúc LanceDB Vector Store (`data/lancedb`)
LanceDB quản lý một bảng duy nhất chứa các vector embeddings tương thích mô hình `nomic-embed-text` (chiều vector $D = 768$):
* **Schema**: `id (TEXT)`, `file_id (INT)`, `chunk_index (INT)`, `content (TEXT)`, `vector (vector[768])`.
* Bảng sử dụng bộ chỉ mục không gian (spatial index) được ánh xạ nhị phân trực tiếp trên hệ thống tệp giúp truy vấn $O(1)$ mà không cần tải toàn bộ dữ liệu vào RAM.

---

### 2. Pipeline Xử lý Tệp Phân cấp (3-Tier Indexing Pipeline Spec)

Để hạn chế tình trạng thắt nút cổ chai (bottleneck) khi xử lý đồng thời lượng lớn tệp tin, kiến trúc index của hệ thống phân chia làm 3 tầng tuần tự với các cơ chế cô lập tài nguyên:

#### Tầng 1 (Tier 1): Metadata Extraction (Tĩnh - Không LLM)
* **Thời gian xử lý**: $< 5\text{ms}$ / tệp.
* **Cơ chế hoạt động**:
  1. Đọc kích thước tệp và hash SHA-256. Kiểm tra chéo với bảng `files` trong SQLite. Nếu hash trùng khớp và tệp đã được index, bỏ qua toàn bộ các bước sau (Early Exit).
  2. Dựa vào đuôi mở rộng để xác định parser. Sử dụng bộ phân tích cú pháp tĩnh (Regex / AST Parser) để xác định ngôn ngữ lập trình, trích xuất cấu trúc mã nguồn (các hàm, lớp) và cây thư viện phụ thuộc (`dependencies`).
  3. Ghi thông tin metadata vào SQLite, tạo cấu trúc Node cây dự án (`project_id` -> `file_node_id` -> `code_nodes`).

#### Tầng 2 (Tier 2): Chunking & Vector Embedding (Local Inference)
* **Thời gian xử lý**: $100\text{ms} - 500\text{ms}$ / tệp (phụ thuộc độ dài).
* **Cơ chế hoạt động**:
  1. Phân đoạn tệp bằng thuật toán `RecursiveCharacterTextSplitter` với kích thước chunk $L = 1000$ ký tự, độ chồng lấp $Overlap = 150$ ký tự.
  2. Nhằm tránh lỗi tràn ngữ cảnh (context window limits) của Ollama, tệp tin được giới hạn tối đa `MAX_EMBED_CHUNKS = 50` chunks để sinh vector. Các chunk vượt quá giới hạn sẽ chỉ lưu trữ ở SQLite FTS5 (Tầng 1) cho truy vấn từ khóa tĩnh, không gửi đi sinh embedding.
  3. Chuẩn hóa chuỗi văn bản trước khi gửi qua API cục bộ `/api/embeddings` của Ollama sử dụng mô hình `nomic-embed-text`.
  4. Lưu đồng thời chunk văn bản vào SQLite `chunks` (và bảng ảo `chunks_fts`) và vector tương ứng vào LanceDB.

#### Tầng 3 (Tier 3): Selective Summarization (LLM Semantic Analysis)
* **Thời gian xử lý**: $1.5\text{s} - 5\text{s}$ / tệp.
* **Cơ chế hoạt động**:
  1. Lọc tệp dựa trên độ ưu tiên hữu dụng (`is_valuable`). Tầng 3 **chỉ kích hoạt** cho các tệp tài liệu văn bản thực sự quan trọng (Markdown, PDF, DOCX, TXT chứa các từ khóa như *readme, report, study, meeting, architecture...*). Các tệp mã nguồn thô sẽ tự động sinh tóm tắt tĩnh dạng tiêu chuẩn để tránh quá tải tài nguyên.
  2. Gửi 3000 ký tự đầu tiên của tệp đến LLM cục bộ (`llama3.2:3b`) hoặc Cloud API (Gemini Cloud - chỉ khi được bật thủ công trên khung chat) kèm một JSON Schema để bắt buộc mô hình trả về định dạng cấu trúc JSON chính xác:
     ```json
     {
       "summary": "Brief 1-2 sentence description",
       "tags": ["Technology/Topic tags"],
       "keywords": ["Core keyword tags"]
     }
     ```
  3. Phân tích kết quả JSON trả về, tạo các node đại diện `tag` và `keyword` tương ứng trên mạng lưới Knowledge Graph. Thực hiện thiết lập các liên kết chéo (`related_to`) giữa các tệp tin có cùng nhãn tag thông qua SQLite `edges`.

---

### 3. Thuật toán Tìm kiếm Lai & RAG (Hybrid Search & RAG Flow Spec)

Công cụ tìm kiếm sử dụng thuật toán **Hybrid Search** kết hợp giữa truy vấn dựa trên từ khóa (Lexical Search) và truy vấn dựa trên ý nghĩa (Vector Search). Kết quả của hai luồng được hợp nhất bằng giải pháp xếp hạng lại **RRF (Reciprocal Rank Fusion)**.

```
                          [ USER QUERY ]
                                │
        ┌───────────────────────┴───────────────────────┐
        ▼                                               ▼
 [ Vector Search (LanceDB) ]                     [ Lexical Search (SQLite FTS5) ]
 (Cosine Similarity)                             (Full-Text Index Match)
        │                                               │
  Xếp hạng danh sách L                             Xếp hạng danh sách F
        │                                               │
        └───────────────────────┬───────────────────────┘
                                ▼
                   [ Reciprocal Rank Fusion ]
                     Xếp hạng hợp nhất (RRF)
                                │
                                ▼
                       [ Top K Documents ]
                                │
                                ▼
                    [ Prompt Context Injector ]
                                │
                                ▼
                       [ LLM Generation ]
```

#### A. Tìm kiếm Vector (Dense Retrieval)
1. Câu truy vấn từ người dùng ($q$) được mã hóa thông qua mô hình embedding thành vector truy vấn $\vec{v}_q$.
2. Thực hiện tính độ tương đồng Cosine (Cosine Similarity) với các vector văn bản $\vec{v}_d$ trong LanceDB:
   $$\text{Similarity}(\vec{v}_q, \vec{v}_d) = \frac{\vec{v}_q \cdot \vec{v}_d}{\|\vec{v}_q\| \|\vec{v}_d\|}$$
3. Lọc và lấy ra danh sách $L$ tài liệu có điểm tương đồng cao nhất vượt qua ngưỡng tối thiểu ($\theta_{min} = 0.3$).

#### B. Tìm kiếm Từ khóa (Sparse Retrieval)
1. Câu truy vấn được chuẩn hóa ký tự lạ và đưa vào truy vấn so khớp từ khóa toàn văn bằng bảng ảo FTS5 của SQLite:
   ```sql
   SELECT chunk_id, rank FROM chunks_fts WHERE chunks_fts MATCH :query LIMIT 20;
   ```
2. Thu thập danh sách $F$ tài liệu dựa trên điểm xếp hạng trùng khớp từ khóa (BM25 ranking).

#### C. Xếp hạng lại bằng Reciprocal Rank Fusion (RRF)
Kết quả từ danh sách $L$ (Vector) và $F$ (Lexical) được hợp nhất và tính toán lại điểm số tổng hợp của từng tài liệu $d$ theo công thức:
$$RRF(d) = \sum_{m \in M} \frac{1}{k + r_m(d)}$$

Trong đó:
* $M$: Các phương thức tìm kiếm ($M = \{\text{Vector}, \text{Lexical}\}$).
* $r_m(d)$: Thứ hạng của tài liệu $d$ trong phương thức tìm kiếm $m$. Nếu tài liệu không xuất hiện trong danh sách kết quả của phương thức đó, $r_m(d) = \infty$.
* $k$: Hằng số làm mịn (Smoothing constant), mặc định hệ thống thiết lập $k = 60$ để giảm thiểu tác động nhiễu của các kết quả có thứ hạng quá thấp.

Tài liệu được sắp xếp theo điểm số $RRF(d)$ giảm dần, và lấy ra Top $K$ ($K = 5 - 10$) tài liệu có điểm số cao nhất làm ngữ cảnh (Context).

#### D. Prompt Injection & Trả lời
Ngữ cảnh được định dạng cấu trúc rõ ràng và nhúng trực tiếp vào System Prompt gửi lên LLM:
```text
=== CONTEXT DOCUMENTS ===
[Document 1: filename.md]
Content chunk...
[Document 2: script.py]
Content chunk...
=========================
User Question: [User Query]
```
Mô hình LLM sẽ tổng hợp câu trả lời dựa trên ngữ cảnh được cung cấp, loại bỏ hoàn toàn khả năng sinh lỗi suy diễn vô căn cứ.

---

### 4. Cơ chế Xử lý Đồng thì & Tính Bền vững (Concurrency & Robustness)

Do hệ thống hoạt động hoàn toàn cục bộ trên máy trạm của nhà phát triển, việc quản lý xung đột tài nguyên giữa các luồng ghi ngầm (background indexing) và các luồng đọc/ghi của người dùng (API requests) là vô cùng quan trọng:

#### A. Đồng thì Cơ sở Dữ liệu (SQLite WAL Mode)
* Mặc định SQLite khóa toàn bộ tệp tin khi có hoạt động ghi dữ liệu, gây lỗi `database is locked`.
* Để khắc phục, hệ thống kích hoạt chế độ **WAL (Write-Ahead Logging)** và chế độ xử lý đồng thì nâng cao trên kết nối:
  ```python
  conn.execute("PRAGMA journal_mode = WAL;")
  conn.execute("PRAGMA synchronous = NORMAL;")
  conn.execute("PRAGMA busy_timeout = 15000;")
  ```
* **WAL Mode** cho phép luồng đọc (Read transactions) truy cập dữ liệu trực tiếp trong khi luồng ghi (Write transaction) đang ghi dữ liệu vào tệp nhật ký `-wal` riêng biệt. Luồng đọc và ghi không khóa lẫn nhau.
* **`busy_timeout = 15000`**: Khi có xung đột luồng ghi đồng thời, tiến trình sau sẽ tự động chờ tối đa 15 giây để tiến trình trước hoàn tất thay vì báo lỗi khóa cơ sở dữ liệu ngay lập tức.

#### B. Watchdog Debouncer & Cooldown Loop
* Bộ giám sát thư mục (`DirectoryWatcher`) sử dụng thư viện `watchdog` chạy trên một luồng nền độc lập. Khi nhà phát triển đang viết mã, tệp tin được lưu liên tục làm kích hoạt hàng loạt sự kiện thay đổi (`on_modified`).
* Để tránh quá tải luồng index tệp, hệ thống triển khai cơ chế **Debounce (Trễ kích hoạt)**: Khi nhận sự kiện ghi tệp, hệ thống sẽ trì hoãn 2.0 giây. Nếu có sự kiện ghi tệp tiếp theo trong khoảng thời gian này, bộ đếm thời gian sẽ bị hủy và bắt đầu tính lại từ đầu. Quá trình index chỉ bắt đầu khi tệp tin thực sự ngừng thay đổi trong 2 giây.
* **Cooldown Mechanism**: Mỗi tệp tin sau khi được index sẽ được lưu mốc thời gian vào bộ nhớ tạm `_recently_indexed`. Tệp này sẽ đi vào trạng thái cooldown trong **5 phút (`_COOLDOWN_SECONDS = 300`)**; mọi sự kiện thay đổi đối với tệp này trong thời gian cooldown sẽ bị bỏ qua để tránh lặp lặp quét tệp vòng tròn (indexing loop).

#### C. Tự động Phục hồi dữ liệu lỗi (Error Auto-Recovery)
* Nếu quá trình sinh vector hoặc tóm tắt tệp tin bị lỗi đột ngột (ví dụ: mất kết nối Ollama giữa chừng), hệ thống sẽ kích hoạt hàm phục hồi lỗi:
  ```python
  # Logic khôi phục lỗi trong indexer.py
  if result.get("status") == "error":
      SQLiteDB.delete_file_by_path(posix_path) # Dọn sạch dữ liệu rác đã ghi dở
      result = await _index_file_3tier_inner(file_path) # Thực hiện thử lại lần cuối (Retry once)
  ```
* Cơ chế này giúp cô lập hoàn toàn các tệp tin lỗi và giữ tính toàn vẹn cho Vector Database.

---

### 5. Bộ Điều Phối & Vòng Lặp Suy Luận Tự Trị (Intelligence Spec)

#### A. KnowledgeService (Central Orchestrator)
Hệ thống sử dụng bộ điều phối trung tâm (`app/services/knowledge_service.py`) để kết hợp các luồng dữ liệu độc lập:
* **Query Flow**: Kết hợp FTS Search, Vector Search, Neuron Network (Spread Activation), cùng việc tìm kiếm ngữ nghĩa Memories và Decision Logs để cung cấp context tối ưu nhất cho LLM.
* **Concept Matching**: Fuzzy match các concept nodes trong câu hỏi của người dùng để bổ sung các file liên quan.
* **Feedback integration**: Khi người dùng click chọn tài liệu, hệ thống tự động tăng trọng số kết nối (`weight`) của tài liệu đó với các Concept nodes liên quan trên đồ thị.

#### B. Autonomous Reasoning Engine
Background Reasoning Loop (`app/core/reasoning_engine.py`) chạy ngầm tự động mỗi 6 giờ hoặc qua API:
1. **Observe**: Tìm kiếm các concept clusters dựa trên tần suất co-occurrences.
2. **Connect**: Phát hiện các files cùng thảo luận chủ đề nhưng chưa có liên kết trực tiếp để gợi ý "Missing links".
3. **Synthesize & Propose**: LLM tổng hợp các liên kết này và tạo ra các **AI Insights** lưu vào database (loại `insight`) hiển thị trực tiếp lên Dashboard để người dùng duyệt (Approve/Dismiss).

---

### 6. Hướng dẫn Khắc phục Sự cố dành cho Kỹ sư (Developer FAQ & Debugging)

#### Làm sao để biết Ollama có phản hồi chậm hay không?
Hãy kiểm tra thời gian thực thi bằng curl trực tiếp cổng nội bộ của Ollama:
```bash
# Đo thời gian phản hồi danh sách mô hình
Measure-Command { curl http://localhost:11434/api/tags }
```
Nếu thời gian phản hồi vượt quá 2 giây, Ollama có thể đang tải một mô hình LLM nặng vào VRAM hoặc CPU của bạn đang bị quá tải.

#### Làm sao để xem vết truy vấn SQL chi tiết?
Mọi hoạt động nghiệp vụ của hệ thống được ghi nhận cấu trúc dạng JSONL trong tệp nhật ký [activity.jsonl](file:///d:/2nd.brain/data/logs/activity.jsonl). Bạn có thể viết công cụ parse nhanh bằng Python để lọc vết lỗi:
```python
import json
with open("data/logs/activity.jsonl") as f:
    for line in f:
        log = json.loads(line)
        if log["level"] == "error":
            print(f"[{log['time_str']}] [{log['category']}] {log['message']}")
```

#### Tại sao VS Code vẫn báo lỗi Import đỏ chót dù Backend chạy tốt?
Do VS Code đang phân tích mã nguồn bằng trình thông dịch Python mặc định của hệ điều hành thay vì môi trường ảo của dự án. 
Hãy mở tệp cấu hình workspace [.vscode/settings.json](file:///d:/2nd.brain/.vscode/settings.json) và kiểm tra xem đã cấu hình chính xác các khóa sau chưa:
```json
{
  "python.defaultInterpreterPath": "${workspaceFolder}/backend/venv/Scripts/python.exe",
  "python.interpreterPath": "${workspaceFolder}/backend/venv/Scripts/python.exe",
  "python.analysis.venvPath": "${workspaceFolder}/backend",
  "python.analysis.venv": "venv",
  "python.analysis.extraPaths": [
    "${workspaceFolder}/backend"
  ]
}
```
Nhấn phím `Ctrl + Shift + P` -> chọn lệnh **`Developer: Reload Window`** để IDE áp dụng thiết lập linter mới. Cảnh báo lỗi import ảo sẽ biến mất lập tức.
