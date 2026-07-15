import { useState, useEffect } from "react";
import { Trash, Database, Settings, Shield, RefreshCw } from "lucide-react";
import type { MemoryItem } from "../types";
import { API_BASE, formatBytes } from "../types";
import axios from "axios";

interface SettingsTabProps {
  appSettings: {
    gemini_api_key: string;
    gemini_api_keys: string;
    ollama_llm_model: string;
    ollama_embed_model: string;
    chunk_size: number;
    chunk_overlap: number;
    rag_limit: number;
    search_limit: number;
    active_llm_provider: string;
    active_llm_model: string;
    openrouter_api_key: string;
    groq_api_key: string;
    github_token: string;
    cloudflare_token: string;
    cloudflare_account_id: string;
    cerebras_api_key: string;
  };
  setAppSettings: React.Dispatch<React.SetStateAction<{
    gemini_api_key: string;
    gemini_api_keys: string;
    ollama_llm_model: string;
    ollama_embed_model: string;
    chunk_size: number;
    chunk_overlap: number;
    rag_limit: number;
    search_limit: number;
    active_llm_provider: string;
    active_llm_model: string;
    openrouter_api_key: string;
    groq_api_key: string;
    github_token: string;
    cloudflare_token: string;
    cloudflare_account_id: string;
    cerebras_api_key: string;
  }>>;
  memoriesList: MemoryItem[];
  onRefresh: () => void;
}

