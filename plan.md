# 2nd.brain — Kiểm toán Kiến trúc & Kế hoạch Tiến hóa

## Tổng quan Dự án

**2nd.brain** là hệ thống AI cá nhân local-first gồm FastAPI backend + React/Vite frontend. Mục tiêu: biến ổ cứng thành một bộ não thứ hai — tự quét file, tạo Knowledge Graph, tìm kiếm ngữ nghĩa và trò chuyện RAG.

---

## I. KIỂM TOÁN HIỆN TRẠNG — "Tại sao mọi thứ không ăn khớp"

Sau khi đọc toàn bộ 30+ file source code, tôi thấy dự án đang mắc **4 vấn đề cốt lõi** khiến nó cảm giác "ghép từng mảnh":

### 🔴 Vấn đề 1: "God Module" — Mọi thứ đổ về 2 file

| File                                                                             | Dòng code | Trách nhiệm thực tế                                                                                                          |
| -------------------------------------------------------------------------------- | --------- | ---------------------------------------------------------------------------------------------------------------------------- |
| [sqlite.py](file:///d:/2nd.brain/backend/app/db/sqlite.py)                       | 623 dòng  | File CRUD + Chunk CRUD + Graph CRUD + Memory CRUD + Settings CRUD + FTS search + Semantic memory search + Embedding backfill |
| [search.py (endpoint)](file:///d:/2nd.brain/backend/app/api/endpoints/search.py) | 315 dòng  | Search + QA + Memory CRUD + Decision logging + Thinking profile                                                              |

> **Hậu quả**: Muốn sửa 1 chỗ → phải hiểu toàn bộ 600 dòng. Các "features" ghép vào nhau bằng cách thêm method mới vào class SQLiteDB hoặc thêm endpoint mới vào file search.py, không có ranh giới rõ ràng.

### 🔴 Vấn đề 2: Thiếu "Abstraction Layer" — Các tầng xuyên nhau

```mermaid
graph TD
    subgraph "Hiện tại: Spaghetti"
        API["API Endpoints"] -->|import trực tiếp| SQLite["SQLiteDB"]
        API -->|import trực tiếp| Vector["VectorDB"]
        API -->|import trực tiếp| LLM["LLMService"]
        Indexer["indexer.py"] -->|import trực tiếp| SQLite
        Indexer -->|import trực tiếp| Vector
        Indexer -->|import trực tiếp| LLM
        Search["HybridSearch"] -->|import trực tiếp| SQLite
        Search -->|import trực tiếp| Vector
        Search -->|import trực tiếp| LLM
        Search -->|import trực tiếp| Neuron["NeuronNetwork"]
        Synthesis["synthesis.py"] -->|import trực tiếp| Search
        Synthesis -->|import trực tiếp| LLM
        Synthesis -->|import trực tiếp| SQLite
        Concept["concept_extractor"] -->|import trực tiếp| SQLite
        Concept -->|import trực tiếp| LLM
    end
```

Mỗi module đều import thẳng `SQLiteDB`, `VectorDB`, `LLMService`. Không có tầng trung gian nào. Nếu đổi từ SQLite sang PostgreSQL → phải sửa 10+ file.

### 🔴 Vấn đề 3: Features rời rạc, không có "nhạc trưởng"

Các features được xây riêng rẽ qua nhiều phase, mỗi feature tự xử lý logic riêng:

| Feature                | Tự xử lý                            | Kết nối với hệ thống                                                 |
| ---------------------- | ----------------------------------- | -------------------------------------------------------------------- |
| Semantic Cross-linking | `auto_link_similar()` trong indexer | ✅ Tạo edges, nhưng chỉ chạy khi index                               |
| Feedback Loop          | `POST /api/feedback/*`              | ⚠️ Có API nhưng frontend gọi ở đâu?                                  |
| Concept Extraction     | `extract_and_save_concepts()`       | ⚠️ Chạy trong indexer nhưng concepts không tham gia search ranking   |
| Synthesis              | `POST /api/synthesize`              | ⚠️ Hoàn toàn tách biệt, không liên kết với chat flow                 |
| Temporal Memory        | Scoring trong `search.py`           | ✅ Đã tích hợp vào G-RRF                                             |
| Model Router           | `classify_prompt()`                 | ⚠️ Route model nhưng không route tool — coding intent vẫn đi vào RAG |
| Decision Memory        | Endpoint trong search.py            | ⚠️ Lưu nhưng không được AI recall khi relevant                       |
| Thinking Profile       | Memory type `thinking_profile`      | ✅ Inject vào system prompt                                          |

> **Hậu quả**: Mỗi feature hoạt động đúng khi test riêng, nhưng khi dùng thực tế, chúng không hỗ trợ lẫn nhau. Concepts không boost search. Synthesis không học từ feedback. Decision memories không được recall bởi concept extraction.

### 🔴 Vấn đề 4: Frontend là "control panel", không phải "brain interface"

Frontend hiện tại có 8 tabs hoàn toàn tách biệt:

```
Dashboard | Chat | Files | Graph | Timeline | Decision | Settings | Logs
    ↓         ↓      ↓       ↓        ↓          ↓          ↓        ↓
  (read)    (RAG)  (CRUD)  (viz)    (read)     (write)    (config)  (read)
```

Mỗi tab là 1 trang đọc/ghi riêng, không tab nào biết tab khác đang làm gì. User phải tự nhảy giữa các tab để ghép thông tin.

---

## II. BẢN ĐỒ KIẾN TRÚC HIỆN TẠI

```
┌───────────────────────────────────────────────────────────────────────┐
│                        FRONTEND (React + Vite)                        │
│  8 tabs độc lập, gọi API riêng, không chia sẻ state giữa các tab     │
└──────────────────────────────┬────────────────────────────────────────┘
                               │ REST API
┌──────────────────────────────▼────────────────────────────────────────┐
│                      BACKEND (FastAPI :8000)                          │
│                                                                       │
│  ┌─────────────┐  ┌──────────────┐  ┌─────────────┐  ┌────────────┐ │
│  │ API Layer   │  │ Core Layer   │  │ Service Layer│  │ DB Layer   │ │
│  │             │  │              │  │              │  │            │ │
│  │ search.py   │  │ indexer.py   │  │ search.py    │  │ sqlite.py  │ │
│  │ (315 LOC)   │  │ (497 LOC)    │  │ (209 LOC)    │  │ (623 LOC)  │ │
│  │ files.py    │  │ watcher.py   │  │ ollama.py    │  │ vector.py  │ │
│  │ feedback.py │  │ parser.py    │  │ model_router │  │ (141 LOC)  │ │
│  │ synthesis.py│  │ neuron.py    │  │              │  │            │ │
│  │ indexing.py │  │ concept.py   │  │              │  │            │ │
│  │ stats.py    │  │ synthesis.py │  │              │  │            │ │
│  └─────────────┘  └──────────────┘  └──────────────┘  └────────────┘ │
│                                                                       │
│  ⚠️ Mỗi module import trực tiếp mọi thứ — không có interface/contract │
└───────────────────────────────────────────────────────────────────────┘
                               │
        ┌──────────────────────┼──────────────────────┐
        ▼                      ▼                      ▼
  ┌───────────┐         ┌───────────┐         ┌───────────┐
  │  SQLite   │         │  LanceDB  │         │  Ollama   │
  │  (WAL)    │         │  (Vector) │         │  (Local)  │
  └───────────┘         └───────────┘         └───────────┘
```

---

## III. KẾ HOẠCH TIẾN HÓA — "Bước tiếp theo"

> [!IMPORTANT]
> Mục tiêu không phải viết lại từ đầu. Mục tiêu là **tái cấu trúc (refactor) để các mảnh ghép ăn khớp**, rồi thêm **1 tầng mới**: **Autonomous Reasoning Loop** — AI không chỉ trả lời câu hỏi, mà tự suy nghĩ, tự kết nối, tự đề xuất.

### Tầm nhìn: Từ "Tool" → "Thinking Partner"

```
┌───────────────────────────────────────────────────────────────────┐
│  HIỆN TẠI (v2.0)                    TƯƠNG LAI (v3.0)             │
│                                                                   │
│  User hỏi → AI tìm → AI trả lời    User hỏi → AI suy luận      │
│                                           ↕                      │
│  Mỗi feature tự chạy riêng          AI tự kết nối knowledge      │
│                                           ↕                      │
│  Graph chỉ để vẽ đẹp                AI tự đề xuất insight        │
│                                           ↕                      │
│  Memories là flat list               AI tự tiến hóa qua thời gian│
└───────────────────────────────────────────────────────────────────┘
```

---

### Phase 0: Refactor — Làm sạch nền móng (Tuần 1-2)

> **Status: DONE** (SQLite split, connection setup, circular import breaks, and initial service orchestration are fully completed).

#### 0A. Tách God Modules

##### [MODIFY] [sqlite.py](file:///d:/2nd.brain/backend/app/db/sqlite.py) (✅ DONE)

- Tách thành 4 repository modules:
  - `db/repos/file_repo.py` — File CRUD + query (✅ DONE)
  - `db/repos/graph_repo.py` — Nodes/Edges CRUD + queries (✅ DONE)
  - `db/repos/memory_repo.py` — Memory CRUD + semantic search (✅ DONE)
  - `db/repos/settings_repo.py` — Settings key-value store (✅ DONE)
- Tách `get_db_connection` ra `db/connection.py` để tránh circular imports (✅ DONE)
- `sqlite.py` chỉ còn facade delegating tới repos để đảm bảo tương thích ngược (✅ DONE)

##### [MODIFY] [search.py (endpoint)](file:///d:/2nd.brain/backend/app/api/endpoints/search.py) (⚠️ IN PROGRESS)

- Tách thành:
  - `endpoints/search.py` — Chỉ search + QA (2 endpoints)
  - `endpoints/memory.py` — Memory CRUD endpoints
  - `endpoints/decision.py` — Decision logging + thinking profile endpoints

#### 0B. Tạo Service Interface Layer

##### [NEW] `backend/app/services/knowledge_service.py` (✅ DONE)

- **Orchestrator trung tâm** — kết nối tất cả features:
  - `query()` → gọi HybridSearch + NeuronNetwork + MemorySearch + ConceptSearch (✅ DONE)
  - `learn_from_click()` & `learn_from_skip()` → tự động cập nhật feedback & weight của nodes và edges (✅ DONE)
- Tất cả API endpoints được quy hoạch để giao tiếp qua KnowledgeService thay vì gọi trực tiếp DB/LLM.

#### 0C. Kết nối các features đang rời rạc

| Kết nối thiếu                  | Cách fix                                         | Status         |
| ------------------------------ | ------------------------------------------------ | -------------- |
| Concepts không tham gia search | Thêm concept matching vào G-RRF                  | ✅ DONE        |
| Feedback không đóng góp weight | Click result → update discusses edges            | ✅ DONE        |
| Synthesis không liên kết chat  | Tự đề xuất synthesis khi query phức tạp          | ⚠️ IN PROGRESS |
| Decision Memory không recall   | Add decision memories vào semantic memory search | ✅ DONE        |

---

### Phase 1: Autonomous Reasoning Loop — "AI tự nghĩ" (Tuần 3-4)

> **Status: IN PROGRESS** (Core logic reasoning loop, insights endpoint và lifespan scheduled task đã xong. Cần tích hợp giao diện frontend).

#### 1A. Background Reasoning Engine

##### [NEW] `backend/app/core/reasoning_engine.py` (✅ DONE)

- Bộ lập lịch chạy ngầm tự động mỗi 6 giờ và API manual trigger `/api/insights/run-cycle` đã được triển khai hoàn tất.
- Thực hiện đầy đủ vòng lặp suy luận: Observe (tìm concept clusters, missing links, growth stats) → Connect → Synthesize → Propose (lưu insight dạng memory loại `insight`).

#### 1B. Proactive Dashboard (⚠️ IN PROGRESS)

- Đang tiến hành tạo giao diện Dashboard và Insights Panel để hiển thị các insights thu được từ ReasoningEngine và cho phép người dùng kích hoạt/loại bỏ (Approve/Dismiss) trực tiếp từ UI.

---

### Phase 2: Contextual Memory — "AI nhớ bạn" (Tuần 5-6)

#### 2A. Conversation Memory Chain

##### [NEW] `backend/app/core/conversation_memory.py`

Hiện tại mỗi câu hỏi Chat là stateless (không nhớ câu trước). Thêm:

- **Short-term**: Buffer 10 câu hỏi gần nhất trong session
- **Long-term**: Sau session, extract key decisions/preferences → lưu vào memories
- **Episodic**: "Tuần trước bạn hỏi về X, hôm nay bạn hỏi tiếp → tôi biết bạn đang deep-dive"

#### 2B. User Model Evolution

##### [NEW] `backend/app/core/user_model.py`

AI xây dựng model về user qua thời gian:

```python
class UserModel:
    """Evolving model of the user's knowledge, interests, and style."""

    knowledge_map: Dict[str, float]   # topic → proficiency (0-1)
    interests_trend: List[TopicTrend] # what topics are hot this week
    learning_style: LearningStyle     # visual? text? code-first?
    decision_patterns: List[Pattern]  # user thường decide thế nào
```

---

### Phase 3: Multi-modal Intelligence (Tuần 7+)

> Mở rộng input: không chỉ text/code, mà còn **hình ảnh, diagram, handwriting**.

#### 3A. Image Understanding Pipeline

- Khi index hình ảnh → moondream mô tả nội dung → embed description
- Search có thể tìm hình ảnh bằng text query

#### 3B. Diagram-to-Knowledge

- Khi index diagram/flowchart → extract entities + relationships → thêm vào Graph
- Hỗ trợ whiteboard photos, architecture diagrams

---

## IV. ROADMAP TỔNG THỂ

```
        Tuần 1-2                 Tuần 3-4                 Tuần 5-6               Tuần 7+
    ┌──────────────┐        ┌──────────────┐        ┌──────────────┐       ┌──────────────┐
    │  Phase 0     │        │  Phase 1     │        │  Phase 2     │       │  Phase 3     │
    │  REFACTOR    │───────▶│  REASONING   │───────▶│  MEMORY      │──────▶│  MULTIMODAL  │
    │              │        │              │        │              │       │              │
    │ • Tách God   │        │ • Background │        │ • Convo      │       │ • Image      │
    │   Modules    │        │   Reasoning  │        │   Memory     │       │   Understanding│
    │ • Service    │        │ • Proactive  │        │ • User       │       │ • Diagram    │
    │   Layer      │        │   Dashboard  │        │   Model      │       │   → Graph    │
    │ • Connect    │        │ • Insight    │        │ • Episodic   │       │              │
    │   features   │        │   Generation │        │   Recall     │       │              │
    └──────────────┘        └──────────────┘        └──────────────┘       └──────────────┘

    Nền móng sạch          AI chủ động suy nghĩ    AI nhớ và tiến hóa     AI hiểu mọi thứ
```

---

## V. KIẾN TRÚC MỚI SAU REFACTOR

```
┌───────────────────────────────────────────────────────────────────────┐
│                        FRONTEND (React + Vite)                        │
│  Unified state → mọi tab chia sẻ context, insights xuất hiện ở mọi  │
│  nơi, Chat biết user đang xem file nào                                │
└──────────────────────────────┬────────────────────────────────────────┘
                               │ REST API
┌──────────────────────────────▼────────────────────────────────────────┐
│                      BACKEND (FastAPI :8000)                          │
│                                                                       │
│  ┌─────────────────────────────────────────────────────────────────┐  │
│  │               KnowledgeService (Orchestrator)                    │  │
│  │  query() │ ingest() │ learn() │ reflect() │ converse()          │  │
│  └───────┬─────────┬──────────┬──────────┬──────────┬──────────────┘  │
│          │         │          │          │          │                  │
│  ┌───────▼───┐ ┌───▼────┐ ┌──▼────┐ ┌───▼───┐ ┌───▼──────────┐     │
│  │ Search    │ │Indexer │ │Feedback│ │Reason │ │Conversation  │     │
│  │ Engine    │ │Pipeline│ │ Loop  │ │Engine │ │Memory Chain  │     │
│  │(G-RRF+   │ │(3-Tier │ │       │ │(Auto) │ │              │     │
│  │ Concepts) │ │+Concept│ │       │ │       │ │              │     │
│  └───────┬───┘ └───┬────┘ └──┬────┘ └───┬───┘ └───┬──────────┘     │
│          │         │         │          │          │                  │
│  ┌───────▼─────────▼─────────▼──────────▼──────────▼──────────────┐  │
│  │              Repository Layer (Clean Interfaces)                │  │
│  │  FileRepo │ GraphRepo │ MemoryRepo │ SettingsRepo │ VectorRepo │  │
│  └───────┬─────────┬─────────────────────────────────┬────────────┘  │
│          │         │                                  │               │
│     ┌────▼────┐ ┌──▼───┐                        ┌────▼────┐         │
│     │ SQLite  │ │LanceDB│                        │ Ollama  │         │
│     └─────────┘ └──────┘                         └─────────┘         │
└───────────────────────────────────────────────────────────────────────┘
```

---

## Open Questions

> [!IMPORTANT]
> **Q1**: Phase 0 (Refactor) sẽ thay đổi cấu trúc file nhưng **không thay đổi chức năng**. Bạn muốn bắt đầu từ đây, hay muốn nhảy thẳng vào Phase 1 (Reasoning Engine) và refactor song song?

> [!IMPORTANT]  
> **Q2**: Reasoning Engine cần LLM để "suy nghĩ". Bạn muốn dùng **local Ollama** (chậm nhưng private) hay **Gemini Cloud** (nhanh nhưng gửi data lên) cho background reasoning?

> [!IMPORTANT]
> **Q3**: Về frontend — bạn muốn giữ 8 tabs hiện tại và thêm insights panel, hay redesign thành layout mới (ví dụ: Command Palette style, hoặc unified timeline)?

# 2nd.brain Evolution Roadmap

## Goal

Transform from RAG pipeline → true second brain: Understand → Connect → Synthesize → Evolve

## Phase 1: Semantic Cross-linking

**Goal**: Auto-link files với similar embeddings, thay vì chỉ tag-based linking
**Status**: DONE

### Tasks

- [x] Thêm `find_similar_files()` trong `vector.py` — query top-N vectors gần nhất
- [x] Thêm `auto_link_similar()` trong `indexer.py` — sau T2 embedding, auto tạo `related_to` edges
- [x] Thêm `SEMANTIC_LINK_THRESHOLD` config (cosine > 0.65)
- [x] Test: index 2 files related, verify graph có `related_to` edge

---

## Phase 2: Usage Feedback Loop

**Goal**: Strengthen/weaken graph edges dựa trên user behavior
**Status**: DONE

### Tasks

- [x] API endpoint: `POST /api/feedback/search-click` — strengthen edges khi user click result
- [x] API endpoint: `POST /api/feedback/search-skip` — weaken nhẹ khi user skip
- [x] Decay schedule: `decay_all()` chạy mỗi 24h
- [x] Access count tracking trong `files` table

---

## Phase 3: Concept Extraction

**Goal**: Extract ideas/topics/decisions từ content, không chỉ structural nodes
**Status**: DONE

### Tasks

- [x] LLM prompt để extract 3-5 concepts từ file content
- [x] Tạo `concept:` nodes trong graph
- [x] Link concepts → files, concepts → concepts (co_occurs)
- [x] Batch run trên existing indexed files (`POST /api/indexing/extract-concepts`)

---

## Phase 4: Synthesis Layer

**Goal**: Multi-source LLM synthesis — tạo insight mới từ nhiều chunks
**Status**: DONE

### Tasks

- [x] `SynthesisService` — nhận query + top-K chunks → LLM tổng hợp
- [x] Lưu synthesis result như memory note mới
- [x] Auto-link synthesis notes về source files (`synthesized_from` edges)
- [x] API endpoint: `POST /api/synthesize` + `GET /api/synthesize/history`

---

## OCR Setup

**Status**: DONE

- [x] PyMuPDF installed (`pip install pymupdf`)
- [x] `moondream` vision model already pulled (1.7GB)
- [x] `_parse_pdf_ocr()` in `parser.py` — renders scanned pages → moondream OCR
- [x] Auto-fallback: MarkItDown text < 100 chars → treat as scanned → OCR

## Phase 5: Temporal Memory

**Goal**: Track thời gian + access patterns để boost relevance
**Status**: DONE

### Tasks

- [x] `access_count`, `last_accessed` columns (done in Phase 2)
- [x] Temporal scoring: `freq_boost + recency_boost` trong search.py
- [x] Frequency: `0.3 * log(access_count+1) / log(100)` — max 0.3
- [x] Recency: accessed < 30 days → up to 0.2 boost; indexed < 60 days → up to 0.1

---

## Architecture

```
Capture (✅ done)  →  Understand (Phase 3)  →  Connect (Phase 1-2)
                                                    ↓
Evolve (Phase 2,5)  ←  Synthesize (Phase 4)  ←  Retrieve (✅ done)
```

# BẢN THIẾT KẾ KIẾN TRÚC & LỘ TRÌNH NÂNG CẤP HỆ THỐNG - 2nd.brain v2.0 (PLAN 2.0)

Kế hoạch này vạch ra lộ trình nâng cấp toàn diện dự án **2nd.brain** từ phiên bản hiện tại (v0.0.1/v1.x rời rạc) lên phiên bản **v2.0**. Mục tiêu cốt lõi là chuyển đổi ứng dụng từ mô hình chạy nhiều tiến trình độc lập thành một **Ứng dụng Nhất hợp nhất (Unified Application)** chạy local-first, đồng thời biến mạng lưới đồ thị tri thức (Knowledge Graph) hiện tại từ mục đích "hiển thị trực quan" thành một động cơ tìm kiếm thực tế: **Graph-Augmented RAG (G-RAG)**.

---

## 🎯 So sánh Kiến trúc: v1.x vs v2.0

| Tiêu chí                | Kiến trúc v1.x (Hiện tại)                                        | Kiến trúc v2.0 (Mới)                                                                                   |
| :---------------------- | :--------------------------------------------------------------- | :----------------------------------------------------------------------------------------------------- |
| **Số lượng Tiến trình** | 3 tiến trình tách biệt (FastAPI, Vite Dev, Ollama)               | **1 tiến trình hợp nhất** duy nhất (FastAPI serve cả API + UI) + 1 tiến trình Ollama chạy ẩn           |
| **Cách thức Khởi động** | Chạy tệp `.bat` / `.vbs` phức tạp để gọi song song các cổng      | Click đúp tệp **`2ndBrain.exe`** duy nhất chạy ẩn dưới Khay hệ thống (System Tray)                     |
| **Quản lý Cổng Mạng**   | Port `8000` (Backend API) và Port `2406` (Frontend UI)           | **Duy nhất một cổng `8000`** phục vụ cả API và tài nguyên tĩnh                                         |
| **Tiêu tốn Tài nguyên** | Cao (chạy thêm máy chủ Node.js phát triển ở Production)          | Cực thấp (FastAPI serve tài nguyên web tĩnh cực nhanh)                                                 |
| **Cấu hình Trình AI**   | Người dùng tự tải Ollama và dùng lệnh terminal để pull mô hình   | Tự động quét cổng, **tự khởi chạy Ollama** và tự động tải mô hình qua API ngầm kèm UI hiển thị tiến độ |
| **Bản đồ Tri thức**     | Chỉ hiển thị đồ thị 2D/3D đẹp mắt, không tham gia vào luồng QA   | **G-RAG (Graph-Augmented RAG)**: Tích hợp cấu trúc đồ thị vào truy xuất context                        |
| **Lưu trữ Dữ liệu**     | Lưu rải rác ngay tại thư mục dự án, dễ mất dữ liệu hoặc xung đột | Cô lập dữ liệu hoàn toàn trong thư mục **`%USERPROFILE%/.2ndbrain/`**                                  |

---

## 📁 Cấu trúc Thư mục Sandbox v2.0 (`%USERPROFILE%/.2ndbrain/`)

Để đảm bảo ứng dụng có khả năng di động cao và không ghi đè dữ liệu khi cập nhật mã nguồn, toàn bộ dữ liệu trạng thái và cấu hình sẽ được lưu trữ trong một thư mục sandbox riêng biệt của người dùng:

```
%USERPROFILE%/.2ndbrain/
├── config.json                 # Lưu cấu hình hệ thống (API keys, Custom settings, model names)
├── data/
│   ├── db.sqlite               # Cơ sở dữ liệu SQLite (files, chunks, nodes, edges, memories)
│   ├── lancedb/                # Thư mục vector database cho LanceDB
│   │   ├── chunks.lance/       # Bảng vector các phân đoạn văn bản
│   │   └── memories.lance/     # Bảng vector các ký ức
│   └── service/
│       └── active_drives.txt   # Cache các đường dẫn được watcher giám sát
└── logs/
    ├── activity.jsonl          # Nhật ký hoạt động chi tiết dạng JSON lines
    └── service_error.log       # Nhật ký lỗi hệ thống
```

---

## 🛠️ Trụ cột Nâng cấp 1: Hợp nhất Giao diện Tĩnh (Single-Process Server)

FastAPI sẽ trực tiếp đảm nhận vai trò máy chủ phục vụ tài nguyên tĩnh của Frontend React thay vì phụ thuộc vào máy chủ phát triển Vite.

### Lộ trình kỹ thuật:

1. **Biên dịch Frontend**: Sử dụng lệnh `npm run build` từ thư mục `frontend/` để tạo ra thư mục thành phẩm `frontend/dist` chứa `index.html` và các thư mục tài nguyên tĩnh `assets/`.
2. **Tích hợp FastAPI**: Nhúng thư mục tĩnh vào FastAPI thông qua `StaticFiles` và viết cơ chế Fallback định tuyến của Single Page Application (SPA).

### Mã nguồn tích hợp trong [main.py](file:///d:/2nd.brain/backend/app/main.py):

```python
import os
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

app = FastAPI()

# Đường dẫn vật lý đến thư mục dist của Frontend
DIST_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../frontend/dist"))

if os.path.exists(DIST_DIR):
    # Mount thư mục assets phục vụ các tệp tin JS, CSS, hình ảnh
    app.mount("/assets", StaticFiles(directory=os.path.join(DIST_DIR, "assets")), name="assets")

    # Định tuyến catch-all: tất cả các request không phải API sẽ được chuyển về index.html (cho React Router quản lý)
    @app.get("/{catchall:path}")
    async def serve_spa(catchall: str):
        # Bỏ qua các định tuyến nghiệp vụ của Backend
        if catchall.startswith("api/") or catchall.startswith("docs") or catchall.startswith("openapi.json"):
            # FastAPI tự động xử lý định tuyến API qua router chính,
            # ở đây ta chỉ lọc các trường hợp static assets bị gọi nhầm hoặc fallback.
            pass

        index_file = os.path.join(DIST_DIR, "index.html")
        if os.path.exists(index_file):
            return FileResponse(index_file)
        return {"error": "Frontend dist not found"}
```

---

## ⚡ Trụ cột Nâng cấp 2: Tự khởi chạy và Tự tải mô hình AI cục bộ

Giảm thiểu thao tác cấu hình thủ công của người dùng cuối. Ứng dụng tự phát hiện Ollama và tự động xử lý việc tải các mô hình cần thiết (`nomic-embed-text` và `llama3.2:3b`).

```mermaid
flowchart TD
    A[Khởi động ứng dụng] --> B{Kiểm tra cổng 11434}
    B -- Đã chạy --> D{Kiểm tra Models}
    B -- Chưa chạy --> C[Khởi chạy ngầm 'ollama serve']
    C --> B
    D -- Đủ Models --> G[App Sẵn sàng]
    D -- Thiếu Models --> E[Kích hoạt Background Puller]
    E --> F[Gửi SSE / WebSocket tiến độ tải về UI]
    F --> H[Hiển thị Progress Bar trên Frontend]
    H --> G
```

### Chi tiết kỹ thuật:

1. **Ollama Auto-Start**: Trong quá trình khởi tạo ứng dụng (Lifespan Startup), FastAPI gửi request thăm dò cổng `11434`. Nếu không phản hồi, nó sẽ tự động chạy tiến trình Ollama dưới nền:

   ```python
   import subprocess
   import httpx

   async def ensure_ollama_running():
       try:
           async with httpx.AsyncClient(timeout=1.0) as client:
               await client.get("http://localhost:11434/api/tags")
       except (httpx.ConnectError, httpx.TimeoutException):
           # Khởi chạy ngầm không hiển thị cửa sổ CMD trên Windows
           subprocess.Popen(
               ["ollama", "serve"],
               creationflags=subprocess.CREATE_NO_WINDOW | subprocess.DETACHED_PROCESS
           )
   ```

2. **Model Auto-Puller**:
   - Viết api endpoint `/api/ai/pull-progress` sử dụng Server-Sent Events (SSE) để truyền trạng thái tải mô hình về giao diện Frontend.
   - Gọi API `/api/pull` của Ollama với tham số `"stream": true` để bắt dòng dữ liệu tải (gồm số bytes đã tải và tổng số bytes) và map trực tiếp sang tiến trình UI.

---

## 🧠 Trụ cột Nâng cấp 3: Hiện thực hóa G-RAG (Graph-Augmented RAG)

Trong phiên bản v1.x, đồ thị tri thức (SQLite `nodes` và `edges`) chỉ được vẽ ra UI mà hoàn toàn không tham gia vào luồng truy xuất thông tin của RAG. G-RAG v2.0 sẽ thay đổi điều này.

### Thuật toán Tìm kiếm G-RAG (4 Giai đoạn)

```mermaid
graph TD
    Query[Câu hỏi của người dùng] --> EE[Giai đoạn 1: Trích xuất thực thể Entity Extraction]
    EE -->|Tìm thấy thực thể Class, Func, Tech, Tag| SA[Giai đoạn 2: Lan truyền kích hoạt Spread Activation]
    SA -->|Tìm ra Top Nodes liên kết mạnh nhất| CE[Giai đoạn 3: Làm giàu bối cảnh Context Enrichment]
    CE -->|Gom chunks của file liên quan| RRF[Giai đoạn 4: Thuật toán Xếp hạng G-RRF]
    RRF --> LLM[LLM Context Prompt]
```

#### Giai đoạn A: Trích xuất thực thể truy vấn (Entity Extraction)

Quét văn bản truy vấn bằng regex hoặc so khớp token fuzzy để tìm ra các thực thể (nhãn node) tồn tại trong bảng `nodes` của SQLite (ví dụ: `watcher.py`, `DirectoryWatcher`, `FastAPI`, `SQLiteDB`).

#### Giai đoạn B: Lan truyền Kích hoạt Đồ thị (Spread Activation)

Sử dụng module [neuron_network.py](file:///d:/2nd.brain/backend/app/core/neuron_network.py) để lan truyền tín hiệu từ các thực thể kích hoạt ban đầu qua các synapse (cạnh) liên kết:

- **Hệ số suy giảm (Decay Factor)**: $0.6$ cho mỗi bước nhảy (hop).
- **Mức kích hoạt tối thiểu (Min Activation)**: $0.05$ (để dừng lan truyền sớm, tránh lặp vô hạn).
- **Hop tối đa**: $4$ bước nhảy.
- Các cạnh `defines_class`, `imports`, `belongs_to` được nhân thêm trọng số bonus (ví dụ: `imports` nhân $1.05$, `is_a` nhân $1.2$).
- Kết quả trả về danh sách các tệp tin hoặc khái niệm có mức kích hoạt cao nhất.

#### Giai đoạn C: Làm giàu bối cảnh (Context Enrichment)

Nếu thuật toán tìm thấy một tệp liên đới có mức kích hoạt cao (ví dụ: `config.py` liên quan mật thiết đến lỗi khởi tạo cơ sở dữ liệu), hệ thống sẽ chủ động truy xuất các chunk nội dung quan trọng nhất của tệp đó, ngay cả khi nội dung của tệp đó không chứa các từ khóa trùng khớp chính xác với câu hỏi của người dùng.

#### Giai đoạn D: Công thức Xếp hạng lai Graph-RRF (G-RRF)

Tích hợp trực tiếp điểm kích hoạt đồ thị vào công thức xếp hạng Reciprocal Rank Fusion (RRF):

$$Score_{G-RRF}(d) = \frac{W_{keyword}}{k + Rank_{keyword}(d)} + \frac{W_{vector}}{k + Rank_{vector}(d)} + W_{graph} \cdot Activation_{graph}(d)$$

Trong đó:

- $k = 60$ (hằng số làm mịn RRF).
- $Rank_{keyword}(d)$ là thứ hạng trong kết quả tìm kiếm SQLite FTS5.
- $Rank_{vector}(d)$ là thứ hạng trong kết quả tìm kiếm LanceDB Vector.
- $Activation_{graph}(d)$ là mức độ kích hoạt nhận được từ thuật toán `Spread Activation` (giá trị từ $0.0$ đến $1.0$).
- $W_{keyword}, W_{vector}, W_{graph}$ lần lượt là các hệ số điều chỉnh trọng số (mặc định: $1.0, 1.2, 1.5$).

---

## 📦 Trụ cột Nâng cấp 4: Khởi chạy Đa tiến trình Độc lập (Independent Modular Launch)

Để tối ưu hóa quyền truy cập hệ thống và hiệu năng phát triển, **2nd.brain** không gộp chung thành một tệp `.exe` duy nhất. Thay vào đó, hệ thống vận hành theo kiến trúc đa tiến trình độc lập (Modular Multi-Process) được quản lý tự động bằng kịch bản khởi chạy ngầm (`AI-start.vbs`).

### 1. Tại sao chạy Module Độc lập tốt hơn Single Executable?

- **Quyền truy cập Shell (Shell Execution Permissions)**: Khi chạy dưới dạng kịch bản Python (`python run.py`) và ứng dụng Node.js thông thường, hệ thống thừa hưởng toàn bộ quyền thực thi của phiên đăng nhập người dùng hiện tại. Các tính năng như thực thi lệnh shell (`opencode`) sẽ chạy trơn tru, không bị chặn bởi Windows Defender/UAC hoặc các giới hạn sandbox của tệp `.exe` được đóng gói.
- **Tiết kiệm dung lượng**: Tệp đóng gói PyInstaller chứa toàn bộ PyTorch, ONNX, numpy và các thư viện nặng lên tới hơn 350MB. Chạy module độc lập giúp tận dụng trực tiếp Virtual Environment (`venv`) chỉ tốn dung lượng ổ đĩa một lần duy nhất.
- **Thời gian Build**: Loại bỏ hoàn toàn thời gian build đóng gói dài (thường mất từ 3-5 phút mỗi khi thay đổi code). Mọi chỉnh sửa ở Frontend hay Backend đều được cập nhật tức thì (Hot-Reload).

### 2. Mô hình quản lý Tiến trình ngầm (`AI-start.vbs` & Scripts)

Hệ thống sử dụng các tập tin batch độc lập được điều phối bởi tệp Script chạy ẩn để khởi chạy đồng thời cả hai môi trường:

```
┌───────────────────────────┐
│       AI-start.vbs        │ <── Người dùng click khởi chạy ẩn
└─────────────┬─────────────┘
              ├──────────────────────────────┐
              ▼                              ▼
┌───────────────────────────┐  ┌───────────────────────────┐
│    restart-backend.bat    │  │   restart-frontend.bat    │
├───────────────────────────┤  ├───────────────────────────┤
│ Khởi chạy:                │  │ Khởi chạy:                │
│ .\venv\Scripts\python.exe │  │ npm run dev (cổng 2406)   │
│ run.py (cổng 8000)        │  │                           │
└───────────────────────────┘  └───────────────────────────┘
```

- **restart-backend.bat**: Dọn dẹp các tiến trình Python cũ chạy trên cổng `8000`, kiểm tra thay đổi `requirements.txt` bằng mã băm MD5 để tự động cài đặt gói mới, và chạy backend ngầm.
- **restart-frontend.bat**: Dọn dẹp tiến trình Node cũ trên cổng `2406`, kiểm tra `package.json`, tự động chạy `npm install` nếu có thay đổi và chạy Vite dev server ngầm.

---

## 🗺️ Lộ trình Triển khai chi tiết (v2.0 Roadmap)

```
┌────────────────────────────────────────────────────────┐
│  Phase 1: Chuẩn bị & Cấu hình môi trường               │  (Tuần 1)
│  ├─ Cài đặt venv Python, npm install thư mục frontend  │
│  └─ Viết các script khởi động restart-backend/frontend │
└───────────────────────────┬────────────────────────────┘
                            ▼
┌────────────────────────────────────────────────────────┐
│  Phase 2: Sandbox Dữ liệu & Auto-Start AI              │  (Tuần 2)
│  ├─ Cấu hình đường dẫn động %USERPROFILE%             │
│  └─ Tự phát hiện và khởi chạy tiến trình Ollama        │
└───────────────────────────┬────────────────────────────┘
                            ▼
┌────────────────────────────────────────────────────────┐
│  Phase 3: Hoàn thiện động cơ tìm kiếm G-RAG            │  (Tuần 3)
│  ├─ Viết API tích hợp NeuronNetwork & HybridSearch     │
│  └─ Điều chỉnh thuật toán xếp hạng lai G-RRF           │
└───────────────────────────┬────────────────────────────┘
                            ▼
┌────────────────────────────────────────────────────────┐
│  Phase 4: Tự động hóa Khởi chạy & Tối ưu hóa Shell     │  (Tuần 4)
│  ├─ Viết AI-start.vbs kết nối khởi chạy ngầm 2 module  │
│  └─ Kiểm tra quyền thực thi Shell cho các lệnh hệ thống│
└────────────────────────────────────────────────────────┘
```

---

## 📈 Kết quả Kỳ vọng & Chỉ số Đo lường

1. **Quyền hạn hệ thống**: Khả năng tương tác với hệ thống shell đạt **100%**, thực thi lệnh shell phức tạp, mở thư mục, chạy scripts của người dùng mà không bị Windows ngăn chặn.
2. **Thời gian nạp/cập nhật**: **0 giây** thời gian build đóng gói, cập nhật code tự động reload (Hot-Reload) giúp tối ưu hóa thời gian phát triển của lập trình viên.
3. **Độ chính xác của RAG (QA Accuracy)**: Tăng **30%** khả năng kết nối ngữ cảnh kiến trúc hệ thống nhờ tích hợp G-RAG, giải quyết triệt để vấn đề trả lời thiếu thông tin liên đới của các file code.
4. **Trải nghiệm UI/UX**: Khởi chạy ẩn cực nhanh thông qua `AI-start.vbs`, tự động phát hiện lỗi và khởi động lại dịch vụ nếu bị crash đột ngột.

# Kịch Bản Tiến Hóa Tri Thức 2nd.brain (Roadmap v3.0 - v4.0)

Tài liệu này vạch ra kịch bản và kiến trúc tiến hóa từng bước để nâng cấp **2nd.brain** từ một **Hệ thống Tra cứu Tri thức Cục bộ (v2.0)** thành một **Cộng sự Tư duy Chủ động (v3.0 - Thinking Partner)** và tiến tới **Hệ điều hành Tri thức Tự vận hành (v4.0 - Autonomous Knowledge OS)**.

---

## 🗺️ Tầm Nhìn Tiến Hóa Tổng Quan

```mermaid
graph TD
    V2[v2.0: Bộ nhớ tĩnh và Tìm kiếm G-RAG] -->|Tiến hóa ngữ cảnh & Đồ thị động| V3[v3.0: Cộng sự Tư duy Chủ động]
    V3 -->|Tự động hóa hành vi & Thực thi Shell| V4[v4.0: Hệ điều hành Tri thức Tự trị]

    subgraph v2.0: Hệ thống Phản ứng (Reactive)
        V2a[User hỏi → AI tìm → AI trả lời]
        V2b[Watchdog quét file tĩnh]
        V2c[Đồ thị G-RAG tĩnh]
    end

    subgraph v3.0: Hệ thống Chủ động (Proactive)
        V3a[AI đề xuất Insights / Gợi ý liên kết]
        V3b[Trí nhớ hao mòn theo thời gian - Ebbinghaus Decay]
        V3c[Hồ sơ người dùng tiến hóa - User Profile Node]
    end

    subgraph v4.0: Hệ thống Tự trị (Autonomous)
        V4a[Thực thi Shell phức tạp - Self-Operating Agent]
        V4b[Tự động tóm tắt & OCR Multimodal ngầm]
        V4c[Đồng bộ đám mây lai cô lập - Hybrid Cloud Sync]
    end
```

---

## 🚀 Giai Đoạn 1: Động Lực Hóa Đồ Thị Tri Thức (v3.0)

_Mục tiêu: Đồ thị không chỉ để vẽ đẹp, mà phải tự kết nối và tiến hóa dựa trên thói quen người dùng._

### 1. Suy Luận Bắc Cầu Tự Động (Transitive Concept Inference)

- **Cơ chế**: Khi hai tài liệu $A$ và $B$ không liên kết trực tiếp nhưng cùng thảo luận sâu về một Concept $C$, hệ thống sẽ tự động tạo một liên kết ẩn (Weak link) giữa $A$ và $B$.
- **Hành động**: Công cụ `ReasoningEngine` chạy nền mỗi 6 giờ sẽ phân tích các concept co-occurrence để phát hiện liên kết tiềm năng này và đề xuất cho người dùng trên Dashboard.

### 2. Sự Hao Mòn Ký ức (Ebbinghaus Decay Engine)

- **Cơ chế**: Trọng số của các cạnh liên kết trong đồ thị sẽ giảm dần theo thời gian nếu không được truy cập.
- **Công thức**:
  $$W_{t} = W_{0} \cdot e^{-\lambda t}$$
  _Trong đó $\lambda$ là hệ số hao mòn (decay factor), $t$ là số ngày kể từ lần truy cập cuối._
- **Lợi ích**: Giữ cho đồ thị luôn phản ánh đúng các chủ đề nóng hiện tại của người dùng, lọc bỏ các "nhiễu tri thức" cũ.

### 3. Hồ Sơ Người Dùng Động (Dynamic User Node)

- **Cơ chế**: Node đặc biệt `user:profile` liên tục kết nối với các Concept và File được người dùng làm việc nhiều nhất trong tuần qua các cạnh `interested_in`.
- **Lợi ích**: Khi G-RAG, tín hiệu kích hoạt sẽ bắt đầu lan truyền từ `user:profile` để ưu tiên các kết quả thuộc chủ đề quan tâm hiện tại.

---

## 👁️ Giai Đoạn 2: Trải Nghiệm Đa Phương Tiện Toàn Diện (v3.5)

_Mục tiêu: Xử lý mọi định dạng tài liệu đầu vào mà không cần cấu hình._

### 1. OCR Cục bộ Ngầm (Background Local OCR)

- **Cơ chế**: Watchdog phát hiện ảnh mới chụp màn hình (`.png`, `.jpg`) trong các folder monitored sẽ tự động đẩy vào mô hình vision siêu nhẹ `moondream` chạy cục bộ trên Ollama.
- **Hành động**: Trích xuất text trong ảnh và lưu vào bảng `chunks_fts` để người dùng có thể tìm kiếm chữ hiển thị trên ảnh chụp màn hình ngay tức thì.

### 2. Tóm Tắt & Phân Đoạn Video Cục bộ

- **Cơ chế**: Sử dụng `ffmpeg` cắt nhỏ âm thanh video và chạy mô hình `whisper` cục bộ để tạo transcript.
- **Hành động**: Tự động tạo timeline của video và tạo các node concept tương ứng với các cột mốc thời gian (timestamp) cụ thể trong video.

---

## 🛠️ Giai Đoạn 3: Tự Động Hóa Hành Vi (v4.0 - Self-Operating Agent)

_Mục tiêu: Biến 2nd.brain thành một trợ lý tự trị có thể hành động thay người dùng thông qua Shell và Browser._

```
┌───────────────────────────────────────────────────────────┐
│              Ý định của User (ví dụ: "Đẩy dự án lên Github")│
└─────────────────────────────┬─────────────────────────────┘
                              ▼
┌───────────────────────────────────────────────────────────┐
│        Model Router: Nhận diện Intent = shell_action      │
└─────────────────────────────┬─────────────────────────────┘
                              ▼
┌───────────────────────────────────────────────────────────┐
│     KnowledgeService: Tìm file README & git config        │
└─────────────────────────────┬─────────────────────────────┘
                              ▼
┌───────────────────────────────────────────────────────────┐
│   Opencode Executor: Viết script git add/commit/push      │
└─────────────────────────────┬─────────────────────────────┘
                              ▼
┌───────────────────────────────────────────────────────────┐
│          Thực thi Shell ngầm & Báo cáo kết quả            │
└───────────────────────────────────────────────────────────┘
```

### 1. Shell Agent thông minh (Opencode v2)

- **Quyền hạn**: Kế thừa quyền thực thi Shell trực tiếp của người dùng nhờ thiết kế chạy đa tiến trình độc lập (không đóng gói exe).
- **Quy trình hoạt động**:
  1. Người dùng ra lệnh: _"Tổng hợp nghiên cứu trong folder X và đẩy lên repo Github mới"_.
  2. AI phân tích cấu trúc folder qua `FileRepo`.
  3. AI tạo mã script PowerShell thích hợp.
  4. Thực thi script ngầm và giám sát kết quả output thông qua API `/api/opencode/shell`.

### 2. Browser Subagent tích hợp

- **Cơ chế**: Tích hợp một browser agent headless (Playwright) chạy ngầm để lấy thông tin từ web (tra cứu tài liệu API mới nhất, thu thập báo cáo chứng khoán hàng ngày) và tự động ghi vào thư mục tri thức dưới dạng các file `.md` đã được tóm tắt.

---

## 🔒 Giai Đoạn 4: Đồng Bộ Lai Bảo Mật (Hybrid Cloud Sync)

_Mục tiêu: Đảm bảo dữ liệu luôn thuộc về người dùng nhưng vẫn có thể đồng bộ đa thiết bị._

- **Đồng bộ Zero-Knowledge**: Mã hóa tri thức bằng khóa riêng (Private Key) của người dùng trên máy cục bộ trước khi đồng bộ lên các dịch vụ đám mây cá nhân (Dropbox, Google Drive, OneDrive).
- **Edge-Computing**: Điện thoại di động hoặc máy tính bảng kết nối trực tiếp với máy tính chính (chạy 2nd.brain làm máy chủ gia đình) qua mạng LAN/VPN cá nhân để truy vấn đồ thị tri thức mà không cần lưu trữ database nặng trên thiết bị di động.

---

## 📈 Lộ Trình Tiến Hóa Theo Thời Gian

| Giai Đoạn              | Thời Gian Dự Kiến | Tính Năng Cốt Lõi                                           | Mô Hình AI Sử Dụng                 |
| :--------------------- | :---------------: | :---------------------------------------------------------- | :--------------------------------- |
| **Giai đoạn 1 (v3.0)** |     2-3 tuần      | Đồ thị tri thức động, Ebbinghaus Decay, Evolve User Profile | `llama3.2:3b` + `nomic-embed-text` |
| **Giai đoạn 2 (v3.5)** |     3-4 tuần      | OCR hình ảnh tự động, Whisper Video timeline                | `moondream:1.8b` + `whisper:base`  |
| **Giai đoạn 3 (v4.0)** |     4-6 tuần      | Shell Agent tự trị, Headless Browser Subagent               | `qwen2.5:14b-instruct` (cục bộ)    |
| **Giai đoạn 4 (v4.5)** |     Hằng năm      | Sync mã hóa đầu cuối, LAN/VPN Client cho Mobile             | Thuật toán mã hóa AES-256 + RSA    |
