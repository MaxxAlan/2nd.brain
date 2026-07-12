# KẾ HOẠCH TINH GỌN & ĐÓNG GÓI DỰ ÁN THÀNH 1 ỨNG DỤNG DUY NHẤT (UNIFIED APP ROADMAP)

Mục tiêu cốt lõi của phiên bản **2nd.brain v3.0** là hợp nhất toàn bộ dịch vụ rời rạc (Frontend dev server, Backend API server, Watcher daemon) thành **một ứng dụng phân phối duy nhất (Unified Application)**. Điều này giúp loại bỏ sự cồng kềnh khi khởi chạy, tối ưu tài nguyên phần cứng và đơn giản hóa quy trình cài đặt cho người dùng cuối.

---

## 🎯 Mục tiêu Kiến trúc Tinh gọn

1. **Hợp nhất tiến trình (Single-Process Server)**:
   * Loại bỏ máy chủ phát triển Vite (`npm run dev`) ở môi trường Production.
   * Biên dịch (Build) toàn bộ Frontend React thành tài liệu tĩnh và nhúng trực tiếp vào FastAPI thông qua cơ chế `StaticFiles`.
   * Toàn bộ ứng dụng sẽ chỉ chạy duy nhất trên một cổng mạng (`http://127.0.0.1:8000`).

2. **Đóng gói Đơn tệp (Single Executable Bundle)**:
   * Sử dụng `PyInstaller` (hoặc `Tauri` để bọc giao diện) nhằm đóng gói toàn bộ Backend Python, môi trường chạy, và giao diện web tĩnh thành một tệp thực thi duy nhất: `2ndBrain.exe`.
   * Tự động khởi tạo thư mục lưu trữ dữ liệu tại thư mục của người dùng (`%USERPROFILE%/.2ndbrain/`) để đảm bảo tính độc lập và di động.

3. **Cấu hình AI Tự động (Auto-provisioning AI Engine)**:
   * Ứng dụng tự động phát hiện tình trạng của dịch vụ Ollama cục bộ.
   * Tự động tải xuống các mô hình cần thiết (`nomic-embed-text` và `llama3.2:3b`) qua API nếu chưa có và hiển thị tiến trình trực tiếp lên UI (thay vì bắt người dùng gõ lệnh thủ công).

---

## 🗺️ Lộ trình Triển khai chi tiết

