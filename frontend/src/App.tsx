import { useState, useEffect, useCallback } from "react";
import axios from "axios";
import type { StatItem, FileItem, ChatMessage, MemoryItem, Tab } from "./types";
import { API_BASE } from "./types";
import Sidebar from "./components/Sidebar";
import Header from "./components/Header";
import DashboardTab from "./components/DashboardTab";
import ChatTab from "./components/ChatTab";
import FilesTab from "./components/FilesTab";
import TopicsTab from "./components/TopicsTab";
import ThinkingTab from "./components/ThinkingTab";
import SettingsTab from "./components/SettingsTab";
import ActivityTab from "./components/ActivityTab";


export default function App() {
  const [activeTab, setActiveTab] = useState<Tab>("dashboard");
  const [stats, setStats] = useState<StatItem | null>(null);
  const [monitoredPaths, setMonitoredPaths] = useState<string[]>([]);
  const [filesList, setFilesList] = useState<FileItem[]>([]);
  const [timelineFiles, setTimelineFiles] = useState<any[]>([]);
  const [memoriesList, setMemoriesList] = useState<MemoryItem[]>([]);
  const [chatMessages, setChatMessages] = useState<ChatMessage[]>([]);
  const [chatLoading, setChatLoading] = useState(false);
  const [initialChatQuery, setInitialChatQuery] = useState("");
  const [useCloud, setUseCloud] = useState(false);
  const [appSettings, setAppSettings] = useState({
    gemini_api_key: "",
    gemini_api_keys: "",
    ollama_llm_model: "",
    ollama_embed_model: "",
    chunk_size: 1000,
    chunk_overlap: 100,
    rag_limit: 5,
    search_limit: 10,
    active_llm_provider: "ollama",
    active_llm_model: "",
    openrouter_api_key: "",
    groq_api_key: "",
    github_token: "",
    cloudflare_token: "",
    cloudflare_account_id: "",
    cerebras_api_key: ""
  });

  const handleStartChat = (query: string) => {
    setActiveTab("chat");
    setInitialChatQuery(query);
  };

  const fetchData = useCallback(async () => {
    try {
      const [statsRes, pathsRes, filesRes, settingsRes, timelineRes, memoriesRes] = await Promise.all([
        axios.get(`${API_BASE}/stats/dashboard`),
        axios.get(`${API_BASE}/files/monitored`),
        axios.get(`${API_BASE}/files/list`),
        axios.get(`${API_BASE}/files/settings`),
        axios.get(`${API_BASE}/stats/timeline`),
        axios.get(`${API_BASE}/memory`)
      ]);
      setStats(statsRes.data);
      setMonitoredPaths(pathsRes.data);
      setFilesList(filesRes.data);
      setAppSettings(settingsRes.data);
      setTimelineFiles(timelineRes.data);
      setMemoriesList(memoriesRes.data);
    } catch (e) {
      console.error("Error fetching data:", e);
    }
  }, []);

  useEffect(() => { fetchData(); }, [fetchData]);

  const renderTab = () => {
    switch (activeTab) {
      case "dashboard":
        return (
          <DashboardTab
            stats={stats}
            memoriesList={memoriesList}
            onRefresh={fetchData}
            onStartChat={handleStartChat}
            onNavigateToTab={setActiveTab}
          />
        );
      case "chat":
        return (
          <ChatTab
            chatMessages={chatMessages}
            setChatMessages={setChatMessages}
            chatLoading={chatLoading}
            setChatLoading={setChatLoading}
            useCloud={useCloud}
            setUseCloud={setUseCloud}
            initialChatQuery={initialChatQuery}
            setInitialChatQuery={setInitialChatQuery}
          />
        );
      case "files":
        return (
          <FilesTab
            monitoredPaths={monitoredPaths}
            setMonitoredPaths={setMonitoredPaths}
            filesList={filesList}
            onRefresh={fetchData}
          />
        );
      case "topics":
        return <TopicsTab onRefresh={fetchData} />;
      case "decision":
        return <ThinkingTab memoriesList={memoriesList} onRefresh={fetchData} />;
      case "settings":
        return (
          <SettingsTab
            appSettings={appSettings}
            setAppSettings={setAppSettings}
            memoriesList={memoriesList}
            onRefresh={fetchData}
          />
        );
      case "logs":
        return <ActivityTab timelineFiles={timelineFiles} />;
    }
  };

  return (
    <div className="app-container">
      <Sidebar activeTab={activeTab} setActiveTab={setActiveTab} />
      <div className="main-content">
        <Header activeTab={activeTab} stats={stats} />
        <div className="content-body">
          {renderTab()}
        </div>
      </div>
    </div>
  );
}
