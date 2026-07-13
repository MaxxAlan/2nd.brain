# CỬA SỔ NGỮ CẢNH (Context Window) - 2nd.brain v2.0

> **LƯU Ý QUAN TRỌNG DÀNH CHO AI**: 
> Bất cứ khi nào bạn bắt đầu một phiên làm việc mới trên dự án này, bạn **PHẢI** đọc nội dung của file này để nắm bắt kiến trúc và tình trạng mới nhất của hệ thống. Không cần đọc toàn bộ mã nguồn nếu không cần thiết.

## 1. Kiến trúc chung
- **Frontend**: React + Vite (Chạy ở cổng 2406). Các components nằm trong `frontend/src/`.
- **Backend**: FastAPI (Chạy ở cổng 8000). Các API endpoints nằm trong `backend/app/api/endpoints/`.
- **Database Kép (Dual-Storage)**:
  - `data/db.sqlite`: Lưu metadata, chunks, knowledge graph (nodes/edges), memories. Dùng chế độ WAL.
  - `data/lancedb/`: Chứa các vector embeddings (nomic-embed-text).

## 2. Kết quả đợt Tái Cấu Trúc gần nhất (Phase 0, 1 & 2A)
Dự án vừa trải qua đợt tái cấu trúc lớn và bổ sung các tính năng cốt lõi cho AI (Thinking Partner):
- **Tách God Module**: Class khổng lồ `SQLiteDB` đã được tách nhỏ thành 4 module riêng biệt. File `sqlite.py` giờ chỉ còn là Facade pattern. 
- **Sửa Circular Import**: Hàm `get_db_connection` chuyển sang `backend/app/db/connection.py`.
- **KnowledgeService**: Nhạc trưởng trung tâm điều phối mọi tác vụ Search, Graph, Memory và Concepts.
- **Reasoning Engine**: AI tự suy nghĩ chạy ngầm tại `backend/app/core/reasoning_engine.py` (Observe → Connect → Synthesize → Propose).
- **Proactive Insights**: Hiển thị bảng AI Insights trên DashboardTab (Frontend) giúp nhận đề xuất tự động.
- **Conversation Memory Chain**: AI tự động ghi nhớ 10 lượt hội thoại gần nhất qua bộ đệm ngắn hạn `conversation_memory.py`.

## 3. Các task ĐANG ĐỢI làm (Xem chi tiết tại working.md)
Để biết chính xác bạn cần làm gì tiếp theo, hãy xem [working.md](file:///d:/2nd.brain/working.md). Các nhiệm vụ còn tồn đọng chính bao gồm:
- **(Nặng)** Xây dựng quá trình học hỏi của AI về sở thích người dùng (User Model Evolution).
- **(Nặng)** Xử lý hình ảnh (Image Understanding Pipeline) và xuất Đồ thị từ Sơ đồ (Diagram-to-Knowledge).

## 4. Các files quan trọng cần biết
- [README.md](file:///d:/2nd.brain/README.md): Giải thích chi tiết về thuật toán G-RAG và 3-Tier Indexing.
- [plan.md](file:///d:/2nd.brain/plan.md): Lộ trình nâng cấp tổng thể (Tầm nhìn dài hạn).
- [working.md](file:///d:/2nd.brain/working.md): Bảng phân công các task hiện tại, chia theo độ khó (Light, Medium, Heavy).

## 5. Quy tắc Code (Ponytail / YAGNI)
- Mọi Agent AI phải tuân thủ triết lý YAGNI (You Aren't Gonna Need It). Viết code đơn giản, ngắn gọn nhất.
- Khi làm việc với Database, **TUYỆT ĐỐI KHÔNG** import `get_db_connection` từ `app.db.sqlite`. Luôn import từ `app.db.connection` để tránh phá hỏng cấu trúc Circular Import.
