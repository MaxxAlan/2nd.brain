export const API_BASE = 
  window.location.hostname === "localhost" || window.location.hostname === "127.0.0.1"
    ? (window.location.port === "2406" ? "http://127.0.0.1:8000/api" : "/api")
    : "/api";

export interface StatItem {
  files_count: number;
  chunks_count: number;
  projects_count: number;
  extensions: Record<string, number>;
  ollama: {
    status: string;
    models: string[];
    embed_loaded: boolean;
    llm_loaded: boolean;
  };
}

export interface FileItem {
  id: number;
  path: string;
  filename: string;
  extension: string;
  size_bytes: number;
  last_modified: string;
  indexed_at: string;
  summary: string | null;
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  sources?: any[];
}

export interface GraphNode {
  id: string;
  type: string;
  label: string;
  parent_id?: string | null;
  depth?: number;
  properties?: Record<string, any>;
  x?: number;
  y?: number;
  vx?: number;
  vy?: number;
}

export interface GraphEdge {
  source: string;
  target: string;
  type: string;
  weight?: number;
}

export interface Topic {
  id: string;
  name: string;
  description: string;
  parent_id: string | null;
  color: string;
  icon: string;
  sort_order: number;
  created_at: number;
  updated_at: number;
  file_count: number;
  children: Topic[];
}

export interface MemoryItem {
  id: number;
  type: string;
  key: string;
  value: string;
  timestamp: number;
}

export interface InsightItem {
  id: number;
  category: string;
  title?: string;
  content: string;
  related_files: string[];
  actions?: string[];
  priority?: number;
  is_dismissed: boolean;
  timestamp: number;
}

export interface LogEntry {
  id: number;
  timestamp: number;
  time_str: string;
  date_str: string;
  level: string;
  category: string;
  message: string;
  details: Record<string, any>;
}

export interface LogStats {
  total: number;
  last_hour: number;
  last_24h: number;
  errors_today: number;
  warns_today: number;
  categories: string[];
}

export interface IndexingState {
  running: boolean;
  total: number;
  done: number;
  current_file: string;
  errors: number;
  elapsed: number;
  files_in_db?: number;
  stale_removed?: number;
}

export function formatBytes(bytes: number) {
  if (bytes === 0) return "0 Bytes";
  const k = 1024;
  const sizes = ["Bytes", "KB", "MB", "GB"];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + " " + sizes[i];
}

export type Tab = "dashboard" | "chat" | "files" | "topics" | "graph" | "timeline" | "decision" | "settings" | "logs";

