import { useState, useEffect, useRef } from "react";
import Markdown from "react-markdown";
import { MessageSquare, Activity, Bookmark, Terminal } from "lucide-react";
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
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [chatMessages, chatLoading]);

  const sendMessage = async (text: string) => {
    if (!text.trim()) return;

    const userMsg: ChatMessage = { role: "user", content: text };
    setChatMessages((prev) => [...prev, userMsg]);
    setChatLoading(true);

    try {
      const res = await axios.post(`${API_BASE}/search/qa`, {
        query: userMsg.content,
        limit: 5,
        use_cloud: useCloud
      });
      const routing = res.data.routing;
      const routingBadge = routing ? `\n\n_🔧 ${routing.intent} → ${routing.model} (${routing.confidence})_` : "";
      const assistantMsg: ChatMessage = {
        role: "assistant",
        content: res.data.answer + routingBadge,
        sources: res.data.sources
      };
      setChatMessages((prev) => [...prev, assistantMsg]);

      // Tự động lưu Q&A vào Ký ức (SQLite + Vector LanceDB) để cải thiện câu trả lời cho lần sau
      try {
        await axios.post(`${API_BASE}/memory`, {
          key: userMsg.content,
          value: res.data.answer,
          type: "qa_history"
        });
      } catch (memErr) {
        console.error("Lỗi tự động lưu ký ức QA:", memErr);
      }
    } catch (err: any) {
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
    <div className="chat-container fade-in">
      <div className="chat-messages">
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
                        >
                          <Terminal size={12} /> Xác nhận thực thi
                        </button>
                        <button
                          onClick={() => setPendingShell(null)}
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

                {msg.role === "assistant" && idx > 0 && (
                  <button
                    style={{
                      position: "absolute", right: "10px", bottom: "-15px",
                      background: "var(--bg-tertiary)", border: "1px solid var(--border-color)",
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
                        {s.filename} (Score: {s.rrf_score.toFixed(3)})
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

      <div className="chat-input-area">
        <form onSubmit={handleSendMessage} style={{ display: "flex", gap: "12px" }}>
          <input
            type="text"
            className="form-input"
            style={{ flex: 1 }}
            placeholder="Nhập câu hỏi của bạn..."
            value={chatInput}
            onChange={(e) => setChatInput(e.target.value)}
            disabled={chatLoading}
          />
          <label style={{ display: "flex", alignItems: "center", gap: "6px", fontSize: "13px", color: "var(--text-secondary)" }}>
            <input
              type="checkbox"
              checked={useCloud}
              onChange={(e) => setUseCloud(e.target.checked)}
            />
            Gemini Cloud
          </label>
          <label style={{ display: "flex", alignItems: "center", gap: "6px", fontSize: "13px", color: "#ef4444", fontWeight: 600 }}>
            <input
              type="checkbox"
              checked={isAdminMode}
              onChange={(e) => setIsAdminMode(e.target.checked)}
            />
            Admin Auto-Run (Tự động chạy)
          </label>
          <button type="submit" className="btn btn-primary" disabled={chatLoading || !chatInput.trim()}>
            Gửi
          </button>
        </form>
      </div>
    </div>
  );
}
