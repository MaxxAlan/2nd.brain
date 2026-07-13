# BẢN THIẾT KẾ KIẾN TRÚC & LỘ TRÌNH NÂNG CẤP HỆ THỐNG - 2nd.brain v2.0 (PLAN 2.0)

Kế hoạch này vạch ra lộ trình nâng cấp toàn diện dự án **2nd.brain** từ phiên bản hiện tại (v0.0.1/v1.x rời rạc) lên phiên bản **v2.0**. Mục tiêu cốt lõi là chuyển đổi ứng dụng từ mô hình chạy nhiều tiến trình độc lập thành một **Ứng dụng Nhất hợp nhất (Unified Application)** chạy local-first, đồng thời biến mạng lưới đồ thị tri thức (Knowledge Graph) hiện tại từ mục đích "hiển thị trực quan" thành một động cơ tìm kiếm thực tế: **Graph-Augmented RAG (G-RAG)**.

---

## 🎯 So sánh Kiến trúc: v1.x vs v2.0

| Tiêu chí | Kiến trúc v1.x (Hiện tại) | Kiến trúc v2.0 (Mới) |
| :--- | :--- | :--- |
| **Số lượng Tiến trình** | 3 tiến trình tách biệt (FastAPI, Vite Dev, Ollama) | **1 tiến trình hợp nhất** duy nhất (FastAPI serve cả API + UI) + 1 tiến trình Ollama chạy ẩn |
| **Cách thức Khởi động** | Chạy tệp `.bat` / `.vbs` phức tạp để gọi song song các cổng | Click đúp tệp **`2ndBrain.exe`** duy nhất chạy ẩn dưới Khay hệ thống (System Tray) |
| **Quản lý Cổng Mạng** | Port `8000` (Backend API) và Port `2406` (Frontend UI) | **Duy nhất một cổng `8000`** phục vụ cả API và tài nguyên tĩnh |
| **Tiêu tốn Tài nguyên** | Cao (chạy thêm máy chủ Node.js phát triển ở Production) | Cực thấp (FastAPI serve tài nguyên web tĩnh cực nhanh) |
| **Cấu hình Trình AI** | Người dùng tự tải Ollama và dùng lệnh terminal để pull mô hình | Tự động quét cổng, **tự khởi chạy Ollama** và tự động tải mô hình qua API ngầm kèm UI hiển thị tiến độ |
| **Bản đồ Tri thức** | Chỉ hiển thị đồ thị 2D/3D đẹp mắt, không tham gia vào luồng QA | **G-RAG (Graph-Augmented RAG)**: Tích hợp cấu trúc đồ thị vào truy xuất context |
| **Lưu trữ Dữ liệu** | Lưu rải rác ngay tại thư mục dự án, dễ mất dữ liệu hoặc xung đột | Cô lập dữ liệu hoàn toàn trong thư mục **`%USERPROFILE%/.2ndbrain/`** |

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
   * Viết api endpoint `/api/ai/pull-progress` sử dụng Server-Sent Events (SSE) để truyền trạng thái tải mô hình về giao diện Frontend.
   * Gọi API `/api/pull` của Ollama với tham số `"stream": true` để bắt dòng dữ liệu tải (gồm số bytes đã tải và tổng số bytes) và map trực tiếp sang tiến trình UI.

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
* **Hệ số suy giảm (Decay Factor)**: $0.6$ cho mỗi bước nhảy (hop).
* **Mức kích hoạt tối thiểu (Min Activation)**: $0.05$ (để dừng lan truyền sớm, tránh lặp vô hạn).
* **Hop tối đa**: $4$ bước nhảy.
* Các cạnh `defines_class`, `imports`, `belongs_to` được nhân thêm trọng số bonus (ví dụ: `imports` nhân $1.05$, `is_a` nhân $1.2$).
* Kết quả trả về danh sách các tệp tin hoặc khái niệm có mức kích hoạt cao nhất.

#### Giai đoạn C: Làm giàu bối cảnh (Context Enrichment)
Nếu thuật toán tìm thấy một tệp liên đới có mức kích hoạt cao (ví dụ: `config.py` liên quan mật thiết đến lỗi khởi tạo cơ sở dữ liệu), hệ thống sẽ chủ động truy xuất các chunk nội dung quan trọng nhất của tệp đó, ngay cả khi nội dung của tệp đó không chứa các từ khóa trùng khớp chính xác với câu hỏi của người dùng.