### 📍 Bước 1: Hợp nhất Giao diện Tĩnh vào FastAPI Backend
* **Mục tiêu**: Serve giao diện trực tiếp từ Backend.
* **Chi tiết kỹ thuật**:
  1. Biên dịch Frontend: `cd frontend && npm run build` -> sinh ra thư mục thành phẩm `frontend/dist`.
  2. Cấu hình FastAPI nhúng tài liệu tĩnh:
     Sửa đổi file [main.py](file:///d:/2nd.brain/backend/app/main.py):
     ```python
     from fastapi.staticfiles import StaticFiles
     from fastapi.responses import FileResponse
     import os

     # Mount thư mục assets tĩnh (JS, CSS, Images)
     dist_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../frontend/dist"))
     
     if os.path.exists(dist_path):
         app.mount("/assets", StaticFiles(directory=os.path.join(dist_path, "assets")), name="assets")

         # Hướng tất cả các routes của Single Page App (SPA) về file index.html chính
         @app.get("/{catchall:path}")
         async def read_index(catchall: str):
             # Bỏ qua các đường dẫn API hệ thống
             if catchall.startswith("api/") or catchall.startswith("docs") or catchall.startswith("openapi.json"):
                 pass 
             return FileResponse(os.path.join(dist_path, "index.html"))
     ```

### 📍 Bước 2: Tự động hóa Khởi động & Cấu hình AI Cục bộ
* **Mục tiêu**: Người dùng chỉ cần mở app, hệ thống tự lo phần AI.
* **Chi tiết kỹ thuật**:
  1. **Ollama Auto-Start**:
     Trong Lifespan startup của FastAPI, kiểm tra cổng `11434`. Nếu không phản hồi, backend tự thực thi lệnh chạy ngầm Ollama:
     ```python
     import subprocess
     import httpx
     
     try:
         async with httpx.AsyncClient() as client:
             await client.get("http://localhost:11434/api/tags")
     except httpx.ConnectError:
         # Khởi chạy ngầm không hiển thị cửa sổ console
         subprocess.Popen(["ollama", "serve"], creationflags=subprocess.CREATE_NO_WINDOW)
     ```
  2. **Model Auto-Pull**:
     Gửi yêu cầu tải mô hình ngầm thông qua API của Ollama:
     ```python
     async def pull_model_if_missing(model_name: str):
         async with httpx.AsyncClient() as client:
             r = await client.post("http://localhost:11434/api/pull", json={"name": model_name, "stream": False})
             # Đăng ký trạng thái tải lên giao diện UI để người dùng theo dõi
     ```

### 📍 Bước 3: Di động hóa Dữ liệu (State Portability)
* **Mục tiêu**: Cô lập dữ liệu hệ thống khỏi thư mục cài đặt app.
* **Chi tiết kỹ thuật**:
  1. Thiết lập thư mục gốc lưu trữ tại thư mục Home của người dùng:
     ```python
     # backend/app/config.py
     import os
     from pathlib import Path

     USER_HOME = Path(os.environ.get("USERPROFILE") or os.path.expanduser("~"))
     APP_DATA_DIR = USER_HOME / ".2ndbrain"
     
     # Tự động khởi tạo cấu trúc thư mục
     os.makedirs(APP_DATA_DIR / "data" / "service", exist_ok=True)
     os.makedirs(APP_DATA_DIR / "data" / "logs", exist_ok=True)
     os.makedirs(APP_DATA_DIR / "data" / "lancedb", exist_ok=True)
     
     DATABASE_URL = f"sqlite:///{APP_DATA_DIR}/data/db.sqlite"
     LANCEDB_URI = str(APP_DATA_DIR / "data" / "lancedb")
     ```

### 📍 Bước 4: Đóng gói thành tệp `.exe` duy nhất bằng PyInstaller
* **Mục tiêu**: Đóng gói không cần cài đặt Python.
* **Chi tiết kỹ thuật**:
  1. Viết cấu hình `2ndbrain.spec` để chỉ định PyInstaller nén kèm cả thư mục `frontend/dist` tĩnh và các file dll/so cần thiết của SQLite, LanceDB.
  2. Thực thi lệnh build:
     ```bash
     pyinstaller --clean --noconsole --name="2ndBrain" --add-data="frontend/dist;frontend/dist" backend/run.py
     ```
  3. Thành phẩm trả ra sẽ là thư mục chứa tệp `2ndBrain.exe`. Người dùng chỉ cần click đúp là giao diện UI React tự mở ra (serve trực tiếp từ file exe thông qua Webview hoặc cổng local 8000).

---

## 📈 Lợi ích của Kiến trúc Mới

| Chỉ số so sánh | Kiến trúc rời rạc cũ (v2.0) | Kiến trúc Tinh gọn mới (v3.0) |
|----------------|----------------------------|-------------------------------|
| **Số lượng cửa sổ** | 3 cửa sổ (Ollama, Backend CMD, Frontend CMD) | 0 (Chạy hoàn toàn ẩn trong khay hệ thống) |
| **Cách khởi động** | Chạy file Batch `.bat` phức tạp | Click đúp tệp `.exe` duy nhất |
| **Tiêu tốn tài nguyên** | Cao (Chạy thêm Node.js dev server để serve UI) | Cực thấp (Chỉ chạy 1 tiến trình Python phục vụ cả API + UI) |
| **Quản lý Cổng mạng** | Phức tạp (Yêu cầu mở song song cổng 2406 và 8000) | Đơn giản (Chỉ sử dụng duy nhất một cổng 8000) |
| **Khả năng cập nhật** | Dễ mất dữ liệu cũ nếu chép đè thư mục | An toàn tuyệt đối vì dữ liệu lưu biệt lập tại `%USERPROFILE%/.2ndbrain` |
