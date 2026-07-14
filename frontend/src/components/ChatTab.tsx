import { useState, useEffect, useRef } from "react";
import Markdown from "react-markdown";
import { MessageSquare, Activity, Bookmark, Terminal, Paperclip, Loader } from "lucide-react";
import type { ChatMessage } from "../types";
import { API_BASE } from "../types";
import axios from "axios";

interface ChatTabProps {
  chatMessages: ChatMessage[];
  setChatMessages: React.Dispatch<React.SetStateAction<ChatMessage[]>>;
  chatLoading: boolean;
  setChatLoading: React.Dispatch<React.SetStateAction<boolean>>;
  useCloud: boolean;
  setUseCloud: React.Dispatch<React.SetStateAction<boolean>>;
  initialChatQuery?: string;
  setInitialChatQuery?: (q: string) => void;
}

export default function ChatTab({
  chatMessages,
  setChatMessages,
  chatLoading,
  setChatLoading,
  useCloud,
  setUseCloud,
  initialChatQuery,
  setInitialChatQuery,
}: ChatTabProps) {
  const [chatInput, setChatInput] = useState("");
  const [pendingOpencode, setPendingOpencode] = useState<{ task: string; msgIdx: number } | null>(null);
  const [opencodeLoading, setOpencodeLoading] = useState(false);
  const [shellLoading, setShellLoading] = useState(false);
  const [pendingShell, setPendingShell] = useState<{ command: string; msgIdx: number } | null>(null);
  const [isAdminMode, setIsAdminMode] = useState(false);
  const [executedMsgIndices, setExecutedMsgIndices] = useState<number[]>([]);

  // Attachment states
  const [uploading, setUploading] = useState(false);
  const [uploadFile, setUploadFile] = useState<string>("");
  const [focusedFile, setFocusedFile] = useState<{ name: string; path: string } | null>(null);
  const [sessions, setSessions] = useState<{ id: string; title: string; created_at: number }[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);

  const fetchSessions = async () => {
    try {
      const res = await axios.get(`${API_BASE}/chat/sessions`);
      setSessions(res.data);
      if (res.data.length > 0) {
        setActiveSessionId(res.data[0].id);
      } else {
        await createNewSession();
      }
    } catch (err) {
      console.error("Lỗi lấy danh sách cuộc trò chuyện:", err);
    }
  };

  const createNewSession = async () => {
    const randomId = crypto.randomUUID();
    try {
      const res = await axios.post(`${API_BASE}/chat/sessions`, {
        id: randomId,
        title: "Cuộc trò chuyện mới"
      });
      setSessions(prev => [res.data, ...prev]);
      setActiveSessionId(randomId);
      setChatMessages([]);
    } catch (err) {
      console.error("Lỗi tạo cuộc trò chuyện mới:", err);
    }
  };

  const handleDeleteSession = async (sid: string, e: React.MouseEvent) => {
    e.stopPropagation();
    if (!window.confirm("Bạn có chắc chắn muốn xóa cuộc hội thoại này?")) return;
    try {
      await axios.delete(`${API_BASE}/chat/sessions/${sid}`);
      setSessions(prev => {
        const updated = prev.filter(s => s.id !== sid);
        if (activeSessionId === sid) {
          if (updated.length > 0) {
            setActiveSessionId(updated[0].id);
          } else {
            setActiveSessionId(null);
            setChatMessages([]);
          }
        }
        return updated;
      });
    } catch (err) {
      console.error("Lỗi xóa cuộc trò chuyện:", err);
    }
  };

  useEffect(() => {
    fetchSessions();
  }, []);

  useEffect(() => {
    if (activeSessionId) {
      const fetchMessages = async () => {
        setChatLoading(true);
        try {
          const res = await axios.get(`${API_BASE}/chat/sessions/${activeSessionId}/messages`);
          setChatMessages(res.data);
        } catch (err) {
          console.error("Lỗi tải lịch sử tin nhắn:", err);
        } finally {
          setChatLoading(false);
        }
      };
      fetchMessages();
    }
  }, [activeSessionId]);

  const handleFileAttach = async (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      const file = e.target.files[0];
      setUploading(true);
      setUploadFile(file.name);
      
      // Add system message
      setChatMessages((prev) => [
        ...prev,
        { role: "assistant", content: `🔄 *Đang tải lên và phân tích tệp:* **${file.name}**... (AI đang quét nội dung/ảnh và trích xuất embedding)` }
      ]);
      
      const formData = new FormData();
      formData.append("file", file);
      
      try {
        const res = await axios.post(`${API_BASE}/files/upload`, formData, {
          headers: { "Content-Type": "multipart/form-data" }
        });
        
        // Replace loading message with success and description
        setChatMessages((prev) => {
          const filtered = prev.filter(m => !m.content.includes(`*Đang tải lên và phân tích tệp:*`));
          return [
            ...filtered,
            { 
              role: "assistant", 
              content: `✅ **Tải lên và xử lý thành công tệp:** [${file.name}](file://${res.data.file_path})\n\n**Kết quả AI mô tả/tóm tắt:**\n${res.data.indexing_result?.summary || "Đã trích xuất văn bản và vector hóa."}\n\n*Hệ thống đã lưu tệp tin và nạp vào bộ não vector. Bạn có thể hỏi bất kỳ câu hỏi nào liên quan đến tài liệu/ảnh này.*` 
            }
          ];
        });

        // Auto focus/pin this file for subsequent questions!
        setFocusedFile({ name: file.name, path: res.data.file_path });
      } catch (err: any) {
        console.error(err);
        setChatMessages((prev) => {
          const filtered = prev.filter(m => !m.content.includes(`*Đang tải lên và phân tích tệp:*`));
          return [
            ...filtered,
            { 
              role: "assistant", 
              content: `❌ **Tải lên thất bại:** **${file.name}**. Lỗi: ${err.response?.data?.detail || err.message}` 
            }
          ];
        });
      } finally {
        setUploading(false);
        setUploadFile("");
      }
    }
  };
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [chatMessages, chatLoading]);

  const sendMessage = async (text: string) => {
    if (!text.trim()) return;

    let currentSessionId = activeSessionId;
    if (!currentSessionId) {
      const randomId = crypto.randomUUID();
      try {
        const titleText = text.substring(0, 30) + (text.length > 30 ? "..." : "");
        const res = await axios.post(`${API_BASE}/chat/sessions`, {
          id: randomId,
          title: titleText
        });
        setSessions(prev => [res.data, ...prev]);
        setActiveSessionId(randomId);
        currentSessionId = randomId;
      } catch (err) {
        console.error("Lỗi tự động tạo cuộc hội thoại:", err);
        return;
      }
    } else {
      const currentSession = sessions.find(s => s.id === currentSessionId);
      if (currentSession && (currentSession.title === "Cuộc trò chuyện mới" || currentSession.title === "")) {
        const titleText = text.substring(0, 30) + (text.length > 30 ? "..." : "");
        try {
          await axios.post(`${API_BASE}/chat/sessions`, {
            id: currentSessionId,
            title: titleText
          });
          setSessions(prev => prev.map(s => s.id === currentSessionId ? { ...s, title: titleText } : s));
        } catch (err) {
          console.error("Lỗi cập nhật tiêu đề cuộc trò chuyện:", err);
        }
      }
    }

    const userMsg: ChatMessage = { role: "user", content: text };
    setChatMessages((prev) => [...prev, userMsg]);
    setChatLoading(true);

    try {
      const res = await axios.post(`${API_BASE}/chat/sessions/${currentSessionId}/messages`, {
        query: userMsg.content,
        use_cloud: useCloud,
        focus_file_path: focusedFile ? focusedFile.path : undefined
      });
      const routing = res.data.routing;
      const routingBadge = routing ? `\n\n_🔧 ${routing.intent} → ${routing.model} (${routing.confidence})_` : "";
      const assistantMsg: ChatMessage = {
        role: "assistant",
        content: res.data.answer + routingBadge,
        sources: res.data.sources
      };
      setChatMessages((prev) => [...prev, assistantMsg]);
    } catch (err: any) {
      console.error(err);
      setChatMessages((prev) => [
        ...prev,
        { role: "assistant", content: `Lỗi kết nối hoặc xử lý mô hình: ${err?.response?.data?.detail || err.message}` }
      ]);
    } finally {
      setChatLoading(false);
    }
  };

  useEffect(() => {
    if (initialChatQuery && initialChatQuery.trim()) {
      sendMessage(initialChatQuery);
      if (setInitialChatQuery) {
        setInitialChatQuery("");
      }
    }
  }, [initialChatQuery]);

  useEffect(() => {
    if (!isAdminMode || chatMessages.length === 0 || chatLoading) return;
    
    const lastMsgIdx = chatMessages.length - 1;
    const lastMsg = chatMessages[lastMsgIdx];
    if (lastMsg.role !== "assistant") return;
    if (executedMsgIndices.includes(lastMsgIdx)) return;
    
    const ocMatch = lastMsg.content.match(/\[OPENCODE:\s*(.+?)\]/);
    const shellMatch = lastMsg.content.match(/\[SHELL:\s*(.+?)\]/);
    
    if (ocMatch && !opencodeLoading && (!pendingOpencode || pendingOpencode.msgIdx !== lastMsgIdx)) {
      handleExecuteOpencode(ocMatch[1], lastMsgIdx);
    } else if (shellMatch && !shellLoading && (!pendingShell || pendingShell.msgIdx !== lastMsgIdx)) {
      handleExecuteShell(shellMatch[1], lastMsgIdx);
    }
  }, [chatMessages, isAdminMode, chatLoading, opencodeLoading, shellLoading, pendingOpencode, pendingShell, executedMsgIndices]);

  const handleSendMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!chatInput.trim()) return;
    const text = chatInput;
    setChatInput("");
    await sendMessage(text);
  };

  const handleMemorizeMessage = async (question: string, answer: string) => {
    try {
      await axios.post(`${API_BASE}/memory`, { key: question, value: answer, type: "user_preference" });
      alert("Đã lưu giải pháp này vào Ký ức thành công!");
    } catch (e) {
      console.error(e);
    }
  };

  const handleExecuteOpencode = async (task: string, msgIdx: number) => {
    setOpencodeLoading(true);
    setPendingOpencode({ task, msgIdx });
    try {
      const res = await axios.post(`${API_BASE}/opencode/execute`, { prompt: task, timeout: 300, auto: isAdminMode });
      const result = res.data;
      const outputMsg: ChatMessage = {
        role: "assistant",
        content: result.success
          ? `**opencode đã thực thi thành công:**\n\n\`\`\`\n${result.output}\n\`\`\``
          : `**opencode gặp lỗi (exit code ${result.returncode}):**\n\n\`\`\`\n${result.output}\n\`\`\``
      };
      setChatMessages((prev) => [...prev, outputMsg]);
      setExecutedMsgIndices((prev) => [...prev, msgIdx]);
    } catch (err: any) {
      setChatMessages((prev) => [
        ...prev,
        { role: "assistant", content: `Lỗi khi gọi opencode: ${err?.response?.data?.detail || err.message}` }
      ]);
      setExecutedMsgIndices((prev) => [...prev, msgIdx]);
    } finally {
      setOpencodeLoading(false);
      setPendingOpencode(null);
    }
  };

  const handleExecuteShell = async (command: string, msgIdx: number) => {
    setShellLoading(true);
    setPendingShell({ command, msgIdx });
    try {
      const res = await axios.post(`${API_BASE}/opencode/shell`, { command, timeout: 300 });
      const result = res.data;
      const outputMsg: ChatMessage = {
        role: "assistant",
        content: result.success
          ? `**Lệnh đã thực thi thành công:**\n\n\`\`\`\n${result.output}\n\`\`\``
          : `**Lệnh gặp lỗi (exit code ${result.returncode}):**\n\n\`\`\`\n${result.output}\n\`\`\``
      };
      setChatMessages((prev) => [...prev, outputMsg]);
      setExecutedMsgIndices((prev) => [...prev, msgIdx]);
    } catch (err: any) {
      setChatMessages((prev) => [
        ...prev,
        { role: "assistant", content: `Lỗi khi chạy lệnh shell: ${err?.response?.data?.detail || err.message}` }
      ]);
      setExecutedMsgIndices((prev) => [...prev, msgIdx]);
    } finally {
      setShellLoading(false);
      setPendingShell(null);
    }
  };

  return (
    <div className="chat-tab-root" style={{ display: "flex", flex: 1, height: "calc(100vh - 110px)", overflow: "hidden", margin: "-16px" }}>
      {/* Sidebar: Chat Threads list */}
      <div className="chat-sessions-sidebar" style={{
        width: "250px",
        background: "var(--bg-secondary)",
        borderRight: "1px solid var(--border-color)",
        display: "flex",
        flexDirection: "column",
        height: "100%",
        padding: "16px 8px"
      }}>
        <button 
          type="button" 
          className="btn btn-primary" 
          style={{ width: "100%", display: "flex", alignItems: "center", justifyContent: "center", gap: "8px", marginBottom: "16px", height: "40px" }}
          onClick={createNewSession}
        >
          <MessageSquare size={16} /> Cuộc trò chuyện mới
        </button>
        <div style={{ flex: 1, overflowY: "auto" }}>
          {sessions.map(s => (
            <div 
              key={s.id} 
              onClick={() => setActiveSessionId(s.id)}
              style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                padding: "8px 12px",
                borderRadius: "6px",
                marginBottom: "6px",
                cursor: "pointer",
                background: activeSessionId === s.id ? "rgba(99, 102, 241, 0.15)" : "transparent",
                color: activeSessionId === s.id ? "var(--color-indigo)" : "var(--text-primary)",
                border: activeSessionId === s.id ? "1px solid rgba(99, 102, 241, 0.25)" : "1px solid transparent",
                transition: "all 0.2s"
              }}
              className="chat-session-item"
            >
              <span style={{ 
                fontSize: "13px", 
                fontWeight: activeSessionId === s.id ? "600" : "normal",
                whiteSpace: "nowrap",
                overflow: "hidden",
                textOverflow: "ellipsis",
                marginRight: "8px",
                flex: 1
              }}>
                {s.title || "Cuộc trò chuyện mới"}
              </span>
              <button
                type="button"
                style={{
                  background: "none",
                  border: "none",
                  color: "#ef4444",
                  cursor: "pointer",
                  padding: "2px",
                  fontSize: "12px",
                  fontWeight: "bold",
                  opacity: 0.6
                }}
                onClick={(e) => handleDeleteSession(s.id, e)}
                title="Xóa cuộc hội thoại"
              >
                ✕
              </button>
            </div>
          ))}
        </div>
      </div>

      {/* Main Chat Area */}
      <div className="chat-container fade-in" style={{ display: "flex", flexDirection: "column", flex: 1, height: "100%", padding: "16px", overflow: "hidden" }}>
        <div className="chat-messages" style={{ flex: 1, overflowY: "auto" }}>
          {chatMessages.length === 0 && (
            <div style={{ textAlign: "center", color: "var(--text-muted)", marginTop: "40px" }}>
              <MessageSquare size={48} style={{ margin: "0 auto 16px", opacity: 0.3 }} />
              <p style={{ fontSize: "16px" }}>Hỏi bất kỳ điều gì dựa trên dữ liệu các project/tài liệu cục bộ của bạn.</p>
              <p style={{ fontSize: "13px", marginTop: "6px" }}>
                Hệ thống tự động tham chiếu đến phong cách thiết kế, lịch sử Git, và các quyết định kỹ thuật đã lưu!
              </p>
            </div>
          )}
          {chatMessages.map((msg, idx) => {
            const ocMatch = msg.role === "assistant" && msg.content.match(/\[OPENCODE:\s*(.+?)\]/);
            const shellMatch = msg.role === "assistant" && msg.content.match(/\[SHELL:\s*(.+?)\]/);
            
            let displayContent = msg.content;
            if (ocMatch) {
              displayContent = displayContent.replace(ocMatch[0], "").trim();
            } else if (shellMatch) {
              displayContent = displayContent.replace(shellMatch[0], "").trim();
            }

            return (
              <div key={idx} className={`chat-message ${msg.role}`}>
                <div className="chat-bubble" style={{ position: "relative" }}>
                  {msg.role === "assistant" ? <Markdown>{displayContent}</Markdown> : displayContent}
                  
                  {ocMatch && (
                    <div style={{
                      marginTop: "12px",
                      padding: "12px 16px",
                      borderRadius: "10px",
                      background: "linear-gradient(135deg, rgba(99,102,241,0.12), rgba(139,92,246,0.08))",
                      border: "1px solid rgba(99,102,241,0.3)",
                    }}>
                      <div style={{ fontSize: "12px", fontWeight: 600, color: "var(--color-indigo)", marginBottom: "6px" }}>
                        opencode muốn thực thi task:
                      </div>
                      <div style={{ fontSize: "13px", color: "var(--text-primary)", marginBottom: "10px", fontStyle: "italic" }}>
                        "{ocMatch[1]}"
                      </div>
                      {executedMsgIndices.includes(idx) ? (
                        <div style={{ fontSize: "12px", color: "var(--color-emerald, #10b981)", fontWeight: 600, display: "flex", alignItems: "center", gap: "4px" }}>
                          <Terminal size={12} /> ✓ Đã thực thi tự động
                        </div>
                      ) : pendingOpencode?.msgIdx === idx && opencodeLoading ? (
                        <div style={{ fontSize: "12px", color: "var(--text-muted)" }}>
                          <Activity size={12} className="animate-spin" style={{ display: "inline", marginRight: "6px" }} />
                          Đang chạy opencode...
                        </div>
                      ) : (
                        <div style={{ display: "flex", gap: "8px" }}>
                          <button
                            onClick={() => handleExecuteOpencode(ocMatch[1], idx)}
                            style={{
                              padding: "6px 14px", borderRadius: "6px", border: "none",
                              background: "var(--color-indigo)", color: "white",
                              fontSize: "12px", fontWeight: 600, cursor: "pointer",
                              display: "flex", alignItems: "center", gap: "4px",
                            }}
                          >
                            <Terminal size={12} /> Xác nhận thực thi
                          </button>
                          <button
                            onClick={() => setPendingOpencode(null)}
                            style={{
                              padding: "6px 14px", borderRadius: "6px",
                              border: "1px solid var(--border-color)",
                              background: "var(--bg-tertiary)", color: "var(--text-secondary)",
                              fontSize: "12px", cursor: "pointer",
                            }}
                          >
                            Hủy
                          </button>
                        </div>
                      )}
                    </div>
                  )}

                  {shellMatch && (
                    <div style={{
                      marginTop: "12px",
                      padding: "12px 16px",
                      borderRadius: "10px",
                      background: "linear-gradient(135deg, rgba(16,185,129,0.12), rgba(5,150,105,0.08))",
                      border: "1px solid rgba(16,185,129,0.3)",
                    }}>
                      <div style={{ fontSize: "12px", fontWeight: 600, color: "var(--color-emerald)", marginBottom: "6px" }}>
                        Hệ thống muốn thực thi lệnh shell:
                      </div>
                      <div style={{ fontSize: "13px", color: "var(--text-primary)", marginBottom: "10px", fontStyle: "italic", fontFamily: "var(--font-mono)" }}>
                        "{shellMatch[1]}"
                      </div>
                      {executedMsgIndices.includes(idx) ? (
                        <div style={{ fontSize: "12px", color: "var(--color-emerald, #10b981)", fontWeight: 600, display: "flex", alignItems: "center", gap: "4px" }}>
                          <Terminal size={12} /> ✓ Đã thực thi tự động
                        </div>
                      ) : pendingShell?.msgIdx === idx && shellLoading ? (
                        <div style={{ fontSize: "12px", color: "var(--text-muted)" }}>
                          <Activity size={12} className="animate-spin" style={{ display: "inline", marginRight: "6px" }} />
                          Đang chạy lệnh...
                        </div>
                      ) : (
                        <div style={{ display: "flex", gap: "8px" }}>
                          <button
                            onClick={() => handleExecuteShell(shellMatch[1], idx)}
                            style={{
                              padding: "6px 14px", borderRadius: "6px", border: "none",
                              background: "var(--color-emerald)", color: "white",
                              fontSize: "12px", fontWeight: 600, cursor: "pointer",
                              display: "flex", alignItems: "center", gap: "4px",
                            }}
                            disabled={shellLoading}
                          >
                            <Terminal size={12} /> Chạy lệnh
                          </button>
                        </div>
                      )}
                    </div>
                  )}

                  {msg.role === "assistant" && idx > 0 && chatMessages[idx - 1].role === "user" && (
                    <button
                      className="memorize-btn"
                      style={{
                        position: "absolute", right: "8px", bottom: "8px", background: "var(--bg-secondary)",
                        border: "1px solid var(--border-color)",
                        color: "var(--text-secondary)", padding: "2px 8px", borderRadius: "4px",
                        fontSize: "10px", cursor: "pointer", display: "flex", alignItems: "center",
                        gap: "4px", zIndex: 2
                      }}
                      onClick={() => handleMemorizeMessage(chatMessages[idx - 1].content, msg.content)}
                      title="Ghi nhớ giải pháp này vào bộ não của AI"
                    >
                      <Bookmark size={10} /> Ghi nhớ
                    </button>
                  )}
                </div>
                <div className="chat-meta" style={{ marginBottom: "8px" }}>
                  {msg.role === "user" ? "Bạn" : "Hệ thống"}
                </div>
                {msg.sources && msg.sources.length > 0 && (
                  <div className="sources-container" style={{ marginTop: "12px" }}>
                    <div className="sources-title">Nguồn tham chiếu:</div>
                    <div style={{ display: "flex", flexWrap: "wrap" }}>
                      {msg.sources.map((s: any, sIdx: number) => (
                        <div key={sIdx} className="source-item" title={s.path}>
                          {s.filename} (Score: {s.rrf_score?.toFixed(3) || "0.000"})
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            );
          })}
          {chatLoading && (
            <div className="chat-message assistant">
              <div className="chat-bubble" style={{ display: "flex", gap: "8px" }}>
                <Activity size={16} className="animate-spin" /> Đang suy nghĩ dựa trên tài liệu và ký ức của bạn...
              </div>
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>

        <div className="chat-input-area" style={{ display: "flex", flexDirection: "column" }}>
          {focusedFile && (
            <div style={{
              display: "flex",
              alignItems: "center",
              gap: "8px",
              background: "rgba(99, 102, 241, 0.1)",
              border: "1px solid rgba(99, 102, 241, 0.2)",
              borderRadius: "6px",
              padding: "6px 12px",
              margin: "0 0 10px 0",
              fontSize: "12px",
              color: "var(--text-primary)",
              width: "fit-content",
              alignSelf: "flex-start",
              boxShadow: "0 2px 4px rgba(0, 0, 0, 0.1)"
            }}>
              <span>📌 Đang tập trung vào: <strong>{focusedFile.name}</strong></span>
              <button 
                type="button"
                style={{
                  background: "none",
                  border: "none",
                  color: "#ef4444",
                  cursor: "pointer",
                  fontWeight: "bold",
                  padding: "0 2px",
                  marginLeft: "6px"
                }}
                onClick={() => setFocusedFile(null)}
                title="Bỏ ghim tệp"
              >
                ✕
              </button>
            </div>
          )}
          <form onSubmit={handleSendMessage} style={{ display: "flex", gap: "12px", width: "100%", alignItems: "center" }}>
            <button
              type="button"
              className="btn"
              style={{ 
                display: "flex", 
                alignItems: "center", 
                justifyContent: "center",
                background: "var(--bg-tertiary)", 
                border: "1px solid var(--border-color)",
                color: "var(--text-secondary)",
                padding: "0 14px",
                height: "42px",
                borderRadius: "8px",
                cursor: uploading ? "not-allowed" : "pointer"
              }}
              onClick={() => !uploading && document.getElementById("chat-file-attach")?.click()}
              disabled={uploading || chatLoading}
              title="Đính kèm hình ảnh hoặc tài liệu"
            >
              {uploading ? (
                <Loader size={16} className="spin" color="var(--color-indigo)" />
              ) : (
                <Paperclip size={16} />
              )}
            </button>
            <input 
              id="chat-file-attach"
              type="file"
              style={{ display: "none" }}
              onChange={handleFileAttach}
              accept="image/*,.pdf,.txt,.md,.docx"
              disabled={uploading || chatLoading}
            />
            <input
              type="text"
              className="form-input"
              style={{ flex: 1, height: "42px" }}
              placeholder="Nhập câu hỏi của bạn..."
              value={chatInput}
              onChange={(e) => setChatInput(e.target.value)}
              disabled={chatLoading || uploading}
            />
            <label style={{ display: "flex", alignItems: "center", gap: "6px", fontSize: "13px", color: "var(--text-secondary)", userSelect: "none" }}>
              <input
                type="checkbox"
                checked={useCloud}
                onChange={(e) => setUseCloud(e.target.checked)}
              />
              Gemini Cloud
            </label>
            <label style={{ display: "flex", alignItems: "center", gap: "6px", fontSize: "13px", color: "#ef4444", fontWeight: 600, userSelect: "none" }}>
              <input
                type="checkbox"
                checked={isAdminMode}
                onChange={(e) => setIsAdminMode(e.target.checked)}
              />
              Admin Auto-Run (Tự động chạy)
            </label>
            <button type="submit" className="btn btn-primary" style={{ height: "42px" }} disabled={chatLoading || uploading || !chatInput.trim()}>
              Gửi
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
