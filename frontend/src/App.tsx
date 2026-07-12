import { useState, useEffect, useCallback } from "react";
import axios from "axios";
import type { StatItem, FileItem, ChatMessage, GraphNode, GraphEdge, MemoryItem } from "./types";
import { API_BASE } from "./types";
import Sidebar from "./components/Sidebar";
import Header from "./components/Header";
import DashboardTab from "./components/DashboardTab";
import ChatTab from "./components/ChatTab";
import FilesTab from "./components/FilesTab";
import GraphTab from "./components/GraphTab";
import TimelineTab from "./components/TimelineTab";
import DecisionTab from "./components/DecisionTab";
import ThinkingTab from "./components/ThinkingTab";
import SettingsTab from "./components/SettingsTab";
import LogsTab from "./components/LogsTab";

type Tab = "dashboard" | "chat" | "files" | "graph" | "timeline" | "decision" | "settings" | "logs";

export default function App() {
  const [activeTab, setActiveTab] = useState<Tab>("dashboard");
  const [stats, setStats] = useState<StatItem | null>(null);
  const [monitoredPaths, setMonitoredPaths] = useState<string[]>([]);
  const [filesList, setFilesList] = useState<FileItem[]>([]);
  const [timelineFiles, setTimelineFiles] = useState<any[]>([]);
  const [memoriesList, setMemoriesList] = useState<MemoryItem[]>([]);
  const [graphData, setGraphData] = useState<{ nodes: GraphNode[]; edges: GraphEdge[] }>({ nodes: [], edges: [] });
  const [chatMessages, setChatMessages] = useState<ChatMessage[]>([]);
  const [chatLoading, setChatLoading] = useState(false);
  const [useCloud, setUseCloud] = useState(false);
  const [appSettings, setAppSettings] = useState({ gemini_api_key: "", ollama_llm_model: "", ollama_embed_model: "" });

  const fetchData = useCallback(async () => {
    try {
      const [statsRes, pathsRes, filesRes, settingsRes, timelineRes, memoriesRes] = await Promise.all([
        axios.get(`${API_BASE}/stats/dashboard`),
        axios.get(`${API_BASE}/files/monitored`),
        axios.get(`${API_BASE}/files/list`),
        axios.get(`${API_BASE}/files/settings`),
        axios.get(`${API_BASE}/stats/timeline`),
        axios.get(`${API_BASE}/search/memories`)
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

  useEffect(() => {
    if (activeTab === "graph") {
      axios.get(`${API_BASE}/stats/graph`)
        .then((res) => setGraphData(res.data))
        .catch((err) => console.error("Error loading knowledge graph:", err));
    }
  }, [activeTab]);

  const renderTab = () => {
    switch (activeTab) {
      case "dashboard":
        return <DashboardTab stats={stats} memoriesList={memoriesList} onRefresh={fetchData} />;
      case "chat":
        return (
          <ChatTab
            chatMessages={chatMessages}
            setChatMessages={setChatMessages}
            chatLoading={chatLoading}
            setChatLoading={setChatLoading}
            useCloud={useCloud}
            setUseCloud={setUseCloud}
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
      case "graph":
        return <GraphTab graphData={graphData} />;
      case "timeline":
        return <TimelineTab timelineFiles={timelineFiles} />;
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
        return <LogsTab />;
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
