import { useState } from "react";
import { Trash } from "lucide-react";
import type { MemoryItem } from "../types";
import { API_BASE } from "../types";
import axios from "axios";

interface DecisionTabProps {
  memoriesList: MemoryItem[];
  onRefresh: () => void;
}

export default function DecisionTab({ memoriesList, onRefresh }: DecisionTabProps) {
  const decisionMemories = memoriesList.filter((m) => m.type === "decision_memory");
  const [expandedDecisionId, setExpandedDecisionId] = useState<number | null>(null);
  const [decisionForm, setDecisionForm] = useState({
    title: "", problem: "", alternatives: "", reason: "", result: "", reflection: ""
  });
  const [decisionStatus, setDecisionStatus] = useState("");

  const handleSaveDecision = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!decisionForm.title.trim()) return;
    try {
      await axios.post(`${API_BASE}/search/memorize`, {
        key: decisionForm.title,
        value: JSON.stringify(decisionForm),
        type: "decision_memory"
      });
      setDecisionStatus("Đã lưu thành công!");
      setDecisionForm({ title: "", problem: "", alternatives: "", reason: "", result: "", reflection: "" });
      onRefresh();
      setTimeout(() => setDecisionStatus(""), 3000);
    } catch (e) {
      setDecisionStatus("Lỗi khi lưu.");
      console.error(e);
    }
  };

  const handleDeleteMemory = async (id: number) => {
    try {
      await axios.delete(`${API_BASE}/search/memories/${id}`);
      onRefresh();
    } catch (e) { console.error(e); }
  };

  return (
    <div className="fade-in" style={{ display: "grid", gridTemplateColumns: "1.2fr 1fr", gap: "24px" }}>
      <div className="card" style={{ height: "fit-content" }}>
        <h2>Ghi nhận Quyết định mới (Decision Logging)</h2>
        <p style={{ color: "var(--text-secondary)", marginBottom: "20px" }}>
          Lưu lại **quá trình tư duy** của bạn để AI hiểu sâu sắc lý do thiết kế hệ thống.
        </p>
        <form onSubmit={handleSaveDecision} style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
          {[
            { label: "Tên quyết định / Tiêu đề", field: "title", placeholder: "Ví dụ: Chọn Firebase thay vì Supabase cho dự án A", type: "input" },
            { label: "1. Vấn đề cần giải quyết (Problem)", field: "problem", placeholder: "Mô tả bài toán hoặc nhu cầu...", type: "textarea" },
            { label: "2. Các phương án đã cân nhắc (Alternatives)", field: "alternatives", placeholder: "Phương án A, Phương án B...", type: "textarea" },
            { label: "3. Vì sao chọn phương án cuối cùng? (Reason)", field: "reason", placeholder: "Ưu điểm, chi phí, giới hạn kỹ thuật...", type: "textarea" },
            { label: "4. Kết quả thực tế (Result)", field: "result", placeholder: "Hệ thống chạy mượt, phát sinh chi phí...", type: "textarea" },
            { label: "5. Rút kinh nghiệm lần sau (Reflection)", field: "reflection", placeholder: "Nếu làm lại thì sẽ đổi điều gì...", type: "textarea" },
          ].map(({ label, field, placeholder, type }) => (
            <div key={field}>
              <label style={{ display: "block", marginBottom: "4px", fontWeight: "600" }}>{label}</label>
              {type === "input" ? (
                <input
                  type="text" className="form-input" style={{ width: "100%" }}
                  value={(decisionForm as any)[field]}
                  onChange={(e) => setDecisionForm((p) => ({ ...p, [field]: e.target.value }))}
                  placeholder={placeholder} required
                />
              ) : (
                <textarea
                  className="form-input" style={{ width: "100%", height: "80px", resize: "vertical" }}
                  value={(decisionForm as any)[field]}
                  onChange={(e) => setDecisionForm((p) => ({ ...p, [field]: e.target.value }))}
                  placeholder={placeholder}
                />
              )}
            </div>
          ))}
          <div style={{ display: "flex", alignItems: "center", gap: "12px", marginTop: "8px" }}>
            <button type="submit" className="btn btn-primary">Lưu Quyết Định</button>
            {decisionStatus && <span style={{ fontSize: "14px", color: "var(--color-cyan)" }}>{decisionStatus}</span>}
          </div>
        </form>
      </div>

      <div className="card" style={{ height: "fit-content", maxHeight: "85vh", overflowY: "auto" }}>
        <h2>Lịch sử Quyết định ({decisionMemories.length})</h2>
        <p style={{ color: "var(--text-secondary)", marginBottom: "16px" }}>
          Bản lưu trữ quá trình tư duy của bạn. AI sẽ tự động đọc lại các bản này để phản hồi khi cần.
        </p>
        <div style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
          {decisionMemories.length === 0 ? (
            <div style={{ color: "var(--text-muted)", fontSize: "14px" }}>Chưa ghi nhận quyết định nào.</div>
          ) : (
            decisionMemories.map((mem) => {
              const isExpanded = expandedDecisionId === mem.id;
              return (
                <div key={mem.id} style={{
                  backgroundColor: "rgba(255, 255, 255, 0.01)", border: "1px solid var(--border-color)",
                  borderRadius: "10px", padding: "16px", transition: "all var(--transition-fast)"
                }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                    <h4
                      style={{ fontSize: "15px", fontWeight: "700", color: "#a5b4fc", cursor: "pointer" }}
                      onClick={() => setExpandedDecisionId(isExpanded ? null : mem.id)}
                    >{mem.key}</h4>
                    <div style={{ display: "flex", gap: "8px" }}>
                      <button className="btn" style={{ padding: "4px 8px", fontSize: "11px" }}
                        onClick={() => setExpandedDecisionId(isExpanded ? null : mem.id)}>
                        {isExpanded ? "Thu gọn" : "Xem chi tiết"}
                      </button>
                      <button className="btn btn-danger" style={{ padding: "4px 8px" }}
                        onClick={() => handleDeleteMemory(mem.id)}>
                        <Trash size={11} />
                      </button>
                    </div>
                  </div>
                  {isExpanded && (
                    <div style={{ marginTop: "12px", fontSize: "13px", color: "var(--text-secondary)", lineHeight: "1.6" }}>
                      <pre style={{
                        fontFamily: "var(--font-mono)", fontSize: "11px", backgroundColor: "rgba(0,0,0,0.3)",
                        padding: "12px", borderRadius: "8px", whiteSpace: "pre-wrap", wordBreak: "break-word"
                      }}>
                        {(() => { try { return JSON.stringify(JSON.parse(mem.value), null, 2); } catch { return mem.value; } })()}
                      </pre>
                    </div>
                  )}
                </div>
              );
            })
          )}
        </div>
      </div>
    </div>
  );
}
