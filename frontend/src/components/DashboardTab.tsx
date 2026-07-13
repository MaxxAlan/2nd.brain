import { useState, useEffect } from "react";
import { RefreshCw, AlertTriangle, Lightbulb, X, Play } from "lucide-react";
import type { StatItem, MemoryItem, InsightItem } from "../types";
import { API_BASE } from "../types";
import axios from "axios";

interface DashboardTabProps {
  stats: StatItem | null;
  memoriesList: MemoryItem[];
  onRefresh: () => void;
  onStartChat: (query: string) => void;
  onNavigateToTab: (tab: any) => void;
}

export default function DashboardTab({
  stats,
  memoriesList,
  onRefresh,
  onStartChat,
  onNavigateToTab
}: DashboardTabProps) {
  const errorAlerts = memoriesList.filter((m) => m.type === "error_alert");
  const [insights, setInsights] = useState<InsightItem[]>([]);

  const fetchInsights = async () => {
    try {
      const res = await axios.get(`${API_BASE}/insights`);
      setInsights(res.data);
    } catch (e) {
      console.error("Lỗi khi tải insights:", e);
    }
  };

  useEffect(() => {
    fetchInsights();
  }, []);

  const handleDismissInsight = async (id: number) => {
    try {
      await axios.post(`${API_BASE}/insights/dismiss`, { insight_id: id });
      setInsights(insights.filter(i => i.id !== id));
    } catch (e) {
      console.error(e);
    }
  };

  const handleTriggerReasoning = async () => {
    try {
      await axios.post(`${API_BASE}/insights/run-cycle`);
      alert("Đã bắt đầu chu kỳ suy luận ngầm thành công!");
      setTimeout(fetchInsights, 2000);
    } catch (e) {
      console.error(e);
    }
  };

  const handleActionClick = (insight: InsightItem, action: string) => {
    if (action === "Xem graph") {
      onNavigateToTab("graph");
      return;
    }
    if (action === "Xem timeline") {
      onNavigateToTab("logs");
      return;
    }
    if (action === "Bỏ qua") {
      handleDismissInsight(insight.id);
      return;
    }

    let prompt = "";
    if (action === "Thảo luận") {
      prompt = `Tôi muốn thảo luận về đề xuất: "${insight.title || insight.content}".\nChi tiết: ${insight.content}`;
      if (insight.related_files && insight.related_files.length > 0) {
        prompt += `\nCác file liên quan: ${insight.related_files.join(", ")}`;
      }
    } else if (insight.category === "cluster") {
      if (action === "Tổng hợp thành summary") {
        prompt = `Hãy viết một bài tổng hợp ngắn gọn (summary) về chủ đề nổi bật: "${insight.title || insight.content}".\nDựa trên thông tin và ngữ cảnh từ các file liên quan sau:\n${insight.related_files.map(f => `- ${f}`).join("\n")}`;
      } else {
        prompt = `Tôi muốn thảo luận về chủ đề nổi bật: "${insight.title || insight.content}".\nChi tiết: ${insight.content}\nCác file liên quan: ${insight.related_files.join(", ")}`;
      }
    } else if (insight.category === "missing_link") {
      if (action === "Tạo liên kết") {
        prompt = `Tôi muốn tạo liên kết giữa các tài liệu sau:\n${insight.related_files.map(f => `- ${f}`).join("\n")}\nHãy phân tích và giải thích chi tiết tại sao các file này nên được liên kết và đề xuất nội dung kết nối.`;
      } else if (action === "Xem chi tiết") {
        prompt = `Hãy phân tích chi tiết mối liên hệ và điểm chung giữa các file:\n${insight.related_files.map(f => `- ${f}`).join("\n")}`;
      } else {
        prompt = `Hãy giúp tôi tạo liên kết và thảo luận về các tài liệu sau: ${insight.related_files.join(", ")}`;
      }
    } else if (insight.category === "trend") {
      prompt = `Tôi muốn phân tích xu hướng phát triển tri thức tuần này:\n"${insight.title || insight.content}"\nChi tiết: ${insight.content}`;
    } else {
      prompt = `Tôi muốn thảo luận về đề xuất Insight: "${insight.title || insight.content}"\n${insight.content}`;
    }

    onStartChat(prompt);
  };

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

      {insights.length > 0 && (
        <div className="card fade-in" style={{ borderColor: "var(--color-amber)", backgroundColor: "rgba(245, 158, 11, 0.05)", boxShadow: "0 0 15px rgba(245, 158, 11, 0.1)" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "16px" }}>
            <h2 style={{ color: "#fcd34d", display: "flex", alignItems: "center", gap: "10px", margin: 0 }}>
              <Lightbulb color="var(--color-amber)" /> AI Insights: Đề xuất tự động ({insights.length})
            </h2>
            <button className="btn btn-primary" onClick={handleTriggerReasoning} style={{ padding: "6px 12px", fontSize: "13px" }}>
              <Play size={14} /> Chạy suy luận ngay
            </button>
          </div>
          <p style={{ fontSize: "14px", color: "var(--text-secondary)", marginBottom: "16px" }}>
            Hệ thống phát hiện ra những vấn đề và đề xuất cải tiến sau khi tự động tổng hợp thông tin:
          </p>
          <div style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
            {insights.map((insight) => (
              <div key={insight.id} style={{ backgroundColor: "rgba(255, 255, 255, 0.07)", padding: "16px", borderRadius: "10px", borderLeft: "4px solid var(--color-amber)" }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: "8px" }}>
                  <span className="graph-badge concept" style={{ backgroundColor: "rgba(245, 158, 11, 0.2)", color: "#fcd34d", border: "1px solid rgba(245, 158, 11, 0.3)" }}>
                    {insight.category}
                  </span>
                  <button onClick={() => handleDismissInsight(insight.id)} className="btn" style={{ padding: "4px", backgroundColor: "transparent", border: "none" }} title="Bỏ qua / Đã hiểu">
                    <X size={16} color="var(--text-secondary)" />
                  </button>
                </div>
                {insight.title && (
                  <h3 style={{ fontSize: "15px", fontWeight: "600", color: "#fef08a", marginTop: 0, marginBottom: "8px" }}>
                    {insight.title}
                  </h3>
                )}
                <div style={{ fontSize: "14px", color: "var(--text-primary)", lineHeight: "1.5" }}>
                  {insight.content}
                </div>
                {insight.related_files && insight.related_files.length > 0 && (
                  <div style={{ marginTop: "12px", fontSize: "12px", color: "var(--text-secondary)" }}>
                    <strong>Liên quan: </strong> 
                    {insight.related_files.map(f => (
                      <span key={f} style={{ marginRight: "8px", fontStyle: "italic" }}>{f}</span>
                    ))}
                  </div>
                )}
                <div style={{ display: "flex", flexWrap: "wrap", gap: "8px", marginTop: "12px" }}>
                  {insight.actions && insight.actions.map((action) => (
                    <button
                      key={action}
                      onClick={() => handleActionClick(insight, action)}
                      className="btn"
                      style={{
                        padding: "4px 10px",
                        fontSize: "12px",
                        borderRadius: "6px",
                        backgroundColor: "rgba(245, 158, 11, 0.15)",
                        color: "#fcd34d",
                        border: "1px solid rgba(245, 158, 11, 0.35)",
                        cursor: "pointer",
                        transition: "all 0.2s"
                      }}
                      onMouseEnter={(e) => {
                        e.currentTarget.style.backgroundColor = "rgba(245, 158, 11, 0.3)";
                      }}
                      onMouseLeave={(e) => {
                        e.currentTarget.style.backgroundColor = "rgba(245, 158, 11, 0.15)";
                      }}
                    >
                      {action}
                    </button>
                  ))}
                  <button
                    onClick={() => handleActionClick(insight, "Thảo luận")}
                    className="btn"
                    style={{
                      padding: "4px 10px",
                      fontSize: "12px",
                      borderRadius: "6px",
                      backgroundColor: "rgba(99, 102, 241, 0.15)",
                      color: "#a5b4fc",
                      border: "1px solid rgba(99, 102, 241, 0.35)",
                      cursor: "pointer",
                      transition: "all 0.2s"
                    }}
                    onMouseEnter={(e) => {
                      e.currentTarget.style.backgroundColor = "rgba(99, 102, 241, 0.3)";
                    }}
                    onMouseLeave={(e) => {
                      e.currentTarget.style.backgroundColor = "rgba(99, 102, 241, 0.15)";
                    }}
                  >
                    💬 Thảo luận thêm
                  </button>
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
