import { useRef, useEffect, useState } from "react";
import type { GraphNode, GraphEdge } from "../types";

interface GraphCanvasProps {
  nodes: GraphNode[];
  edges: GraphEdge[];
}

export default function GraphCanvas({ nodes, edges }: GraphCanvasProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [hoveredNode, setHoveredNode] = useState<GraphNode | null>(null);
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || nodes.length === 0) return;

    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    let width = canvas.width;
    let height = canvas.height;

    const handleResize = () => {
      if (containerRef.current) {
        width = containerRef.current.clientWidth;
        height = containerRef.current.clientHeight || 500;
        canvas.width = width;
        canvas.height = height;
      }
    };
    handleResize();

    const localNodes: GraphNode[] = nodes.map((node) => ({
      ...node,
      x: node.x ?? Math.random() * width,
      y: node.y ?? Math.random() * height,
      vx: 0,
      vy: 0
    }));

    const nodeMap = new Map<string, GraphNode>();
    localNodes.forEach((node) => nodeMap.set(node.id, node));

    const repelForce = 350;
    const attractForce = 0.06;
    const centerPull = 0.01;
    const damping = 0.85;

    let dragNode: GraphNode | null = null;
    let hoverNodeRef: GraphNode | null = null;

    let scale = 0.9;
    let offsetX = 20;
    let offsetY = 20;

    const stepPhysics = () => {
      for (let i = 0; i < localNodes.length; i++) {
        const nodeA = localNodes[i];
        for (let j = i + 1; j < localNodes.length; j++) {
          const nodeB = localNodes[j];
          const dx = (nodeB.x || 0) - (nodeA.x || 0);
          const dy = (nodeB.y || 0) - (nodeA.y || 0);
          const distSq = dx * dx + dy * dy + 1;
          const dist = Math.sqrt(distSq);

          if (dist < 220) {
            const force = repelForce / distSq;
            const fx = (dx / dist) * force;
            const fy = (dy / dist) * force;
            nodeA.vx = (nodeA.vx || 0) - fx;
            nodeA.vy = (nodeA.vy || 0) - fy;
            nodeB.vx = (nodeB.vx || 0) + fx;
            nodeB.vy = (nodeB.vy || 0) + fy;
          }
        }
      }

      edges.forEach((edge) => {
        const sNode = nodeMap.get(edge.source);
        const tNode = nodeMap.get(edge.target);
        if (sNode && tNode) {
          const dx = (tNode.x || 0) - (sNode.x || 0);
          const dy = (tNode.y || 0) - (sNode.y || 0);
          sNode.vx = (sNode.vx || 0) + dx * attractForce;
          sNode.vy = (sNode.vy || 0) + dy * attractForce;
          tNode.vx = (tNode.vx || 0) - dx * attractForce;
          tNode.vy = (tNode.vy || 0) - dy * attractForce;
        }
      });

      localNodes.forEach((node) => {
        if (node === dragNode) return;
        const dx = width / 2 - (node.x || 0);
        const dy = height / 2 - (node.y || 0);
        node.vx = (node.vx || 0) + dx * centerPull;
        node.vy = (node.vy || 0) + dy * centerPull;
        node.x = (node.x || 0) + (node.vx || 0);
        node.y = (node.y || 0) + (node.vy || 0);
        node.vx *= damping;
        node.vy *= damping;
      });
    };

    const draw = () => {
      ctx.clearRect(0, 0, width, height);
      ctx.save();
      ctx.translate(offsetX, offsetY);
      ctx.scale(scale, scale);

      ctx.lineWidth = 1;
      edges.forEach((edge) => {
        const sNode = nodeMap.get(edge.source);
        const tNode = nodeMap.get(edge.target);
        if (sNode && tNode) {
          const isHighlight = hoverNodeRef && (hoverNodeRef.id === sNode.id || hoverNodeRef.id === tNode.id);
          const isHierarchy = edge.type === "contains" || edge.type === "belongs_to";
          const isCrossLink = edge.type === "links_to";

          if (isCrossLink) {
            ctx.strokeStyle = isHighlight ? "rgba(234, 179, 8, 0.7)" : "rgba(234, 179, 8, 0.2)";
            ctx.setLineDash([6, 4]);
          } else if (isHierarchy) {
            ctx.strokeStyle = isHighlight ? "rgba(99, 102, 241, 0.6)" : "rgba(99, 102, 241, 0.15)";
            ctx.setLineDash([]);
            ctx.lineWidth = (edge.weight || 1) > 0.8 ? 2 : 1;
          } else {
            ctx.strokeStyle = isHighlight ? "rgba(99, 102, 241, 0.6)" : "rgba(255, 255, 255, 0.08)";
            ctx.setLineDash([]);
          }

          ctx.beginPath();
          ctx.moveTo(sNode.x || 0, sNode.y || 0);
          ctx.lineTo(tNode.x || 0, tNode.y || 0);
          ctx.stroke();
          ctx.setLineDash([]);
          ctx.lineWidth = 1;
        }
      });

      localNodes.forEach((node) => {
        let radius = 6;
        let color = "#6366f1";
        if (node.type === "project") { radius = 11; color = "#a855f7"; }
        else if (node.type === "topic") { radius = 10; color = node.properties?.color || "#6366f1"; }
        else if (node.type === "subtopic") { radius = 8; color = node.properties?.color || "#8b5cf6"; }
        else if (node.type === "library") { radius = 5; color = "#06b6d4"; }
        else if (node.type === "class") { radius = 6; color = "#10b981"; }
        else if (node.type === "function") { radius = 5; color = "#f97316"; }
        else if (node.type === "commit") { radius = 8; color = "#f43f5e"; }
        else if (node.type === "author") { radius = 9; color = "#eab308"; }

        const isHovered = hoverNodeRef && hoverNodeRef.id === node.id;
        if (isHovered) { ctx.shadowBlur = 15; ctx.shadowColor = color; } else { ctx.shadowBlur = 0; }

        ctx.fillStyle = color;
        ctx.beginPath();
        ctx.arc(node.x || 0, node.y || 0, radius, 0, Math.PI * 2);
        ctx.fill();
        ctx.shadowBlur = 0;

        const alwaysShowLabel = node.type === "project" || node.type === "author" || node.type === "topic" || node.type === "subtopic";
        if (isHovered || alwaysShowLabel) {
          ctx.fillStyle = "white";
          ctx.font = alwaysShowLabel ? "bold 11px sans-serif" : "10px sans-serif";
          ctx.fillText(node.label, (node.x || 0) + 12, (node.y || 0) + 4);
        }
      });

      ctx.restore();
    };

    let animId: number;
    const loop = () => { stepPhysics(); draw(); animId = requestAnimationFrame(loop); };
    loop();

    const getTransformedMouse = (e: MouseEvent) => {
      const rect = canvas.getBoundingClientRect();
      return { canvasX: (e.clientX - rect.left - offsetX) / scale, canvasY: (e.clientY - rect.top - offsetY) / scale };
    };

    const onMouseDown = (e: MouseEvent) => {
      const { canvasX, canvasY } = getTransformedMouse(e);
      let clickedNode: GraphNode | null = null;
      for (const node of localNodes) {
        const radius = node.type === "project" ? 14 : 10;
        const dx = (node.x || 0) - canvasX;
        const dy = (node.y || 0) - canvasY;
        if (dx * dx + dy * dy < radius * radius) { clickedNode = node; break; }
      }
      if (clickedNode) { dragNode = clickedNode; dragNode.vx = 0; dragNode.vy = 0; setSelectedNode(clickedNode); }
      else { dragNode = null; }
    };

    const onMouseMove = (e: MouseEvent) => {
      const { canvasX, canvasY } = getTransformedMouse(e);
      if (dragNode) { dragNode.x = canvasX; dragNode.y = canvasY; }
      else if (e.buttons === 1) { offsetX += e.movementX; offsetY += e.movementY; }
      else {
        let currentHover: GraphNode | null = null;
        for (const node of localNodes) {
          const radius = node.type === "project" ? 14 : 10;
          const dx = (node.x || 0) - canvasX;
          const dy = (node.y || 0) - canvasY;
          if (dx * dx + dy * dy < radius * radius) { currentHover = node; break; }
        }
        if (currentHover !== hoverNodeRef) { hoverNodeRef = currentHover; setHoveredNode(currentHover); }
      }
    };

    const onMouseUp = () => { dragNode = null; };
    const onWheel = (e: WheelEvent) => {
      e.preventDefault();
      scale *= e.deltaY < 0 ? 1.1 : 1 / 1.1;
      scale = Math.min(Math.max(scale, 0.15), 4.0);
    };

    canvas.addEventListener("mousedown", onMouseDown);
    canvas.addEventListener("mousemove", onMouseMove);
    canvas.addEventListener("mouseup", onMouseUp);
    canvas.addEventListener("wheel", onWheel);

    return () => {
      cancelAnimationFrame(animId);
      canvas.removeEventListener("mousedown", onMouseDown);
      canvas.removeEventListener("mousemove", onMouseMove);
      canvas.removeEventListener("mouseup", onMouseUp);
      canvas.removeEventListener("wheel", onWheel);
    };
  }, [nodes, edges]);

  return (
    <div ref={containerRef} style={{ display: "grid", gridTemplateColumns: "1fr 280px", gap: "20px" }}>
      <canvas ref={canvasRef} className="graph-canvas" style={{ cursor: hoveredNode ? "pointer" : "grab" }} />
      <div className="card" style={{ margin: 0, display: "flex", flexDirection: "column", gap: "14px", height: "500px", overflowY: "auto" }}>
        <h3>Node Inspector</h3>
        {selectedNode ? (
          <div>
            <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "8px" }}>
              <span className={`graph-badge ${selectedNode.type}`}>{selectedNode.type}</span>
            </div>
            <h4 style={{ fontSize: "16px", wordBreak: "break-all" }}>{selectedNode.label}</h4>
            <div style={{ fontSize: "13px", color: "var(--text-secondary)", marginTop: "12px" }}>
              <strong>Properties:</strong>
              <pre style={{
                fontFamily: "var(--font-mono)", fontSize: "11px", backgroundColor: "rgba(0,0,0,0.3)",
                padding: "8px", borderRadius: "6px", marginTop: "6px", whiteSpace: "pre-wrap", wordBreak: "break-all"
              }}>
                {JSON.stringify(selectedNode.properties || {}, null, 2)}
              </pre>
            </div>
          </div>
        ) : hoveredNode ? (
          <div>
            <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "8px" }}>
              <span className={`graph-badge ${hoveredNode.type}`}>{hoveredNode.type}</span>
            </div>
            <h4 style={{ fontSize: "16px" }}>{hoveredNode.label}</h4>
            <p style={{ fontSize: "12px", color: "var(--text-muted)", marginTop: "6px" }}>Nhấp chuột để khóa thông tin Node này.</p>
          </div>
        ) : (
          <p style={{ color: "var(--text-muted)", fontSize: "13px" }}>
            Nhấp hoặc di chuột vào các nút (Nodes) trên bản đồ để xem chi tiết mối quan hệ.
          </p>
        )}
      </div>
    </div>
  );
}
