import { RefreshCw, AlertTriangle } from "lucide-react";
import type { StatItem, MemoryItem } from "../types";
import { API_BASE } from "../types";
import axios from "axios";

interface DashboardTabProps {
  stats: StatItem | null;
  memoriesList: MemoryItem[];
  onRefresh: () => void;
}

export default function DashboardTab({ stats, memoriesList, onRefresh }: DashboardTabProps) {
  const errorAlerts = memoriesList.filter((m) => m.type === "error_alert");

  const handleTriggerScan = async () => {
    try {
      await axios.post(`${API_BASE}/files/scan`);
      alert("Quá trình quét và chỉ mục dữ liệu đã bắt đầu chạy ngầm!");
      setTimeout(onRefresh, 2000);
    } catch (e) {
      console.error(e);
    }
  };

  return (
    <div className="fade-in">
      {errorAlerts.length > 0 && (
        <div
          className="card fade-in"
          style={{
            borderColor: "var(--color-rose)",
            backgroundColor: "rgba(244, 63, 94, 0.04)",
            boxShadow: "0 0 15px rgba(244, 63, 94, 0.15)"
          }}
        >
          <h2 style={{ color: "#fda4af", display: "flex", alignItems: "center", gap: "10px", marginBottom: "12px" }}>
            <AlertTriangle color="var(--color-rose)" /> Báo động: Phát hiện lỗi trong logs!
          </h2>
          <p style={{ fontSize: "14px", color: "var(--text-secondary)", marginBottom: "16px" }}>
            Tác tử giám sát đã quét thấy lỗi mới trong file log dự án và tự động truy vấn giải pháp gợi ý:
          </p>
          <div style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
            {errorAlerts.map((err) => (
              <div
                key={err.id}
                style={{
                  backgroundColor: "rgba(0, 0, 0, 0.3)",
                  padding: "16px",
                  borderRadius: "10px",
                  borderLeft: "4px solid var(--color-rose)"
                }}
              >
                <p style={{ fontWeight: "700", color: "#fecaca", fontSize: "13px", fontFamily: "var(--font-mono)" }}>
                  {err.key}
                </p>
                <div style={{ marginTop: "10px", fontSize: "13px", color: "var(--text-primary)" }}>
                  <strong>Giải pháp gợi ý:</strong>
                  <p style={{ marginTop: "4px" }}>{err.value}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="dashboard-grid">
        <div className="card stat-card">
          <div className="stat-icon" style={{ backgroundColor: "var(--color-indigo)" }}>
            <span style={{ fontSize: "24px" }}>📄</span>
          </div>
          <div className="stat-info">
            <h3>Tổng File</h3>
            <p>{stats?.files_count || 0}</p>
          </div>
        </div>
        <div className="card stat-card">
          <div className="stat-icon" style={{ backgroundColor: "var(--color-cyan)" }}>
            <span style={{ fontSize: "24px" }}>📦</span>
          </div>
          <div className="stat-info">
            <h3>Text Chunks</h3>
            <p>{stats?.chunks_count || 0}</p>
          </div>
        </div>
        <div className="card stat-card">
          <div className="stat-icon" style={{ backgroundColor: "var(--color-emerald)" }}>
            <span style={{ fontSize: "24px" }}>🧠</span>
          </div>
          <div className="stat-info">
            <h3>Knowledge Projects</h3>
            <p>{stats?.projects_count || 0}</p>
          </div>
        </div>
        <div className="card stat-card">
          <div className="stat-icon" style={{ backgroundColor: "var(--color-rose)" }}>
            <span style={{ fontSize: "24px" }}>🤖</span>
          </div>
          <div className="stat-info">
            <h3>Ollama Status</h3>
            <p style={{ color: stats?.ollama.status === "online" ? "var(--color-emerald)" : "var(--color-rose)" }}>
              {stats?.ollama.status === "online" ? "Online" : "Offline"}
            </p>
          </div>
        </div>
      </div>

      <div className="card">
        <h2 style={{ marginBottom: "16px" }}>Định dạng File đang quét</h2>
        <div style={{ display: "flex", flexWrap: "wrap", gap: "10px", marginBottom: "16px" }}>
          {stats?.extensions && Object.entries(stats.extensions).map(([ext, count]) => (
            <span key={ext} className="graph-badge file">
              {ext} ({count})
            </span>
          ))}
        </div>
        <div style={{ display: "flex", gap: "10px" }}>
          <button className="btn btn-primary" onClick={handleTriggerScan}>
            <RefreshCw size={16} /> Quét lại & Đồng bộ (Manual Scan)
          </button>
          <button className="btn" onClick={onRefresh}>
            <RefreshCw size={16} /> Refresh Stats
          </button>
        </div>
      </div>
    </div>
  );
}
