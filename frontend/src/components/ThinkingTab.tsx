import { useState } from "react";
import { Brain, Trash, Sparkles, Clipboard, Copy, Check } from "lucide-react";
import type { MemoryItem } from "../types";
import { API_BASE } from "../types";
import axios from "axios";

const PROFILE_TEMPLATE = `Phân tích prompt sau của tôi và trích xuất hồ sơ tư duy của tôi dưới dạng JSON. Trả về JSON duy nhất, không giải thích, không markdown fences:

{
  "thinking_style": "phong cách tư duy",
  "response_preference": "tôi thích AI trả lời thế nào",
  "personality_traits": ["tính cách 1", "tính cách 2"],
  "domain_expertise": ["lĩnh vực 1", "lĩnh vực 2"],
  "language_style": "cách tôi giao tiếp",
  "problem_solving_approach": "cách tôi giải quyết vấn đề",
  "key_patterns": ["pattern 1", "pattern 2"],
  "summary": "tóm tắt hồ sơ tư duy"
}

Prompt của tôi:
---
{dán prompt của bạn vào đây}
---`;

interface ThinkingTabProps {
  memoriesList: MemoryItem[];
  onRefresh: () => void;
}

export default function ThinkingTab({ memoriesList, onRefresh }: ThinkingTabProps) {
  const profiles = memoriesList.filter((m) => m.type === "thinking_profile");
  const [expandedId, setExpandedId] = useState<number | null>(null);
  const [rawPrompt, setRawPrompt] = useState("");
  const [source, setSource] = useState("ChatGPT");
  const [analyzing, setAnalyzing] = useState(false);
  const [result, setResult] = useState<any>(null);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);

  const handleAnalyze = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!rawPrompt.trim()) return;
    // Warn if placeholder not replaced
    if (rawPrompt.includes("{dán prompt của bạn vào đây}") || rawPrompt.includes("{your prompt here}")) {
      setError("Hãy thay thế {dán prompt của bạn vào đây} bằng prompt thật!");
      return;
    }
    setAnalyzing(true);
    setResult(null);
    setError("");
    try {
      const res = await axios.post(`${API_BASE}/search/analyze-prompt`, {
        raw_prompt: rawPrompt,
        source,
      });
      setResult(res.data.profile);
      setRawPrompt("");
      onRefresh();
    } catch (err: any) {
      setError(err?.response?.data?.detail || "Lỗi khi phân tích prompt.");
    } finally {
      setAnalyzing(false);
    }
  };

  const handleDelete = async (id: number) => {
    try {
      await axios.delete(`${API_BASE}/search/memories/${id}`);
      onRefresh();
    } catch (e) { console.error(e); }
  };

  const handlePaste = async () => {
    try {
      const text = await navigator.clipboard.readText();
      setRawPrompt(text);
    } catch { /* clipboard denied */ }
  };

  const handleCopyTemplate = async () => {
    try {
      await navigator.clipboard.writeText(PROFILE_TEMPLATE);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch { /* clipboard denied */ }
  };

  return (
    <div className="fade-in" style={{ display: "grid", gridTemplateColumns: "1.2fr 1fr", gap: "24px" }}>
      {/* Left: Input form */}
      <div className="card" style={{ height: "fit-content" }}>
        <h2 style={{ display: "flex", alignItems: "center", gap: "8px" }}>
          <Brain size={20} /> Cập nhật Tư duy
        </h2>
        <p style={{ color: "var(--text-secondary)", marginBottom: "16px", fontSize: "14px" }}>
          Paste prompt bạn từng dùng với AI online → hệ thống sẽ phân tích phong cách tư duy,
          sở thích trả lời và lưu lại để AIlocal học theo bạn.
        </p>

        <div style={{ marginBottom: "16px" }}>
          <label style={{ display: "block", marginBottom: "8px", fontWeight: "600", fontSize: "14px" }}>
            Bước 1: Copy prompt mẫu
          </label>
          <button type="button" className="btn" onClick={handleCopyTemplate}
            style={{ display: "flex", alignItems: "center", gap: "6px", fontSize: "13px" }}>
            {copied ? <><Check size={14} /> Đã copy!</> : <><Copy size={14} /> Copy prompt</>}
          </button>
          <p style={{ color: "var(--text-muted)", fontSize: "12px", marginTop: "8px", lineHeight: "1.5" }}>
            1. Copy prompt → dán vào ChatGPT/Gemini/Claude<br />
            2. Thay <code style={{ background: "rgba(99,102,241,0.15)", padding: "1px 4px", borderRadius: "3px" }}>{"{dán prompt của bạn vào đây}"}</code> bằng prompt thật<br />
            3. Copy JSON kết quả → dán vào ô bên dưới
          </p>
        </div>

        <form onSubmit={handleAnalyze} style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
          <div>
            <label style={{ display: "block", marginBottom: "4px", fontWeight: "600", fontSize: "14px" }}>
              Nguồn AI
            </label>
            <select
              className="form-input"
              value={source}
              onChange={(e) => setSource(e.target.value)}
              style={{ width: "100%" }}
            >
              <option>ChatGPT</option>
              <option>Gemini</option>
              <option>Claude</option>
              <option>DeepSeek</option>
              <option>Mistral</option>
              <option>Khác</option>
            </select>
          </div>

          <div>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "4px" }}>
              <label style={{ fontWeight: "600", fontSize: "14px" }}>Prompt đã dùng</label>
              <button type="button" className="btn" onClick={handlePaste}
                style={{ padding: "2px 8px", fontSize: "12px", display: "flex", alignItems: "center", gap: "4px" }}>
                <Clipboard size={12} /> Dán từ clipboard
              </button>
            </div>
            <textarea
              className="form-input"
              style={{ width: "100%", height: "180px", resize: "vertical", fontFamily: "var(--font-mono)", fontSize: "13px" }}
              value={rawPrompt}
              onChange={(e) => setRawPrompt(e.target.value)}
              placeholder={"Paste prompt bạnเคย dùng với AI online vào đây...\n\nVí dụ:\n'Giải thích phương pháp tư duy hệ thống khi thiết kế microservices, so sánh với cách tiếp cận truyền thống...'"}
              required
            />
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: "12px", marginTop: "4px" }}>
            <button type="submit" className="btn btn-primary" disabled={analyzing}
              style={{ display: "flex", alignItems: "center", gap: "6px" }}>
              <Sparkles size={14} />
              {analyzing ? "Đang phân tích..." : "Phân tích & Lưu"}
            </button>
            {error && <span style={{ fontSize: "13px", color: "#f87171" }}>{error}</span>}
          </div>
        </form>

        {/* Show extracted profile preview */}
        {result && (
          <div style={{ marginTop: "20px", padding: "16px", backgroundColor: "rgba(99,102,241,0.08)",
            borderRadius: "10px", border: "1px solid rgba(99,102,241,0.2)" }}>
            <h4 style={{ fontSize: "14px", color: "#a5b4fc", marginBottom: "8px" }}>
              <Sparkles size={14} style={{ marginRight: "4px" }} /> Đã trích xuất thành công
            </h4>
            <pre style={{ fontSize: "12px", fontFamily: "var(--font-mono)", whiteSpace: "pre-wrap",
              color: "var(--text-secondary)", margin: 0 }}>
              {JSON.stringify(result, null, 2)}
            </pre>
          </div>
        )}
      </div>

      {/* Right: Saved profiles */}
      <div className="card" style={{ height: "fit-content", maxHeight: "85vh", overflowY: "auto" }}>
        <h2 style={{ display: "flex", alignItems: "center", gap: "8px" }}>
          <Brain size={18} /> Hồ sơ Tư duy ({profiles.length})
        </h2>
        <p style={{ color: "var(--text-secondary)", marginBottom: "16px", fontSize: "13px" }}>
          AI sẽ tự động đọc hồ sơ này để điều chỉnh phong cách trả lời phù hợp với bạn.
        </p>
        <div style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
          {profiles.length === 0 ? (
            <div style={{ color: "var(--text-muted)", fontSize: "14px", padding: "20px", textAlign: "center" }}>
              Chưa có hồ sơ tư duy nào.<br />
              <span style={{ fontSize: "12px" }}>Paste prompt bên trái để bắt đầu.</span>
            </div>
          ) : (
            profiles.map((mem) => {
              const isExpanded = expandedId === mem.id;
              let profile: any;
              try { profile = JSON.parse(mem.value); } catch { profile = { summary: mem.value }; }
              return (
                <div key={mem.id} style={{
                  backgroundColor: "rgba(255, 255, 255, 0.01)", border: "1px solid var(--border-color)",
                  borderRadius: "10px", padding: "16px", transition: "all var(--transition-fast)"
                }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                    <h4 style={{ fontSize: "13px", fontWeight: "600", color: "#a5b4fc", cursor: "pointer", flex: 1 }}
                      onClick={() => setExpandedId(isExpanded ? null : mem.id)}>
                      {mem.key.length > 80 ? mem.key.slice(0, 80) + "..." : mem.key}
                    </h4>
                    <div style={{ display: "flex", gap: "6px" }}>
                      <button className="btn" style={{ padding: "3px 8px", fontSize: "11px" }}
                        onClick={() => setExpandedId(isExpanded ? null : mem.id)}>
                        {isExpanded ? "Thu gọn" : "Xem"}
                      </button>
                      <button className="btn btn-danger" style={{ padding: "3px 8px" }}
                        onClick={() => handleDelete(mem.id)}>
                        <Trash size={11} />
                      </button>
                    </div>
                  </div>

                  {/* Compact view: show key traits */}
                  {!isExpanded && profile && (
                    <div style={{ marginTop: "8px", display: "flex", flexWrap: "wrap", gap: "4px" }}>
                      {profile.thinking_style && (
                        <span style={{ fontSize: "11px", padding: "2px 6px", borderRadius: "4px",
                          backgroundColor: "rgba(99,102,241,0.15)", color: "#a5b4fc" }}>
                          🧠 {profile.thinking_style}
                        </span>
                      )}
                      {profile.domain_expertise?.slice(0, 3).map((d: string) => (
                        <span key={d} style={{ fontSize: "11px", padding: "2px 6px", borderRadius: "4px",
                          backgroundColor: "rgba(34,197,94,0.15)", color: "#86efac" }}>
                          {d}
                        </span>
                      ))}
                    </div>
                  )}

                  {isExpanded && (
                    <div style={{ marginTop: "12px", fontSize: "12px", color: "var(--text-secondary)", lineHeight: "1.6" }}>
                      <pre style={{
                        fontFamily: "var(--font-mono)", fontSize: "11px", backgroundColor: "rgba(0,0,0,0.3)",
                        padding: "12px", borderRadius: "8px", whiteSpace: "pre-wrap", wordBreak: "break-word"
                      }}>
                        {JSON.stringify(profile, null, 2)}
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
