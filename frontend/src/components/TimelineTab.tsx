import { formatBytes } from "../types";

interface TimelineTabProps {
  timelineFiles: any[];
}

export default function TimelineTab({ timelineFiles }: TimelineTabProps) {
  return (
    <div className="fade-in">
      <div className="card">
        <h2 style={{ marginBottom: "20px" }}>Timeline Hoạt Động Cục Bộ</h2>
        <div className="timeline-container">
          {timelineFiles.map((file, idx) => (
            <div className="timeline-item" key={idx}>
              <div className="timeline-dot"></div>
              <div className="timeline-content">
                <h4>Đã quét / cập nhật {file.filename}</h4>
                <div className="timeline-time">
                  Sửa đổi: {new Date(file.last_modified * 1000).toLocaleString("vi-VN")}
                </div>
                <div className="timeline-meta">
                  Kích thước: {formatBytes(file.size_bytes)} | Định dạng: {file.extension}
                  <br />
                  Path: {file.path}
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
