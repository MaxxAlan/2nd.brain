import { useState, useEffect } from "react";
import { Plus, Trash, RefreshCw, FileText, Play, Square, Loader, UploadCloud, Network } from "lucide-react";
import type { FileItem, IndexingState } from "../types";
import { API_BASE, formatBytes } from "../types";
import axios from "axios";

interface FilesTabProps {
  monitoredPaths: string[];
  setMonitoredPaths: React.Dispatch<React.SetStateAction<string[]>>;
  filesList: FileItem[];
  onRefresh: () => void;
}

export default function FilesTab({ monitoredPaths, setMonitoredPaths, filesList, onRefresh }: FilesTabProps) {
  const [newPath, setNewPath] = useState("");
  const [indexing, setIndexing] = useState<IndexingState | null>(null);

  // Upload States
  const [dragActive, setDragActive] = useState(false);
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadStatus, setUploadStatus] = useState<{ type: "success" | "error"; text: string } | null>(null);

  const handleDrag = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") {
      setDragActive(true);
    } else if (e.type === "dragleave") {
      setDragActive(false);
    }
  };

  const handleDrop = async (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      await performUpload(e.dataTransfer.files[0]);
    }
  };

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      await performUpload(e.target.files[0]);
    }
  };

  const performUpload = async (file: File) => {
    setUploading(true);
    setUploadFile(file);
    setUploadStatus(null);
    
    const formData = new FormData();
    formData.append("file", file);
    
    try {
      const res = await axios.post(`${API_BASE}/files/upload`, formData, {
        headers: { "Content-Type": "multipart/form-data" }
      });
      if (res.data.status === "success") {
        setUploadStatus({
          type: "success",
          text: `Tải lên và phân tích thành công: ${file.name}. Đã cập nhật vào cơ sở dữ liệu.`
        });
        onRefresh();
      } else {
        setUploadStatus({
          type: "success",
          text: `Tải lên thành công tệp ${file.name} nhưng xử lý gặp lỗi: ${res.data.message || ""}`
        });
        onRefresh();
      }
    } catch (e: any) {
      console.error(e);
      setUploadStatus({
        type: "error",
        text: `Tải lên thất bại: ${e.response?.data?.detail || e.message}`
      });
    } finally {
      setUploading(false);
    }
  };

  // Fetch initial indexing status on mount
  useEffect(() => {
    const fetchInitialStatus = async () => {
      try {
        const res = await axios.get(`${API_BASE}/indexing/status`);
        if (res.data.running) {
          setIndexing(res.data);
        }
      } catch (e) {
        console.error(e);
      }
    };
    fetchInitialStatus();
  }, []);

  // Poll indexing status if running
  useEffect(() => {
    if (!indexing?.running) return;
    const interval = setInterval(async () => {
      try {
        const res = await axios.get(`${API_BASE}/indexing/status`);
        setIndexing(res.data);
        if (!res.data.running) {
          onRefresh();
        }
      } catch {}
    }, 1000);
    return () => clearInterval(interval);
  }, [indexing?.running]);

  const handleStartIndexing = async () => {
    try {
      const res = await axios.post(`${API_BASE}/indexing/start`);
      if (res.data.status === "started") {
        setIndexing({ running: true, total: 0, done: 0, current_file: "", errors: 0, elapsed: 0 });
      }
    } catch (e) {
      console.error(e);
    }
  };

  const handleStartSummarizeAll = async () => {
    try {
      const res = await axios.post(`${API_BASE}/indexing/summarize-all`);
      if (res.data.status === "started") {
        setIndexing({ running: true, total: 0, done: 0, current_file: "", errors: 0, elapsed: 0 });
      }
    } catch (e) {
      console.error(e);
    }
  };

  const handleStartGenerateTopics = async () => {
    try {
      const res = await axios.post(`${API_BASE}/indexing/generate-topics`);
      if (res.data.status === "started") {
        setIndexing({ running: true, total: 0, done: 0, current_file: "", errors: 0, elapsed: 0 });
      }
    } catch (e) {
      console.error(e);
    }
  };

  const handleStopIndexing = async () => {
    try {
      await axios.post(`${API_BASE}/indexing/stop`);
    } catch (e) {
      console.error(e);
    }
  };

  const handleAddPath = async () => {
    if (!newPath.trim()) return;
    try {
      const res = await axios.post(`${API_BASE}/files/monitored`, { path: newPath.trim() });
      setMonitoredPaths(res.data);
      setNewPath("");
      onRefresh();
    } catch (e) {
      console.error(e);
    }
  };

  const handleRemovePath = async (path: string) => {
    try {
      const res = await axios.delete(`${API_BASE}/files/monitored`, { data: { path } });
      setMonitoredPaths(res.data);
      onRefresh();
    } catch (e) {
      console.error(e);
    }
  };

  const progress = indexing?.total ? Math.round((indexing.done / indexing.total) * 100) : 0;
  
  let etaText = "Đang tính toán...";
  if (indexing?.running && indexing.done > 0 && indexing.elapsed > 0 && indexing.total > indexing.done) {
    const timePerFile = indexing.elapsed / indexing.done;
    const remainingFiles = indexing.total - indexing.done;
    const etaSeconds = Math.round(timePerFile * remainingFiles);
    
    if (etaSeconds > 3600) {
      etaText = `ETA: ${Math.floor(etaSeconds / 3600)}h ${Math.floor((etaSeconds % 3600) / 60)}m`;
    } else if (etaSeconds > 60) {
      etaText = `ETA: ${Math.floor(etaSeconds / 60)}m ${etaSeconds % 60}s`;
    } else {
      etaText = `ETA: ${etaSeconds}s`;
    }
  } else if (indexing && indexing.done === indexing.total && indexing.total > 0) {
    etaText = "Hoàn tất";
  }

  return (
    <div className="fade-in">
      <div className="card">
        <h2>Quản lý thư mục quét (Monitored Paths)</h2>
        <p style={{ color: "var(--text-secondary)", marginBottom: "16px" }}>
          Hệ thống sẽ theo dõi thời gian thực tất cả file trong các thư mục dưới đây (trừ các folder build như `node_modules`, `.git`, `venv`).
        </p>
        <div className="input-group">
          <input
            type="text"
            className="form-input"
            placeholder="Nhập đường dẫn tuyệt đối (Ví dụ: D:\projects\my-app)"
            value={newPath}
            onChange={(e) => setNewPath(e.target.value)}
          />
          <button className="btn btn-primary" onClick={handleAddPath}>
            <Plus size={16} /> Thêm thư mục
          </button>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
          {monitoredPaths.length === 0 ? (
            <div style={{ color: "var(--text-muted)", fontSize: "14px" }}>Chưa có thư mục nào được đăng ký.</div>
          ) : (
            monitoredPaths.map((path, idx) => (
              <div
                key={idx}
                style={{
                  display: "flex", justifyContent: "space-between", alignItems: "center",
                  backgroundColor: "rgba(255, 255, 255, 0.02)", padding: "10px 16px",
                  borderRadius: "8px", border: "1px solid var(--border-color)"
                }}
              >
                <span style={{ fontFamily: "var(--font-mono)", fontSize: "13px" }}>{path}</span>
                <button className="btn btn-danger" onClick={() => handleRemovePath(path)}>
                  <Trash size={14} /> Xoá
                </button>
              </div>
            ))
          )}
        </div>
      </div>

      {/* Upload files */}
      <div className="card">
        <h2>Tải lên Tài liệu / Hình ảnh (Upload File)</h2>
        <p style={{ color: "var(--text-secondary)", marginBottom: "16px" }}>
          Tải tệp tin hoặc ảnh trực tiếp lên hệ thống. Tệp tin sẽ được lưu trong thư mục `uploads/` và được AI xử lý tức thì.
        </p>
        
        {/* Upload status message */}
        {uploadStatus && (
          <div style={{ 
            padding: "12px 16px", 
            borderRadius: "8px", 
            marginBottom: "16px",
            fontSize: "14px",
            backgroundColor: uploadStatus.type === "success" ? "rgba(16,185,129,0.1)" : "rgba(239,68,68,0.1)",
            border: uploadStatus.type === "success" ? "1px solid rgba(16,185,129,0.2)" : "1px solid rgba(239,68,68,0.2)",
            color: uploadStatus.type === "success" ? "#10b981" : "#ef4444"
          }}>
            {uploadStatus.text}
          </div>
        )}

        <div 
          onDragEnter={handleDrag}
          onDragOver={handleDrag}
          onDragLeave={handleDrag}
          onDrop={handleDrop}
          style={{
            border: dragActive ? "2px dashed var(--color-indigo, #6366f1)" : "2px dashed rgba(255,255,255,0.1)",
            borderRadius: "12px",
            backgroundColor: dragActive ? "rgba(99,102,241,0.05)" : "rgba(255,255,255,0.01)",
            padding: "32px 16px",
            textAlign: "center",
            cursor: "pointer",
            position: "relative",
            transition: "all 0.2s ease-in-out",
            transform: dragActive ? "scale(1.01)" : "none",
            boxShadow: dragActive ? "0 0 15px rgba(99,102,241,0.2)" : "none",
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent: "center",
            gap: "12px"
          }}
          onClick={() => document.getElementById("file-upload-input")?.click()}
        >
          <input 
            id="file-upload-input"
            type="file"
            style={{ display: "none" }}
            onChange={handleFileChange}
            accept="image/*,.pdf,.txt,.md,.docx"
          />
          {uploading ? (
            <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: "8px" }}>
              <Loader size={32} className="spin" color="var(--color-indigo)" />
              <span style={{ fontSize: "14px", fontWeight: 600 }}>
                Đang tải lên và xử lý tệp: <span style={{ color: "var(--color-indigo)" }}>{uploadFile?.name}</span>
              </span>
              <span style={{ fontSize: "12px", color: "var(--text-muted)" }}>
                Hệ thống đang chạy AI phân tích/mô tả ảnh và trích xuất embedding...
              </span>
            </div>
          ) : (
            <>
              <div style={{ padding: "12px", borderRadius: "50%", background: "rgba(255,255,255,0.03)" }}>
                <UploadCloud size={28} color="var(--color-indigo, #6366f1)" />
              </div>
              <div>
                <span style={{ fontSize: "15px", fontWeight: 600, display: "block", marginBottom: "4px" }}>
                  Kéo thả tệp tin hoặc nhấn để chọn
                </span>
                <span style={{ fontSize: "12px", color: "var(--text-muted)", display: "block" }}>
                  Hỗ trợ hình ảnh (PNG, JPG, WEBP, GIF) hoặc tài liệu (PDF, TXT, MD, DOCX)
                </span>
              </div>
            </>
          )}
        </div>
      </div>

      {/* Indexing Control */}
      <div className="card">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "16px" }}>
          <h2>Indexing Pipeline (5-Tier)</h2>
          <div style={{ display: "flex", gap: "8px" }}>
            {!indexing?.running ? (
              <>
                <button className="btn btn-primary" onClick={handleStartIndexing} title="Index all files (Tier 1 to Tier 3)">
                  <Play size={14} /> Index All (T1-T3)
                </button>
                <button className="btn" style={{ background: "var(--color-indigo, #6366f1)", color: "white" }} onClick={handleStartSummarizeAll} title="Generate AI Summary for all files (Tier 4 - Manual)">
                  <Play size={14} /> AI Summarize All (T4)
                </button>
                <button className="btn" style={{ background: "#10b981", color: "white" }} onClick={handleStartGenerateTopics} title="AI reads all files and generates topic clusters (Tier 5 - Manual)">
                  <Network size={14} /> Generate Topics (T5)
                </button>
              </>
            ) : (
              <button className="btn btn-danger" onClick={handleStopIndexing}>
                <Square size={14} /> Stop
              </button>
            )}
            <button className="btn" onClick={onRefresh}>
              <RefreshCw size={14} /> Refresh
            </button>
          </div>
        </div>

        {indexing?.running && (
          <div style={{ marginBottom: "16px" }}>
            <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "6px", fontSize: "13px" }}>
              <span style={{ display: "flex", alignItems: "center", gap: "6px" }}>
                <Loader size={14} className="spin" /> Đang xử lý: {indexing.current_file || "..."}
              </span>
              <span>{indexing.done}/{indexing.total} ({progress}%)</span>
            </div>
            <div style={{ background: "rgba(255,255,255,0.05)", borderRadius: "6px", height: "8px", overflow: "hidden" }}>
              <div style={{ width: `${progress}%`, height: "100%", background: "var(--color-indigo)", borderRadius: "6px", transition: "width 0.3s" }} />
            </div>
            <div style={{ display: "flex", justifyContent: "space-between", marginTop: "6px", fontSize: "12px", color: "var(--text-muted)" }}>
              <span style={{ display: "flex", gap: "16px" }}>
                <span>Đã qua: {indexing.elapsed}s</span>
                <span style={{ color: "var(--color-indigo)" }}>{etaText}</span>
              </span>
              {indexing.errors > 0 && <span style={{ color: "var(--color-red)" }}>{indexing.errors} lỗi</span>}
            </div>
          </div>
        )}

        {indexing && !indexing.running && indexing.done > 0 && (
          <div style={{ padding: "10px", background: "rgba(99,102,241,0.1)", borderRadius: "8px", fontSize: "13px", marginBottom: "16px" }}>
            Hoàn thành! Đã quét {indexing.done} files trên disk trong {indexing.elapsed}s
            {indexing.files_in_db != null && ` — ${indexing.files_in_db} files trong DB`}
            {indexing.stale_removed != null && indexing.stale_removed > 0 && ` (đã xóa ${indexing.stale_removed} file cũ)`}
            {indexing.errors > 0 && ` (${indexing.errors} lỗi)`}
          </div>
        )}

        <div style={{ fontSize: "12px", color: "var(--text-muted)", display: "flex", gap: "16px", flexWrap: "wrap" }}>
          <span><strong>T1</strong> Metadata + Hash + Lang</span>
          <span><strong>T2</strong> Embedding (nomic-embed)</span>
          <span><strong>T3</strong> AI Summary (chỉ file quan trọng)</span>
          <span><strong>T4</strong> AI Summarize All (Tóm tắt tất cả - Thủ công)</span>
          <span><strong>T5</strong> Generate Topics (Tạo chủ đề - Thủ công)</span>
        </div>
      </div>

      <div className="card">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "16px" }}>
          <h2>Tất cả Files trong DB ({filesList.length})</h2>
          <button className="btn" onClick={onRefresh}>
            <RefreshCw size={14} /> Refresh
          </button>
        </div>
        <div style={{ maxHeight: "55vh", overflowY: "auto" }}>
          <table className="data-table" style={{ width: "100%" }}>
            <thead>
              <tr>
                <th>Tên File</th>
                <th>Path</th>
                <th>Kích thước</th>
                <th>Sửa đổi lần cuối</th>
                <th>Tóm tắt AI</th>
              </tr>
            </thead>
            <tbody>
              {filesList.map((file) => (
                <tr key={file.id}>
                  <td>
                    <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                      <FileText size={16} color="var(--color-indigo)" />
                      <strong>{file.filename}</strong>
                    </div>
                  </td>
                  <td style={{ fontFamily: "var(--font-mono)", fontSize: "12px" }}>{file.path}</td>
                  <td>{formatBytes(file.size_bytes)}</td>
                  <td>{new Date(file.last_modified).toLocaleDateString("vi-VN")}</td>
                  <td style={{ fontSize: "12px", color: "var(--text-secondary)", maxWidth: "300px", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                    {file.summary || "Đang chờ AI phân tích..."}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
