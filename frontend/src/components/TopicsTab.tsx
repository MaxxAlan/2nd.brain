import { useState, useEffect, useCallback } from "react";
import {
  FolderTree,
  Plus,
  Trash2,
  ChevronRight,
  ChevronDown,
  Link,
  FileText,
  X,
  Palette,
} from "lucide-react";
import type { Topic } from "../types";
import { API_BASE } from "../types";
import axios from "axios";

interface TopicsTabProps {
  onRefresh?: () => void;
}

const PRESET_COLORS = [
  "#6366f1", "#8b5cf6", "#a855f7", "#ec4899", "#f43f5e",
  "#f97316", "#eab308", "#22c55e", "#10b981", "#06b6d4",
  "#3b82f6", "#64748b",
];

export default function TopicsTab({ onRefresh }: TopicsTabProps) {
  const [topics, setTopics] = useState<Topic[]>([]);
  const [flatTopics, setFlatTopics] = useState<{ id: string; name: string; parent_id: string | null }[]>([]);
  const [expanded, setExpanded] = useState<Set<string>>(new Set());
  const [selectedTopic, setSelectedTopic] = useState<string | null>(null);
  const [topicFiles, setTopicFiles] = useState<any[]>([]);
  const [showCreate, setShowCreate] = useState(false);
  const [showAssign, setShowAssign] = useState(false);
  const [newName, setNewName] = useState("");
  const [newDesc, setNewDesc] = useState("");
  const [newColor, setNewColor] = useState("#6366f1");
  const [parentId, setParentId] = useState<string | null>(null);
  const [allFiles, setAllFiles] = useState<any[]>([]);
  const [selectedFiles, setSelectedFiles] = useState<number[]>([]);
  const [loading, setLoading] = useState(false);

  const fetchTopics = useCallback(async () => {
    try {
      const [treeRes, flatRes] = await Promise.all([
        axios.get(`${API_BASE}/topics`),
        axios.get(`${API_BASE}/topics/flat`),
      ]);
      setTopics(treeRes.data);
      setFlatTopics(flatRes.data);
    } catch (err) {
      console.error("Failed to fetch topics:", err);
    }
  }, []);

  useEffect(() => { fetchTopics(); }, [fetchTopics]);

  useEffect(() => {
    if (selectedTopic) {
      axios.get(`${API_BASE}/topics/${selectedTopic}/files`)
        .then(r => setTopicFiles(r.data))
        .catch(() => setTopicFiles([]));
    }
  }, [selectedTopic]);

  const toggleExpand = (id: string) => {
    setExpanded(prev => {
      const next = new Set(prev);
      next.has(id) ? next.delete(id) : next.add(id);
      return next;
    });
  };

  const handleCreate = async () => {
    if (!newName.trim()) return;
    setLoading(true);
    try {
      await axios.post(`${API_BASE}/topics`, {
        name: newName.trim(),
        description: newDesc,
        parent_id: parentId || null,
        color: newColor,
      });
      setShowCreate(false);
      setNewName("");
      setNewDesc("");
      setParentId(null);
      fetchTopics();
      onRefresh?.();
    } catch (err: any) {
      alert(err.response?.data?.detail || "Lỗi tạo chủ đề");
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async (id: string, name: string) => {
    if (!window.confirm(`Xóa chủ đề "${name}"? Files sẽ được giữ lại.`)) return;
    try {
      await axios.delete(`${API_BASE}/topics/${id}`);
      if (selectedTopic === id) {
        setSelectedTopic(null);
        setTopicFiles([]);
      }
      fetchTopics();
      onRefresh?.();
    } catch (err) {
      console.error(err);
    }
  };

  const handleAssign = async () => {
    if (!selectedTopic || selectedFiles.length === 0) return;
    setLoading(true);
    try {
      await axios.post(`${API_BASE}/topics/${selectedTopic}/files`, { file_ids: selectedFiles });
      const r = await axios.get(`${API_BASE}/topics/${selectedTopic}/files`);
      setTopicFiles(r.data);
      setShowAssign(false);
      setSelectedFiles([]);
      fetchTopics();
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleUnassign = async (fileId: number) => {
    if (!selectedTopic) return;
    try {
      await axios.delete(`${API_BASE}/topics/${selectedTopic}/files/${fileId}`);
      setTopicFiles(prev => prev.filter(f => f.id !== fileId));
      fetchTopics();
    } catch (err) {
      console.error(err);
    }
  };

  const openAssignDialog = async () => {
    try {
      const res = await axios.get(`${API_BASE}/files/list`);
      setAllFiles(res.data);
      setSelectedFiles([]);
      setShowAssign(true);
    } catch (err) {
      console.error(err);
    }
  };

  const renderTree = (items: Topic[], depth: number = 0) => {
    return items.map(topic => {
      const isExpanded = expanded.has(topic.id);
      const isSelected = selectedTopic === topic.id;
      const hasChildren = topic.children && topic.children.length > 0;

      return (
        <div key={topic.id}>
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: "6px",
              padding: "6px 8px",
              paddingLeft: `${12 + depth * 20}px`,
              borderRadius: "6px",
              cursor: "pointer",
              background: isSelected ? `${topic.color}18` : "transparent",
              border: isSelected ? `1px solid ${topic.color}40` : "1px solid transparent",
              transition: "all 0.15s",
              marginBottom: "2px",
            }}
            onClick={() => setSelectedTopic(topic.id)}
          >
            {hasChildren ? (
              <span
                onClick={(e) => { e.stopPropagation(); toggleExpand(topic.id); }}
                style={{ cursor: "pointer", color: "var(--text-muted)", width: "16px", display: "flex" }}
              >
                {isExpanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
              </span>
            ) : (
              <span style={{ width: "16px" }} />
            )}

            <span style={{ fontSize: "14px" }}>{topic.icon}</span>

            <span style={{
              flex: 1,
              fontSize: "13px",
              fontWeight: isSelected ? "600" : "400",
              color: isSelected ? topic.color : "var(--text-primary)",
              overflow: "hidden",
              textOverflow: "ellipsis",
              whiteSpace: "nowrap",
            }}>
              {topic.name}
            </span>

            <span style={{
              fontSize: "11px",
              color: "var(--text-muted)",
              background: "var(--bg-tertiary)",
              padding: "1px 6px",
              borderRadius: "10px",
              minWidth: "20px",
              textAlign: "center",
            }}>
              {topic.file_count}
            </span>

            <button
              onClick={(e) => { e.stopPropagation(); handleDelete(topic.id, topic.name); }}
              style={{
                background: "none", border: "none", color: "#ef4444", cursor: "pointer",
                padding: "2px", opacity: 0.5, display: "flex",
              }}
              title="Xóa chủ đề"
            >
              <Trash2 size={12} />
            </button>
          </div>

          {isExpanded && hasChildren && renderTree(topic.children, depth + 1)}
        </div>
      );
    });
  };

  return (
    <div style={{ display: "flex", height: "calc(100vh - 140px)", gap: "16px" }}>
      {/* Left: Topic Tree */}
      <div style={{
        width: "320px",
        background: "var(--bg-secondary)",
        borderRadius: "12px",
        border: "1px solid var(--border-color)",
        display: "flex",
        flexDirection: "column",
        overflow: "hidden",
      }}>
        <div style={{
          padding: "16px",
          borderBottom: "1px solid var(--border-color)",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
        }}>
          <div style={{ display: "flex", alignItems: "center", gap: "8px", fontWeight: 600, fontSize: "15px" }}>
            <FolderTree size={18} style={{ color: "var(--color-indigo)" }} />
            Chủ đề
          </div>
          <button
            onClick={() => { setShowCreate(true); setParentId(selectedTopic); }}
            style={{
              background: "var(--color-indigo)", color: "white", border: "none",
              borderRadius: "6px", padding: "4px 10px", cursor: "pointer",
              fontSize: "12px", fontWeight: 600, display: "flex", alignItems: "center", gap: "4px",
            }}
          >
            <Plus size={14} /> Tạo mới
          </button>
        </div>

        <div style={{ flex: 1, overflowY: "auto", padding: "8px" }}>
          {topics.length === 0 ? (
            <div style={{ textAlign: "center", color: "var(--text-muted)", padding: "40px 20px" }}>
              <FolderTree size={36} style={{ margin: "0 auto 12px", opacity: 0.3 }} />
              <p style={{ fontSize: "13px" }}>Chưa có chủ đề nào.</p>
              <p style={{ fontSize: "12px", marginTop: "4px" }}>Tạo chủ đề để tổ chức files theo lĩnh vực.</p>
            </div>
          ) : (
            renderTree(topics)
          )}
        </div>
      </div>

      {/* Right: Topic Detail */}
      <div style={{ flex: 1, display: "flex", flexDirection: "column", gap: "16px" }}>
        {selectedTopic ? (
          <>
            {/* Header */}
            <div style={{
              background: "var(--bg-secondary)",
              borderRadius: "12px",
              border: "1px solid var(--border-color)",
              padding: "20px",
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
            }}>
              <div>
                <h3 style={{ fontSize: "18px", fontWeight: 600, margin: 0 }}>
                  {flatTopics.find(t => t.id === selectedTopic)?.name}
                </h3>
                <p style={{ fontSize: "13px", color: "var(--text-secondary)", margin: "4px 0 0" }}>
                  {topicFiles.length} files · {flatTopics.find(t => t.parent_id === selectedTopic)?.name ? `Con của: ${flatTopics.find(t => t.id === selectedTopic && t.parent_id)?.name || ""}` : "Chủ đề gốc"}
                </p>
              </div>
              <button
                onClick={openAssignDialog}
                style={{
                  background: "var(--color-emerald)", color: "white", border: "none",
                  borderRadius: "8px", padding: "8px 16px", cursor: "pointer",
                  fontSize: "13px", fontWeight: 600, display: "flex", alignItems: "center", gap: "6px",
                }}
              >
                <FileText size={14} /> Thêm files
              </button>
            </div>

            {/* Files list */}
            <div style={{
              flex: 1,
              background: "var(--bg-secondary)",
              borderRadius: "12px",
              border: "1px solid var(--border-color)",
              overflow: "auto",
            }}>
              {topicFiles.length === 0 ? (
                <div style={{ textAlign: "center", color: "var(--text-muted)", padding: "60px 20px" }}>
                  <FileText size={36} style={{ margin: "0 auto 12px", opacity: 0.3 }} />
                  <p>Chưa có file nào trong chủ đề này.</p>
                  <p style={{ fontSize: "12px", marginTop: "4px" }}>Nhấn "Thêm files" để gán file vào chủ đề.</p>
                </div>
              ) : (
                <div style={{ padding: "12px" }}>
                  {topicFiles.map((f: any) => (
                    <div
                      key={f.id}
                      style={{
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "space-between",
                        padding: "10px 14px",
                        borderRadius: "8px",
                        marginBottom: "4px",
                        background: "var(--bg-tertiary)",
                      }}
                    >
                      <div style={{ display: "flex", alignItems: "center", gap: "10px", flex: 1, minWidth: 0 }}>
                        <FileText size={16} style={{ color: "var(--color-indigo)", flexShrink: 0 }} />
                        <div style={{ minWidth: 0 }}>
                          <div style={{ fontSize: "13px", fontWeight: 500, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                            {f.filename}
                          </div>
                          <div style={{ fontSize: "11px", color: "var(--text-muted)", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                            {f.path}
                          </div>
                        </div>
                      </div>
                      <button
                        onClick={() => handleUnassign(f.id)}
                        style={{
                          background: "none", border: "none", color: "#ef4444",
                          cursor: "pointer", padding: "4px", opacity: 0.5, display: "flex",
                        }}
                        title="Gỡ file khỏi chủ đề"
                      >
                        <X size={14} />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </>
        ) : (
          <div style={{
            flex: 1,
            background: "var(--bg-secondary)",
            borderRadius: "12px",
            border: "1px solid var(--border-color)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            flexDirection: "column",
            gap: "12px",
          }}>
            <FolderTree size={48} style={{ color: "var(--text-muted)", opacity: 0.3 }} />
            <p style={{ color: "var(--text-muted)" }}>Chọn chủ đề bên trái để xem chi tiết</p>
          </div>
        )}
      </div>

      {/* Create Topic Modal */}
      {showCreate && (
        <div style={{
          position: "fixed", inset: 0, background: "rgba(0,0,0,0.6)", zIndex: 100,
          display: "flex", alignItems: "center", justifyContent: "center",
        }} onClick={() => setShowCreate(false)}>
          <div style={{
            background: "var(--bg-secondary)", borderRadius: "16px", padding: "24px",
            width: "420px", border: "1px solid var(--border-color)", boxShadow: "var(--shadow-lg)",
          }} onClick={e => e.stopPropagation()}>
            <h3 style={{ margin: "0 0 16px", fontSize: "16px" }}>Tạo chủ đề mới</h3>

            <div style={{ marginBottom: "12px" }}>
              <label style={{ fontSize: "12px", color: "var(--text-secondary)", marginBottom: "4px", display: "block" }}>Tên chủ đề</label>
              <input
                type="text"
                value={newName}
                onChange={e => setNewName(e.target.value)}
                placeholder="VD: Machine Learning, Dự án A..."
                style={{
                  width: "100%", padding: "8px 12px", borderRadius: "8px",
                  border: "1px solid var(--border-color)", background: "var(--bg-tertiary)",
                  color: "var(--text-primary)", fontSize: "14px", boxSizing: "border-box",
                }}
                onKeyDown={e => e.key === "Enter" && handleCreate()}
                autoFocus
              />
            </div>

            <div style={{ marginBottom: "12px" }}>
              <label style={{ fontSize: "12px", color: "var(--text-secondary)", marginBottom: "4px", display: "block" }}>Mô tả (tùy chọn)</label>
              <textarea
                value={newDesc}
                onChange={e => setNewDesc(e.target.value)}
                placeholder="Mô tả ngắn về chủ đề..."
                rows={2}
                style={{
                  width: "100%", padding: "8px 12px", borderRadius: "8px",
                  border: "1px solid var(--border-color)", background: "var(--bg-tertiary)",
                  color: "var(--text-primary)", fontSize: "13px", resize: "vertical",
                  boxSizing: "border-box", fontFamily: "inherit",
                }}
              />
            </div>

            <div style={{ marginBottom: "12px" }}>
              <label style={{ fontSize: "12px", color: "var(--text-secondary)", marginBottom: "4px", display: "block" }}>Thuộc chủ đề cha</label>
              <select
                value={parentId || ""}
                onChange={e => setParentId(e.target.value || null)}
                style={{
                  width: "100%", padding: "8px 12px", borderRadius: "8px",
                  border: "1px solid var(--border-color)", background: "var(--bg-tertiary)",
                  color: "var(--text-primary)", fontSize: "13px", boxSizing: "border-box",
                }}
              >
                <option value="">Không (chủ đề gốc)</option>
                {flatTopics.map(t => (
                  <option key={t.id} value={t.id}>{t.name}</option>
                ))}
              </select>
            </div>

            <div style={{ marginBottom: "20px" }}>
              <label style={{ fontSize: "12px", color: "var(--text-secondary)", marginBottom: "6px", display: "flex", alignItems: "center", gap: "4px" }}>
                <Palette size={12} /> Màu
              </label>
              <div style={{ display: "flex", gap: "6px", flexWrap: "wrap" }}>
                {PRESET_COLORS.map(c => (
                  <div
                    key={c}
                    onClick={() => setNewColor(c)}
                    style={{
                      width: "24px", height: "24px", borderRadius: "50%", background: c,
                      cursor: "pointer", border: newColor === c ? "2px solid white" : "2px solid transparent",
                      transition: "border 0.15s",
                    }}
                  />
                ))}
              </div>
            </div>

            <div style={{ display: "flex", gap: "8px", justifyContent: "flex-end" }}>
              <button
                onClick={() => setShowCreate(false)}
                style={{
                  padding: "8px 16px", borderRadius: "8px", border: "1px solid var(--border-color)",
                  background: "var(--bg-tertiary)", color: "var(--text-secondary)", cursor: "pointer",
                  fontSize: "13px",
                }}
              >
                Hủy
              </button>
              <button
                onClick={handleCreate}
                disabled={loading || !newName.trim()}
                style={{
                  padding: "8px 16px", borderRadius: "8px", border: "none",
                  background: "var(--color-indigo)", color: "white", cursor: "pointer",
                  fontSize: "13px", fontWeight: 600, opacity: loading || !newName.trim() ? 0.5 : 1,
                }}
              >
                {loading ? "Đang tạo..." : "Tạo chủ đề"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Assign Files Modal */}
      {showAssign && (
        <div style={{
          position: "fixed", inset: 0, background: "rgba(0,0,0,0.6)", zIndex: 100,
          display: "flex", alignItems: "center", justifyContent: "center",
        }} onClick={() => setShowAssign(false)}>
          <div style={{
            background: "var(--bg-secondary)", borderRadius: "16px", padding: "24px",
            width: "520px", maxHeight: "70vh", display: "flex", flexDirection: "column",
            border: "1px solid var(--border-color)", boxShadow: "var(--shadow-lg)",
          }} onClick={e => e.stopPropagation()}>
            <h3 style={{ margin: "0 0 16px", fontSize: "16px" }}>Thêm files vào chủ đề</h3>

            <div style={{ flex: 1, overflow: "auto", marginBottom: "16px" }}>
              {allFiles.length === 0 ? (
                <p style={{ color: "var(--text-muted)", textAlign: "center", padding: "20px" }}>Không có file nào.</p>
              ) : (
                allFiles.map(f => {
                  const alreadyAssigned = topicFiles.some(tf => tf.id === f.id);
                  const isSelected = selectedFiles.includes(f.id);
                  return (
                    <div
                      key={f.id}
                      onClick={() => {
                        if (alreadyAssigned) return;
                        setSelectedFiles(prev =>
                          isSelected ? prev.filter(x => x !== f.id) : [...prev, f.id]
                        );
                      }}
                      style={{
                        display: "flex", alignItems: "center", gap: "10px",
                        padding: "8px 12px", borderRadius: "6px", marginBottom: "2px",
                        cursor: alreadyAssigned ? "default" : "pointer",
                        background: isSelected ? "rgba(99,102,241,0.12)" : alreadyAssigned ? "rgba(16,185,129,0.08)" : "transparent",
                        opacity: alreadyAssigned ? 0.5 : 1,
                      }}
                    >
                      <input
                        type="checkbox"
                        checked={isSelected || alreadyAssigned}
                        disabled={alreadyAssigned}
                        onChange={() => {}}
                        style={{ accentColor: "var(--color-indigo)" }}
                      />
                      <FileText size={14} style={{ color: "var(--text-muted)", flexShrink: 0 }} />
                      <span style={{ fontSize: "13px", flex: 1, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                        {f.filename}
                      </span>
                      {alreadyAssigned && (
                        <span style={{ fontSize: "11px", color: "var(--color-emerald)" }}>đã có</span>
                      )}
                    </div>
                  );
                })
              )}
            </div>

            <div style={{ display: "flex", gap: "8px", justifyContent: "flex-end" }}>
              <button
                onClick={() => setShowAssign(false)}
                style={{
                  padding: "8px 16px", borderRadius: "8px", border: "1px solid var(--border-color)",
                  background: "var(--bg-tertiary)", color: "var(--text-secondary)", cursor: "pointer", fontSize: "13px",
                }}
              >
                Hủy
              </button>
              <button
                onClick={handleAssign}
                disabled={loading || selectedFiles.length === 0}
                style={{
                  padding: "8px 16px", borderRadius: "8px", border: "none",
                  background: "var(--color-emerald)", color: "white", cursor: "pointer",
                  fontSize: "13px", fontWeight: 600, opacity: loading || selectedFiles.length === 0 ? 0.5 : 1,
                }}
              >
                {loading ? "Đang thêm..." : `Thêm ${selectedFiles.length} files`}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