#### Giai đoạn D: Công thức Xếp hạng lai Graph-RRF (G-RRF)
Tích hợp trực tiếp điểm kích hoạt đồ thị vào công thức xếp hạng Reciprocal Rank Fusion (RRF):

$$Score_{G-RRF}(d) = \frac{W_{keyword}}{k + Rank_{keyword}(d)} + \frac{W_{vector}}{k + Rank_{vector}(d)} + W_{graph} \cdot Activation_{graph}(d)$$

Trong đó:
* $k = 60$ (hằng số làm mịn RRF).
* $Rank_{keyword}(d)$ là thứ hạng trong kết quả tìm kiếm SQLite FTS5.
* $Rank_{vector}(d)$ là thứ hạng trong kết quả tìm kiếm LanceDB Vector.
* $Activation_{graph}(d)$ là mức độ kích hoạt nhận được từ thuật toán `Spread Activation` (giá trị từ $0.0$ đến $1.0$).
* $W_{keyword}, W_{vector}, W_{graph}$ lần lượt là các hệ số điều chỉnh trọng số (mặc định: $1.0, 1.2, 1.5$).

---

## 📦 Trụ cột Nâng cấp 4: Đóng gói Đơn tệp (Single Executable Bundle)

Sử dụng `PyInstaller` để đóng gói toàn bộ Backend Python, cơ sở dữ liệu và thư mục web tĩnh `frontend/dist` thành một tệp thực thi duy nhất `2ndBrain.exe`.

### 1. File cấu hình PyInstaller spec mẫu (`2ndbrain.spec`):

```python
# -*- mode: python ; coding: utf-8 -*-
import sys
import os
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

block_cipher = None

# Gom toàn bộ module phụ thuộc
hidden_imports = collect_submodules('lancedb') + collect_submodules('fastapi') + [
    'uvicorn', 'sqlite3', 'httpx', 'jinja2', 'watchdog'
]

# Nạp file giao diện tĩnh vào bundle
added_data = [
    ('../../frontend/dist', 'frontend/dist'),
    ('../../backend/app/db/migrations', 'app/db/migrations'), # nếu có migrations sql
]

a = Analysis(
    ['../../backend/run.py'], # File entrypoint khởi chạy FastAPI uvicorn
    pathex=[],
    binaries=[],
    datas=added_data,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='2ndBrain',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True, # Nén file exe giảm dung lượng
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False, # ❌ Tắt màn hình CMD đen khi chạy app
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='../../assets/logo.ico' # Icon ứng dụng
)
```

---

## 🗺️ Lộ trình Triển khai chi tiết (v2.0 Roadmap)

```
┌────────────────────────────────────────────────────────┐
│  Phase 1: Chuẩn bị & Hợp nhất Frontend                 │  (Tuần 1)
│  └─ Build static web & Cấu hình static mount FastAPI   │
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
│  Phase 4: Đóng gói & Kiểm thử                         │  (Tuần 4)
│  ├─ Viết Spec file & Chạy PyInstaller kiểm tra DLL     │
│  └─ Đóng gói bản cài đặt và test trên máy tính sạch   │
└────────────────────────────────────────────────────────┘
```

---

## 📈 Kết quả Kỳ vọng & Chỉ số Đo lường

1. **Thời gian cài đặt**: Giảm từ **15 phút** (cài đặt môi trường thủ công) xuống còn **dưới 1 phút** (chỉ cần chạy file cài đặt tự động).
2. **Tỷ lệ bộ nhớ tiêu thụ**: Tiết kiệm hơn **200MB RAM** do loại bỏ tiến trình phát triển Node.js.
3. **Độ chính xác của RAG (QA Accuracy)**: Tăng **30%** khả năng kết nối ngữ cảnh kiến trúc hệ thống nhờ tích hợp G-RAG, giải quyết triệt để vấn đề trả lời thiếu thông tin liên đới của các file code.
4. **Trải nghiệm UI/UX**: Đạt mức **Zero-Configuration** – Mở ứng dụng là hệ thống tự khởi chạy toàn bộ dịch vụ AI ngầm và sẵn sàng tương tác ngay lập tức.
