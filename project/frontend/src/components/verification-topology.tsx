"use client"
import { useMemo } from "react"
import { Background, Controls, Edge, MarkerType, Node, Position, ReactFlow } from "@xyflow/react"
import "@xyflow/react/dist/style.css"

const palette = {
  blue: { bg: "#eff6ff", border: "#93c5fd", ink: "#1d4ed8", dot: "#3b82f6" },
  violet: { bg: "#f5f3ff", border: "#c4b5fd", ink: "#6d28d9", dot: "#8b5cf6" },
  cyan: { bg: "#ecfeff", border: "#67e8f9", ink: "#0e7490", dot: "#06b6d4" },
  emerald: { bg: "#ecfdf5", border: "#6ee7b7", ink: "#047857", dot: "#10b981" },
  amber: { bg: "#fffbeb", border: "#fcd34d", ink: "#b45309", dot: "#f59e0b" },
  slate: { bg: "#f8fafc", border: "#94a3b8", ink: "#0f172a", dot: "#475569" },
} as const
const definitions = [
  ["gateway", "01", "API Gateway", 0, 112, "Authenticates identity", "blue"],
  ["supervisor", "02", "Supervisor", 190, 112, "Coordinates agents", "violet"],
  ["claims", "03A", "Claim extraction", 420, 0, "Finds factual claims", "violet"],
  ["evidence", "03B", "Evidence retrieval", 420, 74, "Searches allowed sources", "cyan"],
  ["verify", "03C", "Fact verification", 420, 148, "Compares claims to evidence", "emerald"],
  ["security", "03D", "Security assessment", 420, 222, "Checks disclosure risk", "amber"],
  ["policy", "04", "Policy engine", 705, 112, "Chooses safe outcome", "slate"],
  ["outcome", "05", "Verified answer", 925, 112, "Releases with citations", "emerald"],
] as const
const connections = [["gateway", "supervisor"], ["supervisor", "claims"], ["supervisor", "evidence"], ["supervisor", "verify"], ["supervisor", "security"], ["claims", "policy"], ["evidence", "policy"], ["verify", "policy"], ["security", "policy"], ["policy", "outcome"]] as const

export function VerificationTopology({ activeStage = "completed" }: { activeStage?: string }) {
  const nodes = useMemo<Node[]>(() => definitions.map(([id, step, label, x, y, detail, tone]) => { const color = palette[tone]; const active = activeStage.includes(id) || activeStage === "completed"; return { id, position: { x, y }, sourcePosition: Position.Right, targetPosition: Position.Left, data: { label: <div className="min-w-30 text-left"><div className="flex items-center justify-between gap-3"><span className="text-[8px] font-bold uppercase tracking-wider" style={{ color: color.ink }}>{step}</span><span className="size-1.5 rounded-full" style={{ background: active ? color.dot : "#cbd5e1" }} /></div><p className="mt-2 text-[10px] font-bold" style={{ color: color.ink }}>{label}</p><p className="mt-1 text-[8px] leading-3 text-slate-500">{detail}</p></div> }, style: { background: color.bg, border: `1px solid ${active ? color.border : "#e2e8f0"}`, borderRadius: 4, padding: "10px 12px", boxShadow: active ? `0 8px 24px -18px ${color.dot}` : "none" } } }), [activeStage])
  const edges = useMemo<Edge[]>(() => connections.map(([source, target], index) => ({ id: `e-${index}`, source, target, animated: true, style: { stroke: index < 2 ? "#8b5cf6" : index < 6 ? "#38bdf8" : "#10b981", strokeWidth: 1.5 }, markerEnd: { type: MarkerType.ArrowClosed, color: index < 2 ? "#8b5cf6" : index < 6 ? "#38bdf8" : "#10b981", width: 12, height: 12 } })), [])
  return <div className="border border-slate-200 bg-white"><div className="flex flex-wrap items-center gap-x-5 gap-y-2 border-b border-slate-200 bg-slate-50 px-4 py-3 text-[9px] font-medium text-slate-500">{[["#3b82f6", "Access"], ["#8b5cf6", "Coordination"], ["#06b6d4", "Evidence"], ["#10b981", "Verification"], ["#f59e0b", "Security"]].map(([color, label]) => <span key={label} className="flex items-center gap-1.5"><span className="size-2" style={{ background: color }} />{label}</span>)}</div><div className="h-[350px]"><ReactFlow nodes={nodes} edges={edges} fitView fitViewOptions={{ padding: 0.16 }} minZoom={0.62} maxZoom={1.35} nodesDraggable={false} nodesConnectable={false} elementsSelectable={false} proOptions={{ hideAttribution: true }}><Background color="#cbd5e1" gap={24} size={1} /><Controls showInteractive={false} position="bottom-right" /></ReactFlow></div></div>
}
