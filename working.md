# 2nd.brain — Task Delegation Board (Working)

Bảng phân công công việc này chia nhỏ các task còn lại của dự án thành các mức độ: **Nhẹ (Light)**, **Trung bình (Medium)**, và **Nặng (Heavy)**. Điều này giúp bạn dễ dàng chọn các model AI phù hợp (ví dụ: dùng mô hình yếu/nhanh cho task nhẹ, và mô hình mạnh/thông minh cho task nặng) để tiết kiệm token và thời gian.

---

## 🟢 Mức độ NHẸ (Light)

_Phù hợp cho các model cơ bản (như Flash, Haiku, 8B/11B params). Các task này có phạm vi hẹp, ít logic phức tạp._

- [x] **Task L1**: Kết nối tính năng Synthesis vào Chat (Phase 0C)
  - **Mô tả**: Sửa prompt trong `search.py` hoặc `knowledge_service.py` để LLM tự suggest "bạn có muốn tôi tổng hợp (synthesize) không?" nếu query liên quan nhiều nguồn.
  - **Files**: `knowledge_service.py`

- [x] **Task L2**: Cleanup file `search.py` (Phase 0A - phần còn lại)
  - **Mô tả**: Di chuyển các endpoints không thuộc Search (như Memory CRUD, Decision logging, Thinking profile) từ `search.py` sang `memory.py` và `decision.py`.
  - **Files**: `search.py`, tạo `memory.py`, tạo `decision.py`

---

## 🟡 Mức độ TRUNG BÌNH (Medium)

_Phù hợp cho các model mạnh tầm trung (như Sonnet, Pro, 32B-70B params). Yêu cầu kỹ năng code Frontend/Backend và hiểu kiến trúc._

- [x] **Task M1**: Giao diện Proactive Dashboard - AI Insights Panel (Phase 1B)
  - **Mô tả**: Sửa giao diện DashboardTab.tsx để fetch data từ `GET /api/insights` và hiển thị panel "AI Insights" (có nút Approve/Dismiss gọi API tương ứng).
  - **Files**: `DashboardTab.tsx`, `api.ts` (nếu có), components UI.

- [x] **Task M2**: Conversation Memory Chain - Nhớ ngữ cảnh ngắn hạn (Phase 2A)
  - **Mô tả**: Tạo `conversation_memory.py` buffer lại 10 câu hỏi gần nhất trong session. Bổ sung context này vào `KnowledgeService.query()` để chat không bị mất state.
  - **Files**: `conversation_memory.py`, `knowledge_service.py`

---

## 🔴 Mức độ NẶNG (Heavy)

_Phù hợp cho các model mạnh nhất (như Opus, GPT-4o, Claude 3.5 Sonnet). Đòi hỏi thiết kế logic, prompt engineering phức tạp và thay đổi schema._

- [ ] **Task H1**: User Model Evolution - AI học hỏi từ người dùng (Phase 2B)
  - **Mô tả**: Tạo class `UserModel` trong `user_model.py`. Phân tích thói quen (topics, learning style, decision patterns) từ lịch sử chat/click và cập nhật hồ sơ người dùng định kỳ.
  - **Files**: `user_model.py`, `reasoning_engine.py` (tích hợp), Database schema (để lưu User Profile).
    /prompt:

Bạn là một chuyên gia AI Engineer (Advanced Agentic Coder) đang làm việc trên dự án **2nd.brain v2.0**. Hệ thống này là một "Thinking Partner" cá nhân hóa.

### Bối cảnh Kiến trúc Hệ thống:

- **Ngôn ngữ**: Backend bằng Python (FastAPI), Database bằng SQLite (chế độ WAL).
- **Core Modules**:
  - `app/services/knowledge_service.py`: Nhạc trưởng điều phối RAG pipeline (truy vấn, nhớ ngữ cảnh ngắn hạn, gọi LLM).
  - `app/core/reasoning_engine.py`: Chạy ngầm định kỳ để phân tích dữ liệu và sinh ra Insights.
  - `app/db/repos/memory_repo.py`: Quản lý bảng `memories` trong SQLite (lưu trữ vector và JSON). Bảng `memories` có schema: `id, type, key, value, timestamp, embedding`.

