# 2nd.brain — Bảng Phân Công Công Việc Hiện Tại (v2.0)

Bảng này ghi nhận các tác vụ đóng gói, biên dịch và kiểm thử để hoàn thành mục tiêu **Kiến trúc v2.0 hợp nhất (Single Process)**.

---

## 🟢 Tác vụ Biên dịch & Sửa lỗi (Done)
- [x] **Task L1**: Khắc phục các lỗi biên dịch TypeScript của Frontend liên quan đến khai báo kiểu dữ liệu `Tab` và các biến chưa sử dụng.
- [x] **Task L2**: Biên dịch Frontend tĩnh sang thư mục `frontend/dist` (`npm run build`).

## 🟢 Tác vụ Khởi chạy Đa tiến trình Độc lập (Done)
- [x] **Task M1**: Tạo kịch bản khởi chạy ngầm tự động `AI-start.vbs` kết nối `restart-backend.bat` và `restart-frontend.bat` để chạy song song 2 dịch vụ độc lập.
  - **Mô tả**: Tách backend (FastAPI cổng 8000) và frontend (Vite cổng 2406) thành các module chạy độc lập để giữ trọn vẹn quyền thực thi shell (`opencode`) và tránh overhead khi build exe.
  - **Files**: `AI-start.vbs`, `restart-backend.bat`, `restart-frontend.bat`

## 🟢 Tác vụ Kiểm thử & Phê duyệt (Done)
- [x] **Task H1**: Chạy thử `AI-start.vbs` trên môi trường local.
  - **Kết quả**: Cả 2 dịch vụ đã hoạt động ổn định. Backend phản hồi `[]` tại `/api/topics` và Frontend Vite phản hồi thành công `200 OK` tại cổng 2406. Việc lưu trữ dữ liệu sandbox hoàn thành 100%.
