import { useState } from "react";
import { Trash } from "lucide-react";
import type { MemoryItem } from "../types";
import { API_BASE } from "../types";
import axios from "axios";

interface SettingsTabProps {
  appSettings: { gemini_api_key: string; ollama_llm_model: string; ollama_embed_model: string };
  setAppSettings: React.Dispatch<React.SetStateAction<{ gemini_api_key: string; ollama_llm_model: string; ollama_embed_model: string }>>;
  memoriesList: MemoryItem[];
  onRefresh: () => void;
}

export default function SettingsTab({ appSettings, setAppSettings, memoriesList, onRefresh }: SettingsTabProps) {
  const [settingsStatus, setSettingsStatus] = useState("");

  const handleSaveSettings = async () => {
    try {
      setSettingsStatus("Đang lưu...");
      await axios.post(`${API_BASE}/files/settings`, appSettings);
      setSettingsStatus("Đã lưu thành công!");
      onRefresh();
      setTimeout(() => setSettingsStatus(""), 3000);
    } catch (e) {
      setSettingsStatus("Lỗi khi lưu cài đặt.");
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
    <div className="fade-in">
      <div className="card">
        <h2>Cấu hình LLM & Cloud fallback</h2>
        <p style={{ color: "var(--text-secondary)", marginBottom: "24px" }}>
          Điều chỉnh các thông số kết nối cục bộ và khoá đám mây.
        </p>
        <div style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
          <div>
            <label style={{ display: "block", marginBottom: "6px", fontWeight: "600" }}>Khoá Google Gemini API (Cloud Fallback)</label>
            <input type="password" className="form-input" style={{ width: "100%" }}
              value={appSettings.gemini_api_key}
              onChange={(e) => setAppSettings((prev) => ({ ...prev, gemini_api_key: e.target.value }))}
              placeholder="AIzaSy..."
            />
          </div>
          <div>
            <label style={{ display: "block", marginBottom: "6px", fontWeight: "600" }}>Tên Local LLM Model (Trên Ollama)</label>
            <input type="text" className="form-input" style={{ width: "100%" }}
              value={appSettings.ollama_llm_model}
              onChange={(e) => setAppSettings((prev) => ({ ...prev, ollama_llm_model: e.target.value }))}
              placeholder="llama3.2:3b"
            />
          </div>
          <div>
            <label style={{ display: "block", marginBottom: "6px", fontWeight: "600" }}>Tên Embedding Model (Trên Ollama)</label>
            <input type="text" className="form-input" style={{ width: "100%" }}
              value={appSettings.ollama_embed_model}
              onChange={(e) => setAppSettings((prev) => ({ ...prev, ollama_embed_model: e.target.value }))}
              placeholder="nomic-embed-text"
            />
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: "12px", marginTop: "12px" }}>
            <button className="btn btn-primary" onClick={handleSaveSettings}>Lưu cài đặt</button>
            {settingsStatus && <span style={{ fontSize: "14px", color: "var(--color-cyan)" }}>{settingsStatus}</span>}
          </div>
        </div>
      </div>

      <div className="card">
        <h2>Ký ức & Phong cách học hỏi ({memoriesList.filter(m => m.type !== "error_alert" && m.type !== "decision_memory").length})</h2>
        <p style={{ color: "var(--text-secondary)", marginBottom: "16px" }}>
          AI tham chiếu đến danh sách ký ức này để trả lời đúng ý bạn nhất.
        </p>
        <div style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
          {memoriesList.filter(m => m.type !== "error_alert" && m.type !== "decision_memory").length === 0 ? (
            <div style={{ color: "var(--text-muted)", fontSize: "14px" }}>
              Chưa có ký ức nào. Bạn có thể nhấn nút "Ghi nhớ" ở các câu trả lời của AI trong tab Chat!
            </div>
          ) : (
            memoriesList
              .filter((m) => m.type !== "error_alert" && m.type !== "decision_memory")
              .map((mem) => (
                <div key={mem.id} style={{
                  display: "flex", justifyContent: "space-between", alignItems: "flex-start",
                  backgroundColor: "rgba(255, 255, 255, 0.02)", padding: "14px",
                  borderRadius: "10px", border: "1px solid var(--border-color)"
                }}>
                  <div style={{ flex: 1, marginRight: "16px" }}>
                    <span className="graph-badge file" style={{ marginBottom: "6px" }}>{mem.type}</span>
                    <h4 style={{ fontSize: "14px", fontWeight: "600", color: "#a5b4fc" }}>{mem.key}</h4>
                    <p style={{ fontSize: "13px", color: "var(--text-secondary)", marginTop: "4px" }}>{mem.value}</p>
                  </div>
                  <button className="btn btn-danger" style={{ padding: "6px 12px" }} onClick={() => handleDeleteMemory(mem.id)}>
                    <Trash size={12} /> Xoá
                  </button>
                </div>
              ))
          )}
        </div>
      </div>
    </div>
  );
}
