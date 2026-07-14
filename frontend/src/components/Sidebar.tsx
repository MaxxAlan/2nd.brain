import { useState } from "react";
import {
  Compass,
  MessageSquare,
  FileText,
  FolderTree,
  Settings as SettingsIcon,
  Terminal,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";

type Tab = "dashboard" | "chat" | "files" | "topics" | "graph" | "timeline" | "decision" | "settings" | "logs";

interface SidebarProps {
  activeTab: Tab;
  setActiveTab: (tab: Tab) => void;
}

export default function Sidebar({ activeTab, setActiveTab }: SidebarProps) {
  const [collapsed, setCollapsed] = useState(false);

  const items: { tab: Tab; icon: React.ReactNode; label: string }[] = [
    { tab: "dashboard", icon: <Compass size={18} />, label: "Dashboard Tổng Quan" },
    { tab: "chat", icon: <MessageSquare size={18} />, label: "Trò chuyện & Q&A" },
    { tab: "files", icon: <FileText size={18} />, label: "Files & Dữ liệu" },
    { tab: "topics", icon: <FolderTree size={18} />, label: "Chủ đề & KB" },
    { tab: "decision", icon: <Compass size={18} />, label: "Cập nhật Tư duy" },
    { tab: "logs", icon: <Terminal size={18} />, label: "Nhật ký & Hoạt động" },
    { tab: "settings", icon: <SettingsIcon size={18} />, label: "Cấu hình hệ thống" },
  ];

  return (
    <div className={`sidebar ${collapsed ? "collapsed" : ""}`}>
      <div className="sidebar-header" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div style={{ display: "flex", alignItems: "center" }}>
          <img 
            src="/logo.png" 
            alt="Logo" 
            style={{ width: "24px", height: "24px", objectFit: "contain", marginRight: "8px" }} 
            className="logo-img"
          />
          <div className="logo-text">2nd.brain</div>
        </div>
        <button 
          onClick={() => setCollapsed(!collapsed)}
          style={{
            background: "none",
            border: "none",
            color: "var(--text-secondary)",
            cursor: "pointer",
            padding: "4px",
            display: "flex",
            alignItems: "center"
          }}
          title={collapsed ? "Mở rộng menu" : "Thu gọn menu"}
        >
          {collapsed ? <ChevronRight size={18} /> : <ChevronLeft size={18} />}
        </button>
      </div>

      <ul className="sidebar-menu">
        {items.map((item) => (
          <li key={item.tab}>
            <div
              className={`menu-item ${activeTab === item.tab ? "active" : ""}`}
              onClick={() => setActiveTab(item.tab)}
            >
              {item.icon}
              <span>{item.label}</span>
            </div>
          </li>
        ))}
      </ul>

      <div className="sidebar-footer">
        <span>Status: v2.0.0 (Logs Active | Full Access)</span>
      </div>
    </div>
  );
}
