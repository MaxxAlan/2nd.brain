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
            <label style={{ display: "block", marginBottom: "6px", fontWeight: "600", fontSize: "13px" }}>Tên Local LLM Model (Ollama)</label>
            <input type="text" className="form-input" style={{ width: "100%" }}
              value={appSettings.ollama_llm_model}
              onChange={(e) => setAppSettings((prev) => ({ ...prev, ollama_llm_model: e.target.value }))}
              placeholder="llama3.2:3b"
            />
          </div>
          <div>
            <label style={{ display: "block", marginBottom: "6px", fontWeight: "600", fontSize: "13px" }}>Tên Embedding Model (Ollama)</label>
            <input type="text" className="form-input" style={{ width: "100%" }}
              value={appSettings.ollama_embed_model}
              onChange={(e) => setAppSettings((prev) => ({ ...prev, ollama_embed_model: e.target.value }))}
              placeholder="nomic-embed-text"
            />
          </div>
          <div>
            <label style={{ display: "block", marginBottom: "6px", fontWeight: "600", fontSize: "13px" }}>Khóa Google Gemini API đơn (Dùng dự phòng)</label>
            <input type="password" className="form-input" style={{ width: "100%" }}
              value={appSettings.gemini_api_key}
              onChange={(e) => setAppSettings((prev) => ({ ...prev, gemini_api_key: e.target.value }))}
              placeholder="AIzaSy..."
            />
          </div>
          <div>
            <label style={{ display: "block", marginBottom: "6px", fontWeight: "600", fontSize: "13px" }}>Cụm xoay vòng Khóa API Gemini (Ngăn chặn Quota limits - Ngăn cách bằng dấu phẩy)</label>
            <textarea className="form-input" style={{ width: "100%", height: "80px", fontFamily: "var(--font-mono)", fontSize: "12px" }}
              value={appSettings.gemini_api_keys}
              onChange={(e) => setAppSettings((prev) => ({ ...prev, gemini_api_keys: e.target.value }))}
              placeholder="AIzaSy1..., AIzaSy2..., AIzaSy3..."
            />
            <span style={{ fontSize: "11px", color: "var(--text-secondary)" }}>Được sử dụng tuần tự khi gọi các tác vụ nặng tránh bị quá tải số lượng token.</span>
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
