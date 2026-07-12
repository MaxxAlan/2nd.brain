import { useRef, useEffect, useCallback, useState } from "react";
import { Terminal, Activity, RefreshCw, AlertTriangle, Filter, Trash2 } from "lucide-react";
import type { LogEntry, LogStats } from "../types";
import { API_BASE } from "../types";
import axios from "axios";

interface LogsTabProps {}

export default function LogsTab({}: LogsTabProps) {
  const [logsList, setLogsList] = useState<LogEntry[]>([]);
  const [logStats, setLogStats] = useState<LogStats | null>(null);
  const [logFilter, setLogFilter] = useState<string>("all");
  const [logCategoryFilter, setLogCategoryFilter] = useState<string>("all");
  const [loadingLogs, setLoadingLogs] = useState(false);
  const logsEndRef = useRef<HTMLDivElement>(null);
  const [autoScrollLogs, setAutoScrollLogs] = useState(true);

  const fetchLogs = useCallback(async () => {
    try {
      setLoadingLogs(true);
      const params: Record<string, any> = { limit: 500 };
      if (logFilter !== "all") params.level = logFilter;
      if (logCategoryFilter !== "all") params.category = logCategoryFilter;
      const [logsRes, statsRes] = await Promise.all([
        axios.get(`${API_BASE}/logs`, { params }),
        axios.get(`${API_BASE}/logs/stats`)
      ]);
      setLogsList(logsRes.data);
      setLogStats(statsRes.data);
    } catch (e) {
      console.error("Error fetching logs:", e);
    } finally {
      setLoadingLogs(false);
    }
  }, [logFilter, logCategoryFilter]);

  useEffect(() => {
    fetchLogs();
    const interval = setInterval(fetchLogs, 5000);
    return () => clearInterval(interval);
  }, [fetchLogs]);

  useEffect(() => {
    if (autoScrollLogs && logsEndRef.current) {
      logsEndRef.current.scrollIntoView({ behavior: "smooth" });
    }
  }, [logsList, autoScrollLogs]);

  const handleClearLogs = async () => {
    try {
      await axios.delete(`${API_BASE}/logs`);
      fetchLogs();
    } catch (e) { console.error(e); }
  };

  return (
    <div className="fade-in">
      <div className="dashboard-grid">
        <div className="card stat-card">
          <div className="stat-icon" style={{ backgroundColor: "var(--color-indigo)" }}><Terminal size={24} /></div>
          <div className="stat-info"><h3>Tổng logs</h3><p>{logStats?.total || 0}</p></div>
        </div>
        <div className="card stat-card">
          <div className="stat-icon" style={{ backgroundColor: "var(--color-cyan)" }}><Activity size={24} /></div>
          <div className="stat-info"><h3>1 giờ qua</h3><p>{logStats?.last_hour || 0}</p></div>
        </div>
        <div className="card stat-card">
          <div className="stat-icon" style={{ backgroundColor: "var(--color-emerald)" }}><RefreshCw size={24} /></div>
          <div className="stat-info"><h3>24 giờ qua</h3><p>{logStats?.last_24h || 0}</p></div>
        </div>
        <div className="card stat-card">
          <div className="stat-icon" style={{ backgroundColor: "var(--color-rose)" }}><AlertTriangle size={24} /></div>
          <div className="stat-info"><h3>Lỗi hôm nay</h3><p>{logStats?.errors_today || 0}</p></div>
        </div>
      </div>

      <div className="card">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "16px" }}>
          <h2>System Logs (Real-time)</h2>
          <div style={{ display: "flex", gap: "10px", alignItems: "center" }}>
            <label style={{ fontSize: "13px", color: "var(--text-secondary)", display: "flex", alignItems: "center", gap: "6px" }}>
              <input type="checkbox" checked={autoScrollLogs} onChange={(e) => setAutoScrollLogs(e.target.checked)} />
              Auto-scroll
            </label>
            <button className="btn" onClick={fetchLogs}><RefreshCw size={14} /> Refresh</button>
            <button className="btn btn-danger" onClick={handleClearLogs}><Trash2 size={14} /> Xoá logs</button>
          </div>
        </div>

        <div style={{ display: "flex", gap: "12px", marginBottom: "16px", flexWrap: "wrap" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
            <Filter size={14} color="var(--text-secondary)" />
            <span style={{ fontSize: "13px", color: "var(--text-secondary)" }}>Level:</span>
            {["all", "info", "warn", "error", "debug"].map((level) => (
              <button key={level} className={`btn ${logFilter === level ? "btn-primary" : ""}`}
                style={{ padding: "4px 12px", fontSize: "12px" }}
                onClick={() => setLogFilter(level)}>
                {level === "all" ? "Tất cả" : level.toUpperCase()}
              </button>
            ))}
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
            <span style={{ fontSize: "13px", color: "var(--text-secondary)" }}>Category:</span>
            <select className="form-input" style={{ width: "auto", padding: "4px 12px", fontSize: "12px" }}
              value={logCategoryFilter} onChange={(e) => setLogCategoryFilter(e.target.value)}>
              <option value="all">Tất cả</option>
              {logStats?.categories?.map((cat) => (
                <option key={cat} value={cat}>{cat}</option>
              ))}
            </select>
          </div>
        </div>

        <div className="logs-container" style={{
          maxHeight: "60vh", overflowY: "auto", backgroundColor: "rgba(0, 0, 0, 0.3)",
          borderRadius: "10px", padding: "12px", fontFamily: "var(--font-mono)", fontSize: "12px"
        }}>
          {loadingLogs && logsList.length === 0 ? (
            <div style={{ color: "var(--text-muted)", textAlign: "center", padding: "40px" }}>Đang tải logs...</div>
          ) : logsList.length === 0 ? (
            <div style={{ color: "var(--text-muted)", textAlign: "center", padding: "40px" }}>Chưa có log nào.</div>
          ) : (
            logsList.map((log) => (
              <div key={log.id} className={`log-entry log-${log.level}`} style={{
                padding: "6px 10px", borderBottom: "1px solid rgba(255,255,255,0.03)",
                display: "flex", gap: "12px", alignItems: "flex-start"
              }}>
                <span style={{ color: "var(--text-muted)", whiteSpace: "nowrap", minWidth: "65px" }}>{log.time_str}</span>
                <span className={`log-level-badge log-level-${log.level}`} style={{
                  padding: "1px 6px", borderRadius: "4px", fontSize: "10px", fontWeight: "700",
                  textTransform: "uppercase", minWidth: "44px", textAlign: "center", whiteSpace: "nowrap"
                }}>{log.level}</span>
                <span style={{ color: "var(--color-cyan)", minWidth: "100px", whiteSpace: "nowrap" }}>[{log.category}]</span>
                <span style={{ flex: 1, color: "var(--text-primary)" }}>{log.message}</span>
                {Object.keys(log.details || {}).length > 0 && (
                  <span style={{ color: "var(--text-muted)", fontSize: "10px" }} title={JSON.stringify(log.details, null, 2)}>
                    {JSON.stringify(log.details)}
                  </span>
                )}
              </div>
            ))
          )}
          <div ref={logsEndRef} />
        </div>
      </div>
    </div>
  );
}
