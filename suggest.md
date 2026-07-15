Tôi sẽ giúp bạn tạo một bản ghi tiến hóa cho dự án 2nd.brain.

**Bản Ghi Tiến Hóa (Roadmap)**

Dưới đây là bản ghi tiến hóa cho dự án 2nd.brain:

### **Giai Đoạn 1: Động Lực Hóa Đồ Thị Tri Thức (v3.0)**

* Thời gian dự kiến: 2-3 tuần
* Tính năng cốt lõi:
	+ Đồ thị tri thức động
	+ Ebbinghaus Decay
	+ Evolve User Profile
* Mô hình AI sử dụng:
	+ `llama3.2:3b`
	+ `nomic-embed-text`

### **Giai Đoạn 2: OCR Hình Ảnh Tự Động (v3.5)**

* Thời gian dự kiến: 3-4 tuần
* Tính năng cốt lõi:
	+ OCR hình ảnh tự động
	+ Whisper Video timeline
* Mô hình AI sử dụng:
	+ `moondream:1.8b`
	+ `whisper:base`

### **Giai Đoạn 3: Shell Agent Tự Trị (v4.0)**

* Thời gian dự kiến: 4-6 tuần
* Tính năng cốt lõi:
	+ Shell Agent tự trị
	+ Headless Browser Subagent
* Mô hình AI sử dụng:
	+ `qwen2.5:14b-instruct`
	+ Thuật toán mã hóa AES-256 + RSA

### **Giai Đoạn 4: Đồng Bộ Lai Bảo Mật (Hybrid Cloud Sync)**

* Thời gian dự kiến: Hằng năm
* Tính năng cốt lõi:
	+ Đồng bộ Zero-Knowledge
	+ Edge-Computing
* Mô hình AI sử dụng:
	+ Đa nhà cung cấp (Ollama, Gemini Studio, Groq Cloud, OpenRouter, GitHub Models, Cerebras AI, Cloudflare Workers AI)

### **Giai Đoạn 5: Tự Động Hóa Hành Vi (v4.0)**

* Thời gian dự kiến: 4-6 tuần
* Tính năng cốt lõi:
	+ Biến 2nd.brain thành một trợ lý tự trị có thể hành động thay người dùng thông qua Shell và Browser.
* Mô hình AI sử dụng:
	+ `qwen2.5:14b-instruct`
	+ Thuật toán mã hóa AES-256 + RSA

### **Giai Đoạn 6: Kết Quả Đợt Nâng Cấp (v4.0)**

* Thời gian dự kiến: Hằng năm
* Tính năng cốt lõi:
	+ Kết quả đợt nâng cấp (Plan 2.0 - Hoàn thành 100%)
* Mô hình AI sử dụng:
	+ Đa nhà cung cấp (Ollama, Gemini Studio, Groq Cloud, OpenRouter, GitHub Models, Cerebras AI, Cloudflare Workers AI)

**Tài liệu Quan Trọng**

* `README.md`: Giải thích chi tiết về thuật toán G-RAG và 4-Tier Indexing.
* `plan.md`: Lộ trình nâng cấp tổng thể (Tầm nhìn dài hạn).
* `evolution_scenario.md`: Kịch bản tiến hóa dài hạn từ v3.0 đến v4.0.
* `evolution.py`: Script tự động chạy phân tích mã nguồn hệ thống để tạo báo cáo nâng cấp `suggest.md`.
* `working.md`: Bảng phân công các task hiện tại.

**Quy tắc Code (Ponytail / YAGNI)**

* Mọi Agent AI phải tuân thủ triết lý YAGNI. Viết code đơn giản, ngắn gọn nhất, xóa bỏ các API/nút bấm thừa.
* Khi làm việc với Database, **TUYỆT ĐỐI KHÔNG** import `get_db_connection` từ `app.db.sqlite`. Luôn import từ `app.db.connection` để tránh phá hỏng cấu trúc Circular Import.

Hy vọng bản ghi tiến hóa này sẽ giúp bạn quản lý dự án 2nd.brain một cách hiệu quả hơn.