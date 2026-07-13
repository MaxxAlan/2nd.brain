import { useState, useEffect } from "react";
import { Plus, Trash, RefreshCw, FileText, Play, Square, Loader } from "lucide-react";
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

      {/* Indexing Control */}
      <div className="card">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "16px" }}>
          <h2>Indexing Pipeline (4-Tier)</h2>
          <div style={{ display: "flex", gap: "8px" }}>
            {!indexing?.running ? (
              <>
                <button className="btn btn-primary" onClick={handleStartIndexing} title="Index all files (Tier 1 to Tier 3)">
                  <Play size={14} /> Index All (T1-T3)
                </button>
                <button className="btn" style={{ background: "var(--color-indigo, #6366f1)", color: "white" }} onClick={handleStartSummarizeAll} title="Generate AI Summary for all files (Tier 4 - Manual)">
                  <Play size={14} /> AI Summarize All (T4)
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
                <Loader size={14} className="spin" /> Đang index: {indexing.current_file || "..."}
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
            Hoàn thành! Đã index {indexing.done} files trong {indexing.elapsed}s
            {indexing.errors > 0 && ` (${indexing.errors} errors)`}
          </div>
        )}

        <div style={{ fontSize: "12px", color: "var(--text-muted)", display: "flex", gap: "16px", flexWrap: "wrap" }}>
          <span><strong>T1</strong> Metadata + Hash + Lang</span>
          <span><strong>T2</strong> Embedding (nomic-embed)</span>
          <span><strong>T3</strong> AI Summary (chỉ file quan trọng)</span>
          <span><strong>T4</strong> AI Summarize All (Tóm tắt tất cả - Thủ công)</span>
        </div>
      </div>

      <div className="card">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "16px" }}>
          <h2>Tất cả Files đã quét ({filesList.length})</h2>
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
