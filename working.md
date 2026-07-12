# 2nd.brain — Working Log

## Fix History

### Fix #1: Documents bị skip hoàn toàn (CRITICAL)
- **File:** `backend/app/core/watcher.py:44`
- **Vấn đề:** `.pdf`, `.docx`, `.xlsx`, `.pptx` nằm trong `EXCLUDE_EXTS` → không bao giờ được index
- **Fix:** Xóa các extension này khỏi `EXCLUDE_EXTS`, thêm `DOCUMENT_EXTS` set, tăng MAX_DOC_SIZE lên 50MB
- **Status:** ✅ done

### Fix #2: LaTeX conversion quá aggressive (CRITICAL)
- **File:** `backend/app/core/parser.py:76-136`
- **Vấn đề:** `\begin{table}`, `\caption{}`, `\footnote{}` bị gửi qua math-to-Unicode; không xử lý `\begin{equation}`, `\begin{align}`, `\begin{cases}`
- **Fix:** Rewrote hoàn toàn: protect verbatim, chỉ convert math environments, handle table/figure/text formatting riêng, convert URL/href, strip commands an toàn hơn
- **Status:** ✅ done

### Fix #3: FTS5 orphan entries (CRITICAL)
- **File:** `backend/app/db/sqlite.py:59-64,193,211`
- **Vấn đề:** Khi xóa chunk, FTS5 không cascade delete → data rác
- **Fix:** Added `_cleanup_orphaned_fts()` function, runs on startup to remove orphaned entries
- **Status:** ✅ done

### Fix #4: Context overflow trong QA (HIGH)
- **File:** `backend/app/api/endpoints/search.py:43-46`, `backend/app/services/ollama_client.py:87`
- **Vấn đề:** Prompt không giới hạn độ dài, `num_ctx: 2048` quá nhỏ
- **Fix:** Tăng `num_ctx` lên 8192
- **Status:** ✅ done

### Fix #5: Zero-vector poison LanceDB (HIGH)
- **File:** `backend/app/services/ollama_client.py:30-34`
- **Vấn đề:** Ollama offline → embedding trả `[0.0]*768` → poison vector DB
- **Fix:** Trả `None` khi offline, skip vector indexing trong watcher.py
- **Status:** ✅ done

### Fix #6: Chat không render markdown (HIGH)
- **File:** `frontend/src/App.tsx:685`
- **Vấn đề:** AI trả markdown nhưng frontend hiện plain text
- **Fix:** Installed `react-markdown`, render markdown for assistant messages, added CSS for tables/code/blockquotes
- **Status:** ✅ done

### Fix #7: Watcher không debounce (HIGH)
- **File:** `backend/app/core/watcher.py:236-262`
- **Vấn đề:** Mỗi file change trigger indexing ngay → flood khi git checkout/npm install
- **Fix:** Added 2-second debounce using threading.Timer, cancels pending events on new changes
- **Status:** ✅ done

### Fix #8: Gemini API error handling (MEDIUM)
- **File:** `backend/app/services/ollama_client.py:68`
- **Vấn đề:** Không check `candidates` array length, không xử lý `SAFETY` finish reason
- **Fix:** Added checks for candidates array, finishReason SAFETY, and empty parts
- **Status:** ✅ done

### Fix #9: Graph API không pagination (MEDIUM)
- **File:** `backend/app/db/sqlite.py:279-302`
- **Vấn đề:** `get_graph()` load toàn bộ nodes → crash khi project lớn
- **Fix:** Added `limit`, `offset`, `node_type` params; edges filtered to returned nodes only
- **Status:** ✅ done

### Fix #10: App.tsx monolithic (MEDIUM)
- **File:** `frontend/src/App.tsx` (was 1925 lines)
- **Vấn đề:** Tất cả 8 tabs trong 1 file →维护困难, performance kém
- **Fix:** Split thành 11 files:
  - `types.ts` — interfaces + formatBytes
  - `components/Sidebar.tsx` — navigation
  - `components/Header.tsx` — title + ollama status
  - `components/DashboardTab.tsx` — stats + error alerts
  - `components/ChatTab.tsx` — chat + opencode confirmation
  - `components/FilesTab.tsx` — monitored paths + file list
  - `components/GraphTab.tsx` — knowledge graph wrapper
  - `components/GraphCanvas.tsx` — force-directed canvas renderer
  - `components/TimelineTab.tsx` — timeline view
  - `components/DecisionTab.tsx` — decision journal
  - `components/SettingsTab.tsx` — settings + memories
  - `components/LogsTab.tsx` — real-time logs
  - `App.tsx` — thin orchestrator (~120 lines)
