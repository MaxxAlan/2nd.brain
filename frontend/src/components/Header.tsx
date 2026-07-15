import type { StatItem, Tab } from "../types";

const TAB_TITLES: Record<Tab, string> = {
  dashboard: "Dashboard Tổng Quan",
  chat: "Trò chuyện & Hỏi đáp Knowledge Base",
  files: "Hệ thống File & Thư mục nguồn",
  topics: "Chủ đề & Tri thức",
  graph: "Bản đồ Tri thức (Knowledge Graph)",
  timeline: "Timeline Hoạt Động",
  decision: "Nhật ký Tư duy & Quyết định",
  settings: "Cài đặt & Cấu hình AI",
  logs: "Logs & Hoạt động Hệ thống",
};


interface HeaderProps {
  activeTab: Tab;
  stats: StatItem | null;
}

export default function Header({ activeTab, stats }: HeaderProps) {
  return (
    <header className="header">
      <div className="header-title">
        <h1>{TAB_TITLES[activeTab]}</h1>
      </div>
      <div className="header-status">
        <span
          className={`status-dot ${stats?.ollama.status === "online" ? "online" : "offline"}`}
        ></span>
        <span>Ollama: {stats?.ollama.status === "online" ? "Online" : "Offline"}</span>
      </div>
    </header>
  );
}
