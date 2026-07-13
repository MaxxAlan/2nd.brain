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
