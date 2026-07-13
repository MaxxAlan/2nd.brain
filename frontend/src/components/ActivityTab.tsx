import { useState, useEffect } from "react";
import TimelineTab from "./TimelineTab";
import LogsTab from "./LogsTab";
import { Clock, Terminal, Cpu, Database, RefreshCw, Download, AlertTriangle, CheckCircle } from "lucide-react";
import { API_BASE, formatBytes } from "../types";
import axios from "axios";

interface ActivityTabProps {
  timelineFiles: any[];
}

export default function ActivityTab({ timelineFiles }: ActivityTabProps) {
  const [activeView, setActiveView] = useState<"timeline" | "logs" | "ollama" | "hardware">("timeline");
  
  // Ollama states
  const [ollamaStatus, setOllamaStatus] = useState<any>(null);
  const [newModelName, setNewModelName] = useState("");
  const [pullMessage, setPullMessage] = useState("");
  const [loadingOllama, setLoadingOllama] = useState(false);

  // Hardware states
  const [hardwareStats, setHardwareStats] = useState<any>(null);
  const [loadingHardware, setLoadingHardware] = useState(false);

  const fetchOllamaStatus = async () => {
    try {
      setLoadingOllama(true);
      const res = await axios.get(`${API_BASE}/stats/ollama`);
      setOllamaStatus(res.data);
    } catch (e) {
      console.error(e);
    } finally {
      setLoadingOllama(false);
    }
  };

  const fetchHardwareStats = async () => {
    try {
      setLoadingHardware(true);
      const res = await axios.get(`${API_BASE}/stats/system-resources`);
      setHardwareStats(res.data);
    } catch (e) {
      console.error(e);
    } finally {
      setLoadingHardware(false);
    }
  };

  useEffect(() => {
    if (activeView === "ollama") {
      fetchOllamaStatus();
      const interval = setInterval(fetchOllamaStatus, 5000);
      return () => clearInterval(interval);
    }
  }, [activeView]);

  useEffect(() => {
    if (activeView === "hardware") {
      fetchHardwareStats();
      const interval = setInterval(fetchHardwareStats, 3000);
      return () => clearInterval(interval);
    }
  }, [activeView]);

  const handlePullModel = async () => {
    if (!newModelName.trim()) return;
    try {
      setPullMessage(`Đang bắt đầu tải model ${newModelName}...`);
      await axios.post(`${API_BASE}/stats/ollama/pull`, { model_name: newModelName.trim() });
      setNewModelName("");
      setTimeout(fetchOllamaStatus, 1000);
    } catch (e: any) {
      setPullMessage(`Lỗi: ${e.response?.data?.detail || e.message}`);
    }
  };

  // Rendering helpers
  const renderProgress = (progress: any) => {
    if (!progress) return null;
    return (
      <div style={{ marginTop: "10px", padding: "10px", backgroundColor: "rgba(255,255,255,0.03)", borderRadius: "6px" }}>
        <div style={{ display: "flex", justifyContent: "space-between", fontSize: "12px", marginBottom: "4px" }}>
          <span>Trạng thái: {progress.status}</span>
          <span>{progress.percentage}%</span>
        </div>
        <div style={{ height: "6px", backgroundColor: "rgba(255,255,255,0.1)", borderRadius: "3px", overflow: "hidden" }}>
          <div style={{ width: `${progress.percentage}%`, height: "100%", backgroundColor: "var(--color-cyan)" }}></div>
        </div>
      </div>
    );
  };

  return (
    <div className="fade-in" style={{ display: "flex", flexDirection: "column", height: "100%" }}>
      {/* Tab Switcher Buttons */}
      <div style={{ display: "flex", gap: "10px", marginBottom: "20px", flexWrap: "wrap" }}>
        <button
          className={`btn ${activeView === "timeline" ? "btn-primary" : ""}`}
          onClick={() => setActiveView("timeline")}
          style={{ flex: 1, padding: "12px", display: "flex", justifyContent: "center", alignItems: "center", gap: "8px", minWidth: "150px" }}
        >
          <Clock size={16} /> Lịch sử hoạt động (Timeline)
        </button>
        <button
          className={`btn ${activeView === "logs" ? "btn-primary" : ""}`}
          onClick={() => setActiveView("logs")}
          style={{ flex: 1, padding: "12px", display: "flex", justifyContent: "center", alignItems: "center", gap: "8px", minWidth: "150px" }}
        >
          <Terminal size={16} /> Logs Hệ thống (Backend)
        </button>
        <button
          className={`btn ${activeView === "ollama" ? "btn-primary" : ""}`}
          onClick={() => setActiveView("ollama")}
          style={{ flex: 1, padding: "12px", display: "flex", justifyContent: "center", alignItems: "center", gap: "8px", minWidth: "150px" }}
        >
          <Database size={16} /> Ollama Server
        </button>
        <button
          className={`btn ${activeView === "hardware" ? "btn-primary" : ""}`}
          onClick={() => setActiveView("hardware")}
          style={{ flex: 1, padding: "12px", display: "flex", justifyContent: "center", alignItems: "center", gap: "8px", minWidth: "150px" }}
        >
          <Cpu size={16} /> Giám sát Phần cứng (Hardware)
        </button>
      </div>

      <div style={{ flex: 1, minHeight: 0 }}>
        {/* VIEW 1: Timeline */}
        {activeView === "timeline" && (
          <TimelineTab timelineFiles={timelineFiles} />
        )}

        {/* VIEW 2: System Logs */}
        {activeView === "logs" && (
          <LogsTab />
        )}

        {/* VIEW 3: Ollama Server Manager */}
        {activeView === "ollama" && (
          <div className="fade-in">
            <div className="card">
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "20px" }}>
                <h2>Quản lý dịch vụ Ollama</h2>
                <button className="btn" onClick={fetchOllamaStatus} disabled={loadingOllama}>
                  <RefreshCw size={14} className={loadingOllama ? "spin" : ""} /> Tải lại
                </button>
              </div>

              {ollamaStatus ? (
                <div style={{ display: "flex", flexDirection: "column", gap: "20px" }}>
                  {/* Status Indicator */}
                  <div style={{ 
                    display: "flex", 
                    alignItems: "center", 
                    gap: "12px", 
                    padding: "16px", 
                    borderRadius: "8px",
                    backgroundColor: ollamaStatus.status === "online" ? "rgba(16, 185, 129, 0.05)" : "rgba(239, 68, 68, 0.05)",
                    border: `1px solid ${ollamaStatus.status === "online" ? "var(--color-emerald)" : "var(--color-rose)"}`
                  }}>
                    {ollamaStatus.status === "online" ? (
                      <CheckCircle color="var(--color-emerald)" size={24} />
                    ) : (
                      <AlertTriangle color="var(--color-rose)" size={24} />
                    )}
                    <div>
                      <h4 style={{ margin: 0, fontWeight: "700" }}>
                        Trạng thái dịch vụ: {ollamaStatus.status.toUpperCase()}
                      </h4>
                      <p style={{ margin: "4px 0 0 0", fontSize: "13px", color: "var(--text-secondary)" }}>
                        {ollamaStatus.status === "online" 
                          ? "Kết nối thành công tới Ollama API." 
                          : "Không thể kết nối tới Ollama. Vui lòng đảm bảo ứng dụng Ollama đang hoạt động cục bộ."}
                      </p>
                    </div>
                  </div>

                  {ollamaStatus.status === "online" && (
                    <>
                      {/* Configured models status */}
                      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "16px" }}>
                        <div style={{ backgroundColor: "rgba(0,0,0,0.2)", padding: "16px", borderRadius: "8px" }}>
                          <span style={{ fontSize: "12px", color: "var(--text-secondary)" }}>LLM Model</span>
                          <h4 style={{ margin: "4px 0 0 0", color: ollamaStatus.llm_loaded ? "var(--color-emerald)" : "var(--color-rose)" }}>
                            {ollamaStatus.llm_loaded ? "Đã sẵn sàng trên máy" : "Chưa tìm thấy model cấu hình"}
                          </h4>
                        </div>
                        <div style={{ backgroundColor: "rgba(0,0,0,0.2)", padding: "16px", borderRadius: "8px" }}>
                          <span style={{ fontSize: "12px", color: "var(--text-secondary)" }}>Embedding Model</span>
                          <h4 style={{ margin: "4px 0 0 0", color: ollamaStatus.embed_loaded ? "var(--color-emerald)" : "var(--color-rose)" }}>
                            {ollamaStatus.embed_loaded ? "Đã sẵn sàng trên máy" : "Chưa tìm thấy model cấu hình"}
                          </h4>
                        </div>
                      </div>

                      {/* Downloaded Models List */}
                      <div>
                        <h3 style={{ fontSize: "16px", marginBottom: "12px" }}>Danh sách Models đã cài đặt cục bộ ({ollamaStatus.models?.length || 0})</h3>
                        <div style={{ display: "flex", flexWrap: "wrap", gap: "10px" }}>
                          {ollamaStatus.models?.map((m: string) => (
                            <span key={m} className="graph-badge file" style={{ fontSize: "13px", padding: "8px 12px", backgroundColor: "rgba(255,255,255,0.05)" }}>
                              📦 {m}
                            </span>
                          ))}
                        </div>
                      </div>

                      {/* Pull New Model */}
                      <div style={{ borderTop: "1px solid var(--border-color)", paddingTop: "20px" }}>
                        <h3 style={{ fontSize: "16px", marginBottom: "12px" }}>Tải về / Cập nhật AI Model</h3>
                        <div style={{ display: "flex", gap: "10px" }}>
                          <input 
                            type="text" 
                            className="form-input" 
                            placeholder="Ví dụ: qwen2.5:1.5b hoặc llama3.2:3b"
                            value={newModelName}
                            onChange={(e) => setNewModelName(e.target.value)}
                            style={{ flex: 1 }}
                          />
                          <button className="btn btn-primary" onClick={handlePullModel} style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                            <Download size={16} /> Tải xuống
                          </button>
                        </div>
                        {pullMessage && (
                          <div style={{ marginTop: "10px", fontSize: "13px", color: "var(--color-cyan)" }}>
                            {pullMessage}
                          </div>
                        )}
                        {/* Pulling status bar */}
                        {ollamaStatus.pull_progress && Object.entries(ollamaStatus.pull_progress).map(([name, progress]: [string, any]) => {
                          if (progress.status === "completed") return null;
                          return (
                            <div key={name} style={{ marginTop: "14px" }}>
                              <strong>{name}</strong>
                              {renderProgress(progress)}
                            </div>
                          );
                        })}
                      </div>
                    </>
                  )}
                </div>
              ) : (
                <div style={{ color: "var(--text-muted)", padding: "40px", textAlign: "center" }}>
                  Chưa tải được trạng thái. Đang kết nối tới server...
                </div>
              )}
            </div>
          </div>
        )}

        {/* VIEW 4: Hardware & System Resource Monitoring */}
        {activeView === "hardware" && (
          <div className="fade-in" style={{ display: "flex", flexDirection: "column", gap: "20px" }}>
            <div className="card">
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "20px" }}>
                <h2>Giám sát Phần cứng hệ thống (Real-time)</h2>
                <button className="btn" onClick={fetchHardwareStats} disabled={loadingHardware}>
                  <RefreshCw size={14} className={loadingHardware ? "spin" : ""} /> Tải lại
                </button>
              </div>

              {hardwareStats ? (
                <div style={{ display: "flex", flexDirection: "column", gap: "24px" }}>
                  
                  {/* Smart Recommendations */}
                  <div style={{ 
                    padding: "16px", 
                    borderRadius: "8px", 
                    backgroundColor: hardwareStats.recommendations.some((r: string) => !r.includes("lý tưởng")) ? "rgba(245, 158, 11, 0.05)" : "rgba(16, 185, 129, 0.05)",
                    borderLeft: `4px solid ${hardwareStats.recommendations.some((r: string) => !r.includes("lý tưởng")) ? "var(--color-amber)" : "var(--color-emerald)"}`
                  }}>
                    <h3 style={{ fontSize: "15px", margin: "0 0 10px 0", display: "flex", alignItems: "center", gap: "8px", color: hardwareStats.recommendations.some((r: string) => !r.includes("lý tưởng")) ? "#fcd34d" : "#34d399" }}>
                      <AlertTriangle size={18} /> Khuyến nghị từ hệ thống
                    </h3>
                    <ul style={{ margin: 0, paddingLeft: "20px", fontSize: "13px", lineHeight: "1.6", color: "var(--text-primary)" }}>
                      {hardwareStats.recommendations.map((rec: string, i: number) => (
                        <li key={i}>{rec}</li>
                      ))}
                    </ul>
                  </div>

                  {/* Hardware metrics grid */}
                  <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))", gap: "20px" }}>
                    
                    {/* CPU */}
                    <div style={{ backgroundColor: "rgba(0,0,0,0.2)", padding: "20px", borderRadius: "10px", border: "1px solid var(--border-color)" }}>
                      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "12px" }}>
                        <span style={{ fontWeight: "700", display: "flex", alignItems: "center", gap: "6px" }}>
                          <Cpu size={16} color="var(--color-indigo)" /> Bộ vi xử lý (CPU)
                        </span>
                        <span style={{ fontSize: "14px", fontWeight: "700", color: "var(--color-indigo)" }}>{hardwareStats.cpu.percent}%</span>
                      </div>
                      <div style={{ height: "8px", backgroundColor: "rgba(255,255,255,0.05)", borderRadius: "4px", overflow: "hidden", marginBottom: "12px" }}>
                        <div style={{ width: `${hardwareStats.cpu.percent}%`, height: "100%", backgroundColor: "var(--color-indigo)" }}></div>
                      </div>
                      <div style={{ fontSize: "12px", color: "var(--text-secondary)" }}>
                        Cores vật lý: {hardwareStats.cpu.physical} | Cores logic: {hardwareStats.cpu.logical}
                      </div>
                    </div>

                    {/* RAM */}
                    <div style={{ backgroundColor: "rgba(0,0,0,0.2)", padding: "20px", borderRadius: "10px", border: "1px solid var(--border-color)" }}>
                      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "12px" }}>
                        <span style={{ fontWeight: "700", display: "flex", alignItems: "center", gap: "6px" }}>
                          <Database size={16} color="var(--color-cyan)" /> Bộ nhớ hệ thống (RAM)
                        </span>
                        <span style={{ fontSize: "14px", fontWeight: "700", color: "var(--color-cyan)" }}>{hardwareStats.ram.percent}%</span>
                      </div>
                      <div style={{ height: "8px", backgroundColor: "rgba(255,255,255,0.05)", borderRadius: "4px", overflow: "hidden", marginBottom: "12px" }}>
                        <div style={{ width: `${hardwareStats.ram.percent}%`, height: "100%", backgroundColor: "var(--color-cyan)" }}></div>
                      </div>
                      <div style={{ fontSize: "12px", color: "var(--text-secondary)", display: "flex", justifyContent: "space-between" }}>
                        <span>Sử dụng: {formatBytes(hardwareStats.ram.used)}</span>
                        <span>Tổng cộng: {formatBytes(hardwareStats.ram.total)}</span>
                      </div>
                    </div>

                    {/* SSD/Disk */}
                    <div style={{ backgroundColor: "rgba(0,0,0,0.2)", padding: "20px", borderRadius: "10px", border: "1px solid var(--border-color)" }}>
                      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "12px" }}>
                        <span style={{ fontWeight: "700", display: "flex", alignItems: "center", gap: "6px" }}>
                          <Database size={16} color="var(--color-emerald)" /> Dung lượng đĩa ({hardwareStats.disk.drive})
                        </span>
                        <span style={{ fontSize: "14px", fontWeight: "700", color: "var(--color-emerald)" }}>{hardwareStats.disk.percent}%</span>
                      </div>
                      <div style={{ height: "8px", backgroundColor: "rgba(255,255,255,0.05)", borderRadius: "4px", overflow: "hidden", marginBottom: "12px" }}>
                        <div style={{ width: `${hardwareStats.disk.percent}%`, height: "100%", backgroundColor: "var(--color-emerald)" }}></div>
                      </div>
                      <div style={{ fontSize: "12px", color: "var(--text-secondary)", display: "flex", justifyContent: "space-between" }}>
                        <span>Sử dụng: {formatBytes(hardwareStats.disk.used)}</span>
                        <span>Trống: {formatBytes(hardwareStats.disk.free)}</span>
                      </div>
                    </div>

                  </div>

                  {/* GPU Monitoring section */}
                  <div style={{ backgroundColor: "rgba(0,0,0,0.2)", padding: "20px", borderRadius: "10px", border: "1px solid var(--border-color)" }}>
                    <h3 style={{ fontSize: "16px", marginBottom: "16px", display: "flex", alignItems: "center", gap: "8px" }}>
                      📟 Bộ xử lý Đồ hoạ (GPU)
                    </h3>
                    
                    {hardwareStats.gpu.available ? (
                      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: "20px" }}>
                        <div>
                          <span style={{ fontSize: "12px", color: "var(--text-secondary)" }}>Tên Card Đồ hoạ</span>
                          <h4 style={{ margin: "4px 0 0 0", color: "var(--text-primary)" }}>{hardwareStats.gpu.name}</h4>
                        </div>
                        <div>
                          <div style={{ display: "flex", justifyContent: "space-between", fontSize: "12px", color: "var(--text-secondary)" }}>
                            <span>Hiệu suất tính toán GPU</span>
                            <span style={{ color: "var(--text-primary)", fontWeight: "bold" }}>{hardwareStats.gpu.gpu_util}%</span>
                          </div>
                          <div style={{ height: "6px", backgroundColor: "rgba(255,255,255,0.05)", borderRadius: "3px", overflow: "hidden", marginTop: "6px" }}>
                            <div style={{ width: `${hardwareStats.gpu.gpu_util}%`, height: "100%", backgroundColor: "var(--color-rose)" }}></div>
                          </div>
                        </div>
                        <div>
                          <div style={{ display: "flex", justifyContent: "space-between", fontSize: "12px", color: "var(--text-secondary)" }}>
                            <span>Sử dụng VRAM ({Math.round(hardwareStats.gpu.vram_used)}MB / {Math.round(hardwareStats.gpu.vram_total)}MB)</span>
                            <span style={{ color: "var(--text-primary)", fontWeight: "bold" }}>
                              {Math.round((hardwareStats.gpu.vram_used / hardwareStats.gpu.vram_total) * 100)}%
                            </span>
                          </div>
                          <div style={{ height: "6px", backgroundColor: "rgba(255,255,255,0.05)", borderRadius: "3px", overflow: "hidden", marginTop: "6px" }}>
                            <div style={{ width: `${(hardwareStats.gpu.vram_used / hardwareStats.gpu.vram_total) * 100}%`, height: "100%", backgroundColor: "var(--color-rose)" }}></div>
                          </div>
                        </div>
                        <div>
                          <span style={{ fontSize: "12px", color: "var(--text-secondary)" }}>Nhiệt độ nhân GPU</span>
                          <h4 style={{ margin: "4px 0 0 0", color: hardwareStats.gpu.temp > 75 ? "var(--color-rose)" : "var(--color-emerald)" }}>
                            {hardwareStats.gpu.temp}°C
                          </h4>
                        </div>
                      </div>
                    ) : (
                      <div style={{ 
                        padding: "16px", 
                        borderRadius: "8px", 
                        backgroundColor: "rgba(239, 68, 68, 0.05)", 
                        border: "1px dashed var(--color-rose)",
                        fontSize: "13px",
                        color: "var(--text-secondary)",
                        lineHeight: "1.5"
                      }}>
                        🚫 <strong>Không phát hiện GPU NVIDIA tương thích (hoặc chưa cài đặt Driver CUDA).</strong> 
                        <br />
                        Mọi tác vụ suy luận Ollama cục bộ sẽ chạy trên CPU. Điều này có thể khiến tốc độ xử lý Q&A chậm hơn.
                      </div>
                    )}
                  </div>

                </div>
              ) : (
                <div style={{ color: "var(--text-muted)", padding: "40px", textAlign: "center" }}>
                  Đang tải thông số phần cứng...
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