### Yêu cầu Nhiệm vụ (Task H1: User Model Evolution):

Hiện tại hệ thống mới chỉ lưu trữ các cấu hình tĩnh hoặc sở thích (preferences) thủ công vào bảng `memories`. Chúng ta cần hệ thống có khả năng **Tự động học hỏi thói quen của người dùng (User Model Evolution)**.

**Mục tiêu**:

1. Tạo một module mới `app/core/user_model.py` chứa class `UserModel`.
2. Class này sẽ chịu trách nhiệm phân tích lịch sử hội thoại gần đây (thông qua bảng `memories` hoặc một cơ chế nào đó phù hợp với YAGNI), các chủ đề truy vấn, để trích xuất ra: `topics` (các chủ đề quan tâm), `learning_style` (phong cách học/hỏi), `decision_patterns` (cách ra quyết định).
3. Hồ sơ người dùng này sẽ được cập nhật định kỳ. Bạn hãy tích hợp logic gọi cập nhật User Model vào bên trong `ReasoningEngine.run_cycle()` (trong `app/core/reasoning_engine.py`).
4. Lưu trữ hồ sơ người dùng này vào bảng `memories` với `type = 'user_profile'` (dưới dạng JSON string trong cột `value`, cột `key` có thể là 'global_profile').
5. Khi người dùng chat, `KnowledgeService.query()` cần lấy cái `user_profile` này ra và nhét vào System Prompt để AI trả lời đúng gu hơn.

### Các Quy tắc Code (TUYỆT ĐỐI TUÂN THỦ):

- **YAGNI (You Aren't Gonna Need It)**: Hãy viết code ngắn gọn nhất, đơn giản nhất có thể. Không tạo ra các abstraction phức tạp, không over-engineering.
- **Tránh Circular Imports**:
  - KHÔNG BAO GIỜ import `get_db_connection` từ `app.db.sqlite`. Luôn import nó từ `app.db.connection`.
  - Nếu `user_model.py` cần gọi LLM, hãy import `LLMService` bên trong thân hàm (local import) thay vì ở đầu file, để tránh vòng lặp import với các module khác.
- Đảm bảo lưu đúng định dạng vào MemoryRepo thông qua `MemoryRepo.add_memory()`.

### Các bước bạn cần thực hiện:

1. Tạo file `backend/app/core/user_model.py` và viết logic phân tích/trích xuất hồ sơ (bằng cách gọi LLM).
2. Sửa `backend/app/core/reasoning_engine.py` để bổ sung bước 5: "EVOLVE: Update User Profile" vào chu kỳ `run_cycle()`.
3. Sửa `backend/app/services/knowledge_service.py` để lấy `user_profile` từ DB và truyền vào LLM context khi trả lời câu hỏi.

Hãy cho tôi biết kế hoạch (Implementation Plan) của bạn trước khi bắt đầu sửa code.

/prompt

- [ ] **Task H2**: Image Understanding Pipeline (Phase 3A)
  - **Mô tả**: Xây dựng pipeline xử lý ảnh. Khi index ảnh, gọi model vision (như moondream/llava cục bộ) để mô tả ảnh -> chuyển thành text embedding lưu vào LanceDB. Cần update Frontend upload.
  - **Files**: `indexer.py`, thư viện OCR/Vision, Frontend upload API.

- [ ] **Task H3**: Diagram-to-Knowledge Graph (Phase 3B)
  - **Mô tả**: Trích xuất thực thể (entities) và liên kết (relationships) từ sơ đồ flowchart/kiến trúc (hình ảnh) để bơm trực tiếp vào Knowledge Graph (nodes/edges).
  - **Files**: `indexer.py`, `graph_repo.py`, AI Prompt cho Vision.

---

### Hướng dẫn sử dụng Working Board:

- Khi cần làm một task, hãy copy nội dung của task đó và paste vào prompt cho AI đang sử dụng.
- Đánh dấu `[x]` khi task đã hoàn thành.
- Đối với task Nặng (Heavy), bạn có thể yêu cầu AI ở **Planning Mode** (lên plan) trước khi viết code.