- **Status:** ✅ done

### Fix #11: Semantic chunking (LOW)
- **File:** `backend/app/core/chunker.py`
- **Vấn đề:** Chunks cắt giữa câu, giữa heading, cố định 1000 chars
- **Fix:** Paragraph-boundary-aware splitting, heading-context prefix for better retrieval
- **Status:** ✅ done

### Fix #12: Memory embedding (LOW)
- **File:** `backend/app/db/sqlite.py`, `backend/app/api/endpoints/search.py`, `backend/app/main.py`
- **Vấn đề:** Memories retrieved by timestamp only, không semantic search
- **Fix:** 
  - Schema: Thêm `embedding TEXT` column + migration cho DB cũ
  - `add_memory()`: Async, tự generate embedding qua Ollama khi lưu
  - `search_memories_semantic()`: Cosine similarity search, fallback to timestamp khi Ollama offline
  - QA endpoint: Dùng semantic search thay vì timestamp-based
  - Startup backfill: Tự động embed memories thiếu trên background
  - Manual backfill endpoint: `POST /api/search/memories/backfill-embeddings`
- **Status:** ✅ done

### Fix #13: opencode chưa kết nối thật (LOW)
- **File:** `backend/app/api/endpoints/opencode.py`, `frontend/src/App.tsx`, `backend/app/api/endpoints/search.py`
- **Vấn đề:** System prompt nhắc "gọi opencode" nhưng không có API bridge
- **Fix:** 
  - Backend: `/api/opencode/execute` endpoint chạy `opencode run "<prompt>" --workdir`
  - System prompt: AI output `[OPENCODE: task]` marker khi cần gọi
  - Frontend: Detect marker → hiện nút "Xác nhận thực thi" → user bấm → gọi backend
- **Status:** ✅ done

---

## Feature: Video Processing Pipeline

### Feature #14: Video → Transcript → Second Brain (HIGH)
- **Files:** `backend/app/core/video_processor.py` (new), `backend/app/core/parser.py:13,35-37,77-81`, `backend/app/core/watcher.py:42-48,383-392`, `backend/requirements.txt:12`
- **Vấn đề:** Video files (.mp4, .avi, .mov, etc.) bị exclude hoàn toàn — không index được
- **Pipeline:** Video → FFmpeg (trích audio) → Whisper (transcript) → AI Summary → Embedding → Second Brain
- **Changes:**
  - New: `video_processor.py` — FFmpeg audio extraction + Whisper transcription, lazy-load model
  - `watcher.py`: Remove video from EXCLUDE_EXTS, add VIDEO_EXTS set, MAX_VIDEO_SIZE=500MB
  - `parser.py`: Route video files to `_parse_video()` → `process_video()`
  - `requirements.txt`: Add `openai-whisper>=20231117`
- **Metadata:** Duration, resolution (width x height) stored in file metadata
- **Note:** Requires FFmpeg installed on system (`winget install ffmpeg` or `choco install ffmpeg`)
- **Status:** ✅ done

---

## Feature: 3-Tier Indexing Pipeline

### Feature #15: 3-Tier Indexing System (HIGH)
- **Files:** `backend/app/core/fast_metadata.py` (new), `backend/app/core/indexer.py` (new), `backend/app/api/endpoints/indexing.py` (new), `backend/app/core/watcher.py:16,72-78`, `frontend/src/components/FilesTab.tsx`, `index-all.bat` (new)
- **Vấn đề:** Mỗi file đều gọi LLM summarize → chậm, lãng phí token cho code files
- **Pipeline 3 tầng:**
  - **T1 (instant):** Hash, metadata, language detect, dependency extract — no LLM
  - **T2 (fast):** Chunk + embed via nomic-embed-text
  - **T3 (selective):** AI summary chỉ cho file "đáng giá" (README, report, docs, journal)
- **Valuable file detection:** Regex match tên file + extension (.md, .txt, .doc, .pdf, .pptx)
- **Code files:** Skip T3, generate summary từ filename + language
- **API:** `POST /api/indexing/start`, `GET /api/indexing/status`, `POST /api/indexing/stop`
- **Frontend:** Indexing progress bar, start/stop button, real-time polling
- **Script:** `index-all.bat` — standalone indexing từ command line
- **Status:** ✅ done

---

## Tổng kết

| Severity | Count | Done | Deferred |
|----------|-------|------|----------|
| CRITICAL | 3 | 3 | 0 |
| HIGH | 6 | 6 | 0 |
| MEDIUM | 3 | 3 | 0 |
| LOW | 3 | 3 | 0 |
| **Total** | **15** | **15** | **0** |
