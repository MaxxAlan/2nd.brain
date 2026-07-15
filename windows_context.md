# CỬA SỔ NGỮ CẢNH (Context Window) - 2nd.brain v2.0 (Modular Run)

> **LƯU Ý QUAN TRỌNG DÀNH CHO AI**: 
> Bất cứ khi nào bạn bắt đầu một phiên làm việc mới trên dự án này, bạn **PHẢI** đọc nội dung của file này để nắm bắt kiến trúc và tình trạng mới nhất của hệ thống. Không cần đọc toàn bộ mã nguồn nếu không cần thiết.

## 1. Kiến trúc chung & Sandbox
- **Kiến trúc Đa tiến trình Độc lập (Modular Process)**:
  - **Frontend**: React + Vite (Chạy ở cổng 2406). Các components nằm trong `frontend/src/`.
  - **Backend**: FastAPI (Chạy ở cổng 8000). Các API endpoints nằm trong `backend/app/api/endpoints/`.
  - **Trình điều phối ngầm**: double-click [AI-start.vbs](file:///d:/2nd.brain/AI-start.vbs) để tự động khởi chạy ngầm toàn bộ dịch vụ (Ollama, Backend, Frontend). Double-click [exit-AI.bat](file:///d:/2nd.brain/exit-AI.bat) để dọn dẹp các cổng.
  - **Quyền truy cập Shell**: Việc chạy module Python độc lập thay thế cho bundle `.exe` giúp giữ trọn vẹn quyền thực thi shell cho các câu lệnh hệ thống (`opencode`) mà không bị Windows ngăn chặn.
- **Database Kép Sandbox hóa (Cô lập hoàn toàn)**:
  - `C:/Users/HoangManh/.2ndbrain/data/db.sqlite`: Lưu metadata, chunks, knowledge graph, memories. Dùng chế độ WAL.
  - `C:/Users/HoangManh/.2ndbrain/data/lancedb/`: Chứa các vector embeddings (nomic-embed-text).
  - `C:/Users/HoangManh/.2ndbrain/data/subjectXknowledgeBase/`: Thư mục xuất dữ liệu phân cụm chủ đề của T5 (`topics.json`, `topics.md`).

## 2. Kết quả đợt nâng cấp (Plan 2.0 - Hoàn thành 100%)
Dự án đã hoàn thành nâng cấp toàn diện các tính năng của RAG và Động cơ Đồ thị:
- **G-RAG & Xếp hạng lai G-RRF**: Tự động so khớp thực thể, lan truyền kích hoạt đồ thị (Spread Activation) bằng BFS và xếp hạng lai G-RRF kết hợp tần suất và độ mới truy cập file.
- **T5 Topic Clustering (T4)**: Tự động phân cụm chủ đề, lưu trữ kết quả sandbox và nạp liên kết đồ thị tri thức (`belongs_to`). Sửa lỗi trailing slash `/api/topics` gây lỗi 404 cho client.
- **User Model Evolution**: AI tự động học phong cách làm việc, chủ đề quan tâm của người dùng qua lịch sử chat và file access.
- **OCR Fallback**: Hỗ trợ đọc file scan qua mô hình vision `moondream` cục bộ khi parsing PDF lỗi.
- **Code-Aware Chunker**: Phân mảnh code thông minh theo cấu trúc class/function và giữ nguyên các file nhỏ (<4500 ký tự) thay vì cắt vụn.
- **Multi-Provider AI System**: Thay thế các API cứng bằng hệ thống Đa nhà cung cấp (Ollama, Gemini Studio, Groq Cloud, OpenRouter, GitHub Models, Cerebras AI, Cloudflare Workers AI) hỗ trợ chuyển đổi linh hoạt trên giao diện và tự động fallback về Ollama local khi Cloud lỗi.

## 3. Các tệp quan trọng trong hệ thống
- [README.md](file:///d:/2nd.brain/README.md): Giải thích chi tiết về thuật toán G-RAG và 4-Tier Indexing.
- [plan.md](file:///d:/2nd.brain/plan.md): Lộ trình nâng cấp tổng thể (Tầm nhìn dài hạn).
- [evolution_scenario.md](file:///d:/2nd.brain/evolution_scenario.md): Kịch bản tiến hóa dài hạn từ v3.0 đến v4.0.
- [evolution.py](file:///d:/2nd.brain/evolution.py): Script tự động chạy phân tích mã nguồn hệ thống để tạo báo cáo nâng cấp `suggest.md`.
- [working.md](file:///d:/2nd.brain/working.md): Bảng phân công các task hiện tại. Trạng thái: **Đã hoàn thành toàn bộ**.

## 4. Quy tắc Code (Ponytail / YAGNI)
- Mọi Agent AI phải tuân thủ triết lý YAGNI. Viết code đơn giản, ngắn gọn nhất, xóa bỏ các API/nút bấm thừa (ví dụ: nút T4 AI Summarize All đã được xóa bỏ).
- Khi làm việc với Database, **TUYỆT ĐỐI KHÔNG** import `get_db_connection` từ `app.db.sqlite`. Luôn import từ `app.db.connection` để tránh phá hỏng cấu trúc Circular Import.
