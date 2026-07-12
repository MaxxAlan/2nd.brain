import {
  Compass,
  MessageSquare,
  FileText,
  Clock,
  Share2,
  Settings as SettingsIcon,
  Terminal,
} from "lucide-react";

type Tab = "dashboard" | "chat" | "files" | "graph" | "timeline" | "decision" | "settings" | "logs";

interface SidebarProps {
  activeTab: Tab;
  setActiveTab: (tab: Tab) => void;
}

export default function Sidebar({ activeTab, setActiveTab }: SidebarProps) {
  const items: { tab: Tab; icon: React.ReactNode; label: string }[] = [
    { tab: "dashboard", icon: <Compass size={18} />, label: "Dashboard Tổng Quan" },
    { tab: "chat", icon: <MessageSquare size={18} />, label: "Trò chuyện & Q&A" },
    { tab: "files", icon: <FileText size={18} />, label: "Files & Dữ liệu" },
    { tab: "graph", icon: <Share2 size={18} />, label: "Knowledge Graph" },
    { tab: "timeline", icon: <Clock size={18} />, label: "Timeline" },
    { tab: "decision", icon: <Compass size={18} />, label: "Cập nhật Tư duy" },
    { tab: "settings", icon: <SettingsIcon size={18} />, label: "Cấu hình hệ thống" },
    { tab: "logs", icon: <Terminal size={18} />, label: "Logs & Hoạt động" },
  ];

  return (
    <div className="sidebar">
      <div className="sidebar-header">
        <div className="logo-icon">Ω</div>
        <div className="logo-text">2nd.brain</div>
      </div>

      <ul>
        {items.map((item) => (
          <li key={item.tab}>
            <div
              className={`menu-item ${activeTab === item.tab ? "active" : ""}`}
              onClick={() => setActiveTab(item.tab)}
            >
              {item.icon}
              {item.label}
            </div>
          </li>
        ))}
      </ul>

      <div className="sidebar-footer">
        <div>Status: v2.0.0 (Logs Active | Full Access)</div>
      </div>
    </div>
  );
}