export default function SettingsTab({ appSettings, setAppSettings, memoriesList, onRefresh }: SettingsTabProps) {
  const [settingsStatus, setSettingsStatus] = useState("");
  const [dbSize, setDbSize] = useState<{ sqlite_bytes: number; lancedb_bytes: number; total_bytes: number } | null>(null);
  const [vacuumStatus, setVacuumStatus] = useState("");

  const fetchDbSize = async () => {
    try {
      const res = await axios.get(`${API_BASE}/stats/database/size`);
      setDbSize(res.data);
    } catch (e) {
      console.error("Lỗi khi lấy kích thước DB:", e);
    }
  };

  useEffect(() => {
    fetchDbSize();
  }, []);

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
      await axios.delete(`${API_BASE}/memory/${id}`);
      onRefresh();
    } catch (e) {
      console.error(e);
    }
  };

  const handleVacuum = async () => {
    try {
      setVacuumStatus("Đang nén dữ liệu...");
      await axios.post(`${API_BASE}/stats/database/vacuum`);
      setVacuumStatus("Đã nén thành công!");
      fetchDbSize();
      setTimeout(() => setVacuumStatus(""), 3000);
    } catch (e) {
      setVacuumStatus("Lỗi nén CSDL.");
      console.error(e);
    }
  };

  return (
    <div className="fade-in" style={{ display: "flex", flexDirection: "column", gap: "24px" }}>
      {/* 1. Hardware & Database footprint */}
      <div className="card">
        <h2 style={{ display: "flex", alignItems: "center", gap: "10px", marginBottom: "16px" }}>
          <Database size={20} color="var(--color-cyan)" /> Trạng thái & Dung lượng Lưu trữ
        </h2>
        <div className="dashboard-grid" style={{ marginBottom: "20px" }}>
          <div style={{ backgroundColor: "rgba(255,255,255,0.02)", padding: "16px", borderRadius: "10px", border: "1px solid var(--border-color)" }}>
            <span style={{ fontSize: "12px", color: "var(--text-secondary)" }}>SQLite Metadata CSDL</span>
            <h3 style={{ fontSize: "20px", marginTop: "4px", color: "var(--text-primary)" }}>
              {dbSize ? formatBytes(dbSize.sqlite_bytes) : "Calculating..."}
            </h3>
          </div>
          <div style={{ backgroundColor: "rgba(255,255,255,0.02)", padding: "16px", borderRadius: "10px", border: "1px solid var(--border-color)" }}>
            <span style={{ fontSize: "12px", color: "var(--text-secondary)" }}>LanceDB Vector Indexes</span>
            <h3 style={{ fontSize: "20px", marginTop: "4px", color: "var(--text-primary)" }}>
              {dbSize ? formatBytes(dbSize.lancedb_bytes) : "Calculating..."}
            </h3>
          </div>
          <div style={{ backgroundColor: "rgba(255,255,255,0.02)", padding: "16px", borderRadius: "10px", border: "1px solid var(--border-color)" }}>
            <span style={{ fontSize: "12px", color: "var(--text-secondary)" }}>Tổng dung lượng đĩa</span>
            <h3 style={{ fontSize: "20px", marginTop: "4px", color: "var(--color-cyan)" }}>
              {dbSize ? formatBytes(dbSize.total_bytes) : "Calculating..."}
            </h3>
          </div>
        </div>
        <div style={{ display: "flex", gap: "12px" }}>
          <button className="btn" onClick={handleVacuum} style={{ display: "flex", alignItems: "center", gap: "6px" }}>
            Nén SQLite (VACUUM)
          </button>
          <button className="btn" onClick={fetchDbSize} style={{ display: "flex", alignItems: "center", gap: "6px" }}>
            <RefreshCw size={14} /> Refresh dung lượng
          </button>
          {vacuumStatus && <span style={{ fontSize: "13px", color: "var(--color-cyan)", alignSelf: "center" }}>{vacuumStatus}</span>}
        </div>
      </div>

      {/* 2. Advanced Tuning parameters */}
      <div className="card">
        <h2 style={{ display: "flex", alignItems: "center", gap: "10px", marginBottom: "16px" }}>
          <Settings size={20} color="var(--color-indigo)" /> Tham số RAG & Phân mảnh (Tuning Parameters)
        </h2>
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "16px", marginBottom: "20px" }}>
          <div>
            <label style={{ display: "block", marginBottom: "6px", fontWeight: "600", fontSize: "13px" }}>Kích thước phân mảnh (Chunk Size)</label>
            <input type="number" className="form-input" style={{ width: "100%" }}
              value={appSettings.chunk_size}
              onChange={(e) => setAppSettings((prev) => ({ ...prev, chunk_size: parseInt(e.target.value) || 1000 }))}
              placeholder="1000"
            />
            <span style={{ fontSize: "11px", color: "var(--text-secondary)" }}>Số lượng ký tự tối đa của một text chunk trong vector DB.</span>
          </div>
          <div>
            <label style={{ display: "block", marginBottom: "6px", fontWeight: "600", fontSize: "13px" }}>Độ chồng lấp (Chunk Overlap)</label>
            <input type="number" className="form-input" style={{ width: "100%" }}
              value={appSettings.chunk_overlap}
              onChange={(e) => setAppSettings((prev) => ({ ...prev, chunk_overlap: parseInt(e.target.value) || 10 }))}
              placeholder="10"
            />
            <span style={{ fontSize: "11px", color: "var(--text-secondary)" }}>Số lượng ký tự gối đầu giữa các chunk để giữ ngữ cảnh.</span>
          </div>
          <div>
            <label style={{ display: "block", marginBottom: "6px", fontWeight: "600", fontSize: "13px" }}>Giới hạn RAG QA (RAG Limit)</label>
            <input type="number" className="form-input" style={{ width: "100%" }}
              value={appSettings.rag_limit}
              onChange={(e) => setAppSettings((prev) => ({ ...prev, rag_limit: parseInt(e.target.value) || 5 }))}
              placeholder="5"
            />
            <span style={{ fontSize: "11px", color: "var(--text-secondary)" }}>Số lượng chunks tối đa gửi tới LLM khi hỏi đáp Q&A.</span>
          </div>
          <div>
            <label style={{ display: "block", marginBottom: "6px", fontWeight: "600", fontSize: "13px" }}>Giới hạn Tìm kiếm (Search Limit)</label>
            <input type="number" className="form-input" style={{ width: "100%" }}
              value={appSettings.search_limit}
              onChange={(e) => setAppSettings((prev) => ({ ...prev, search_limit: parseInt(e.target.value) || 10 }))}
              placeholder="10"
            />
            <span style={{ fontSize: "11px", color: "var(--text-secondary)" }}>Số lượng kết quả hiển thị tối đa ở tab Tìm kiếm.</span>
          </div>
        </div>
      </div>

      {/* 3. API Keys & LLM Setup */}
      <div className="card">
        <h2 style={{ display: "flex", alignItems: "center", gap: "10px", marginBottom: "16px" }}>
          <Shield size={20} color="var(--color-rose)" /> Mô hình LLM & Xác thực Đám mây
        </h2>
        <div style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
          <div>
            <label style={{ display: "block", marginBottom: "6px", fontWeight: "600", fontSize: "13px" }}>Nhà cung cấp LLM hoạt động (LLM Provider)</label>
            <select className="form-input" style={{ width: "100%", height: "38px" }}
              value={appSettings.active_llm_provider}
              onChange={(e) => setAppSettings((prev) => ({ ...prev, active_llm_provider: e.target.value }))}
            >
              <option value="ollama">Ollama (Local LLM)</option>
              <option value="gemini">Google AI Studio (Gemini Cloud)</option>
              <option value="openrouter">OpenRouter (Free Cloud Models)</option>
              <option value="groq">Groq (Ultra-fast Llama 3.3)</option>
              <option value="github">GitHub Models (Developer API)</option>
              <option value="cerebras">Cerebras AI (Gemma/Llama)</option>
              <option value="cloudflare">Cloudflare Workers AI</option>
            </select>
          </div>

          <div>
            <label style={{ display: "block", marginBottom: "6px", fontWeight: "600", fontSize: "13px" }}>Tên Model LLM</label>
            <input type="text" className="form-input" style={{ width: "100%" }}
              value={appSettings.active_llm_model}
              onChange={(e) => setAppSettings((prev) => ({ ...prev, active_llm_model: e.target.value }))}
              placeholder={
                appSettings.active_llm_provider === "ollama" ? "llama3.2:3b (Để trống để lấy mặc định)" :
                appSettings.active_llm_provider === "gemini" ? "gemini-2.5-flash-lite" :
                appSettings.active_llm_provider === "openrouter" ? "meta-llama/llama-3.1-8b-instruct:free" :
                appSettings.active_llm_provider === "groq" ? "llama-3.3-70b-versatile" :
                appSettings.active_llm_provider === "cerebras" ? "gemma-4-31b" :
                appSettings.active_llm_provider === "cloudflare" ? "@cf/meta/llama-3.1-8b-instruct" : "gpt-4o-mini"
              }
            />
            <span style={{ fontSize: "11px", color: "var(--text-secondary)" }}>Định danh mô hình chính xác của nhà cung cấp. Để trống nếu muốn dùng mặc định của hệ thống.</span>
          </div>

          {appSettings.active_llm_provider === "ollama" && (
            <>
              <div>
                <label style={{ display: "block", marginBottom: "6px", fontWeight: "600", fontSize: "13px" }}>Tên Local LLM Model mặc định (Ollama)</label>
                <input type="text" className="form-input" style={{ width: "100%" }}
                  value={appSettings.ollama_llm_model}
                  onChange={(e) => setAppSettings((prev) => ({ ...prev, ollama_llm_model: e.target.value }))}
                  placeholder="llama3.2:3b"
                />
              </div>
              <div>
                <label style={{ display: "block", marginBottom: "6px", fontWeight: "600", fontSize: "13px" }}>Tên Embedding Model mặc định (Ollama)</label>
                <input type="text" className="form-input" style={{ width: "100%" }}
                  value={appSettings.ollama_embed_model}
                  onChange={(e) => setAppSettings((prev) => ({ ...prev, ollama_embed_model: e.target.value }))}
                  placeholder="nomic-embed-text"
                />
              </div>
            </>
          )}

          {appSettings.active_llm_provider === "gemini" && (
            <>
              <div>
                <label style={{ display: "block", marginBottom: "6px", fontWeight: "600", fontSize: "13px" }}>Khóa Google Gemini API đơn</label>
                <input type="password" className="form-input" style={{ width: "100%" }}
                  value={appSettings.gemini_api_key}
                  onChange={(e) => setAppSettings((prev) => ({ ...prev, gemini_api_key: e.target.value }))}
                  placeholder="AIzaSy..."
                />
              </div>
              <div>
                <label style={{ display: "block", marginBottom: "6px", fontWeight: "600", fontSize: "13px" }}>Cụm xoay vòng Khóa API Gemini (Ngăn quota limits - Phân cách bằng dấu phẩy)</label>
                <textarea className="form-input" style={{ width: "100%", height: "80px", fontFamily: "var(--font-mono)", fontSize: "12px" }}
                  value={appSettings.gemini_api_keys}
                  onChange={(e) => setAppSettings((prev) => ({ ...prev, gemini_api_keys: e.target.value }))}
                  placeholder="AIzaSy1..., AIzaSy2..."
                />
                <span style={{ fontSize: "11px", color: "var(--text-secondary)" }}>Hệ thống tự động xoay vòng danh sách khóa này để tránh vượt giới hạn quota miễn phí.</span>
              </div>
            </>
          )}

          {appSettings.active_llm_provider === "openrouter" && (
            <div>
              <label style={{ display: "block", marginBottom: "6px", fontWeight: "600", fontSize: "13px" }}>Khóa OpenRouter API Key</label>
              <input type="password" className="form-input" style={{ width: "100%" }}
                value={appSettings.openrouter_api_key}
                onChange={(e) => setAppSettings((prev) => ({ ...prev, openrouter_api_key: e.target.value }))}
                placeholder="sk-or-v1-..."
              />
            </div>
          )}

          {appSettings.active_llm_provider === "groq" && (
            <div>
              <label style={{ display: "block", marginBottom: "6px", fontWeight: "600", fontSize: "13px" }}>Khóa Groq API Key</label>
              <input type="password" className="form-input" style={{ width: "100%" }}
                value={appSettings.groq_api_key}
                onChange={(e) => setAppSettings((prev) => ({ ...prev, groq_api_key: e.target.value }))}
                placeholder="gsk_..."
              />
            </div>
          )}

          {appSettings.active_llm_provider === "github" && (
            <div>
              <label style={{ display: "block", marginBottom: "6px", fontWeight: "600", fontSize: "13px" }}>GitHub Developer Personal Token</label>
              <input type="password" className="form-input" style={{ width: "100%" }}
                value={appSettings.github_token}
                onChange={(e) => setAppSettings((prev) => ({ ...prev, github_token: e.target.value }))}
                placeholder="ghp_... hoặc github_pat_..."
              />
            </div>
          )}

          {appSettings.active_llm_provider === "cerebras" && (
            <div>
              <label style={{ display: "block", marginBottom: "6px", fontWeight: "600", fontSize: "13px" }}>Khóa Cerebras API Key</label>
              <input type="password" className="form-input" style={{ width: "100%" }}
                value={appSettings.cerebras_api_key}
                onChange={(e) => setAppSettings((prev) => ({ ...prev, cerebras_api_key: e.target.value }))}
                placeholder="csk-..."
              />
            </div>
          )}

          {appSettings.active_llm_provider === "cloudflare" && (
            <div style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
              <div>
                <label style={{ display: "block", marginBottom: "6px", fontWeight: "600", fontSize: "13px" }}>Khóa Cloudflare API Token</label>
                <input type="password" className="form-input" style={{ width: "100%" }}
                  value={appSettings.cloudflare_token}
                  onChange={(e) => setAppSettings((prev) => ({ ...prev, cloudflare_token: e.target.value }))}
                  placeholder="cfut_..."
                />
              </div>
              <div>
                <label style={{ display: "block", marginBottom: "6px", fontWeight: "600", fontSize: "13px" }}>Cloudflare Account ID (Tùy chọn)</label>
                <input type="text" className="form-input" style={{ width: "100%" }}
                  value={appSettings.cloudflare_account_id}
                  onChange={(e) => setAppSettings((prev) => ({ ...prev, cloudflare_account_id: e.target.value }))}
                  placeholder="Mã tài khoản Cloudflare (Để trống để tự động quét)"
                />
              </div>
            </div>
          )}

          <div style={{ marginTop: "8px", padding: "12px", borderRadius: "8px", background: "rgba(255,255,255,0.02)", border: "1px dashed var(--border-color)", fontSize: "12px", color: "var(--text-muted)" }}>
            <strong>💡 Hướng dẫn lấy API Key miễn phí:</strong>
            <ul style={{ margin: "6px 0 0 0", paddingLeft: "20px", lineHeight: "1.6" }}>
              <li><strong>Google AI Studio</strong>: Truy cập <a href="https://aistudio.google.com/" target="_blank" rel="noreferrer" style={{ color: "var(--color-cyan)" }}>Google AI Studio</a> để tạo key Gemini Flash miễn phí.</li>
              <li><strong>OpenRouter</strong>: Đăng ký tại <a href="https://openrouter.ai/" target="_blank" rel="noreferrer" style={{ color: "var(--color-cyan)" }}>OpenRouter</a>, tạo key và điền model có hậu tố <code>:free</code>.</li>
              <li><strong>Groq Cloud</strong>: Truy cập <a href="https://console.groq.com/" target="_blank" rel="noreferrer" style={{ color: "var(--color-cyan)" }}>Groq Console</a> để lấy key chạy Llama 3.3 siêu tốc miễn phí.</li>
              <li><strong>GitHub Models</strong>: Cấp một mã token Classic có quyền đọc cơ bản trong cài đặt Developer của GitHub.</li>
              <li><strong>Cerebras AI</strong>: Đăng ký tại <a href="https://cloud.cerebras.ai/" target="_blank" rel="noreferrer" style={{ color: "var(--color-cyan)" }}>Cerebras Cloud</a> để lấy key chạy Llama 3.1 & Gemma 2 siêu nhanh.</li>
              <li><strong>Cloudflare Workers AI</strong>: Truy cập Cloudflare Dashboard / My Profile / API Tokens để tạo token cấp quyền Workers AI.</li>
            </ul>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: "12px", marginTop: "8px" }}>
            <button className="btn btn-primary" onClick={handleSaveSettings}>Lưu cấu hình hệ thống</button>
            {settingsStatus && <span style={{ fontSize: "14px", color: "var(--color-cyan)" }}>{settingsStatus}</span>}
          </div>
        </div>
      </div>

      {/* 4. Memories storage view */}
      <div className="card">
        <h2>Bộ nhớ & Hồ sơ tích lũy ({memoriesList.filter(m => m.type !== "error_alert" && m.type !== "decision_memory").length})</h2>
        <p style={{ color: "var(--text-secondary)", marginBottom: "16px", fontSize: "13px" }}>
          Các thông tin và thói quen AI học được để tối ưu câu trả lời trong RAG.
        </p>
        <div style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
          {memoriesList.filter(m => m.type !== "error_alert" && m.type !== "decision_memory").length === 0 ? (
            <div style={{ color: "var(--text-muted)", fontSize: "13px" }}>
              Chưa có thông tin hồ sơ nào được ghi nhận.
            </div>
          ) : (
            memoriesList
              .filter((m) => m.type !== "error_alert" && m.type !== "decision_memory")
              .map((mem) => (
                <div key={mem.id} style={{
                  display: "flex", justifyContent: "space-between", alignItems: "flex-start",
                  backgroundColor: "rgba(0, 0, 0, 0.2)", padding: "14px",
                  borderRadius: "10px", border: "1px solid var(--border-color)"
                }}>
                  <div style={{ flex: 1, marginRight: "16px" }}>
                    <span className="graph-badge file" style={{ marginBottom: "6px" }}>{mem.type}</span>
                    <h4 style={{ fontSize: "14px", fontWeight: "600", color: "#a5b4fc" }}>{mem.key}</h4>
                    <p style={{ fontSize: "13px", color: "var(--text-secondary)", marginTop: "4px" }}>{mem.value}</p>
                  </div>
                  <button className="btn btn-danger" style={{ padding: "6px 12px", fontSize: "12px" }} onClick={() => handleDeleteMemory(mem.id)}>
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
