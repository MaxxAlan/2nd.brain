import type { GraphNode, GraphEdge } from "../types";
import GraphCanvas from "./GraphCanvas";

interface GraphTabProps {
  graphData: { nodes: GraphNode[]; edges: GraphEdge[] };
}

export default function GraphTab({ graphData }: GraphTabProps) {
  return (
    <div className="fade-in">
      <div className="card">
        <h2>Knowledge Graph</h2>
        <p style={{ color: "var(--text-secondary)", marginBottom: "16px" }}>
          Mối quan hệ tự động bóc tách từ các Project, code structure, thư viện import và cả **lịch sử commit Git**.
        </p>
        <div style={{ display: "flex", flexWrap: "wrap", gap: "10px", marginBottom: "16px" }}>
          <span className="graph-badge project">Project</span>
          <span className="graph-badge file">File</span>
          <span className="graph-badge" style={{ backgroundColor: "rgba(99,102,241,0.1)", borderColor: "rgba(99,102,241,0.3)", color: "#a5b4fc" }}>Chủ đề</span>
          <span className="graph-badge library">Library/Import</span>
          <span className="graph-badge class">Class</span>
          <span className="graph-badge function">Function</span>
          <span className="graph-badge commit" style={{ backgroundColor: "rgba(244, 63, 94, 0.1)", borderColor: "rgba(244, 63, 94, 0.3)", color: "#fca5a5" }}>Commit</span>
          <span className="graph-badge author" style={{ backgroundColor: "rgba(234, 179, 8, 0.1)", borderColor: "rgba(234, 179, 8, 0.3)", color: "#fef08a" }}>Author</span>
          <span style={{ fontSize: "11px", color: "var(--text-muted)", display: "flex", alignItems: "center", gap: "4px" }}>
            ── Contains &nbsp; <span style={{ borderBottom: "2px dashed rgba(234,179,8,0.4)", width: "20px", display: "inline-block" }} /> Cross-link
          </span>
        </div>
        <GraphCanvas nodes={graphData.nodes} edges={graphData.edges} />
      </div>
    </div>
  );
}
