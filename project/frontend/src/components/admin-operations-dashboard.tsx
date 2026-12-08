"use client"

import Link from "next/link"
import { useEffect, useMemo, useState } from "react"
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Bot,
  CheckCircle2,
  Clock3,
  Database,
  GitBranch,
  Radio,
  ServerCog,
  ShieldCheck,
  Users,
  Workflow,
} from "lucide-react"
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts"

import { AppShell } from "@/components/app-shell"
import { ReviewerAssignmentPanel } from "@/components/documents/reviewer-assignment-panel"
import { TechnicalRunsTable } from "@/components/technical-runs-table"
import { api } from "@/lib/api"
import { DemoModeBanner } from "@/components/demo-mode-banner"
import { useOverviewData } from "@/hooks/use-overview-data"

type ReviewStats = {
  pending: number
  resolved: number
  high_risk_pending: number
  medium_risk_pending: number
}

const decisionColors: Record<string, string> = {
  Approve: "#10b981",
  Correct: "#7c3aed",
  Block: "#ef4444",
  Review: "#f59e0b",
}

const stages = ["draft_generation", "claim_extraction", "evidence_retrieval", "fact_verification", "security_assessment", "policy_decision"]

function formatStage(value?: string | null) {
  if (!value) return "Unknown"
  return value.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase())
}

export function AdminOperationsDashboard() {
  const { runs, displayRuns, isDemoMode, error: runsError } = useOverviewData()
  const [reviews, setReviews] = useState<ReviewStats | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState("")

  useEffect(() => {
    api<ReviewStats>("/api/reviews/stats")
      .then((reviewData) => { setReviews(reviewData) })
      .catch((requestError: Error) => setError(requestError.message))
      .finally(() => setLoading(false))
  }, [])

  const telemetry = useMemo(() => {
    const completed = displayRuns.filter((run) => run.status === "completed")
    const active = displayRuns.filter((run) => run.status === "running")
    const failed = displayRuns.filter((run) => run.status === "failed")
    const timed = displayRuns.filter((run) => typeof run.latency_ms === "number")
    const approved = displayRuns.filter((run) => run.action === "approve").length
    const highRisk = displayRuns.filter((run) => run.risk_level === "high").length
    const averageLatency = timed.length ? Math.round(timed.reduce((total, run) => total + (run.latency_ms ?? 0), 0) / timed.length) : 0
    const successRate = displayRuns.length ? Math.round((completed.length / displayRuns.length) * 1000) / 10 : 0
    const approvalRate = displayRuns.length ? Math.round((approved / displayRuns.length) * 1000) / 10 : 0
    return { completed: completed.length, active: active.length, failed: failed.length, highRisk, averageLatency, successRate, approvalRate }
  }, [displayRuns])

  const timeline = useMemo(() => {
    const anchor = displayRuns.length ? Date.parse(displayRuns[0].created_at) : 0
    return Array.from({ length: 7 }, (_, index) => {
      const date = new Date(anchor - (6 - index) * 86_400_000)
      const key = date.toISOString().slice(0, 10)
      const dayRuns = displayRuns.filter((run) => run.created_at.slice(0, 10) === key)
      return {
        day: date.toLocaleDateString("en", { weekday: "short", timeZone: "UTC" }),
        requests: dayRuns.length,
        released: dayRuns.filter((run) => run.action === "approve" || run.action === "correct").length,
        held: dayRuns.filter((run) => run.action === "block" || run.action === "human_review").length,
      }
    })
  }, [displayRuns])

  const decisions = useMemo(() => [
    { name: "Approve", value: displayRuns.filter((run) => run.action === "approve").length },
    { name: "Correct", value: displayRuns.filter((run) => run.action === "correct").length },
    { name: "Block", value: displayRuns.filter((run) => run.action === "block").length },
    { name: "Review", value: displayRuns.filter((run) => run.action === "human_review").length },
  ], [displayRuns])

  const stageLoad = useMemo(() => stages.map((stage) => ({
    stage: formatStage(stage).split(" ")[0],
    active: displayRuns.filter((run) => run.status === "running" && run.current_stage === stage).length,
    total: displayRuns.filter((run) => run.current_stage === stage).length,
  })), [displayRuns])

  const riskCounts = useMemo(() => ({
    low: displayRuns.filter((run) => run.risk_level === "low").length,
    medium: displayRuns.filter((run) => run.risk_level === "medium").length,
    high: displayRuns.filter((run) => run.risk_level === "high").length,
  }), [displayRuns])

  const services = [
    { name: "API gateway", detail: "Authentication and RBAC", icon: ServerCog, healthy: true },
    { name: "Supervisor", detail: "LangGraph coordinator", icon: GitBranch, healthy: telemetry.failed === 0 },
    { name: "Specialist agents", detail: "Verification execution", icon: Bot, healthy: telemetry.failed === 0 },
    { name: "Knowledge store", detail: "SQLite + ChromaDB", icon: Database, healthy: !error },
  ]

  const cards = [
    { label: "Fleet requests", value: displayRuns.length, detail: "Latest 100 executions", icon: Activity, tone: "text-cyan-300" },
    { label: "Success rate", value: `${telemetry.successRate}%`, detail: `${telemetry.completed} completed`, icon: CheckCircle2, tone: "text-emerald-300" },
    { label: "Average latency", value: `${telemetry.averageLatency} ms`, detail: "End-to-end pipeline", icon: Clock3, tone: "text-violet-300" },
    { label: "Active runs", value: telemetry.active, detail: "Processing now", icon: Radio, tone: "text-blue-300" },
    { label: "Review pressure", value: reviews?.pending ?? 0, detail: `${reviews?.high_risk_pending ?? 0} high-risk pending`, icon: Users, tone: "text-amber-300" },
    { label: "High-risk events", value: telemetry.highRisk, detail: "Across loaded runs", icon: AlertTriangle, tone: "text-red-300" },
  ]

  return <AppShell><div className="mx-auto max-w-[1700px]">
    <header className="mb-5 flex flex-col gap-5 border-b border-slate-200 pb-5 xl:flex-row xl:items-end xl:justify-between">
      <div><div className="flex items-center gap-2 font-mono text-[10px] font-bold uppercase tracking-[0.14em] text-slate-400"><span>AEGIS://ADMIN</span><span>/</span><span className="text-violet-700">CONTROL PLANE</span></div><h1 className="mt-3 text-2xl font-bold tracking-[-0.045em] text-slate-950 sm:text-3xl">Verification operations center</h1><p className="mt-2 text-sm leading-6 text-slate-500">Fleet-wide reliability, policy outcomes, security risk, and reviewer workload.</p></div>
      <div className="grid gap-2 sm:flex sm:flex-wrap"><Link href="/systems/orchestration" className="inline-flex h-10 items-center justify-center gap-2 border border-slate-300 bg-white px-4 text-xs font-semibold text-slate-700 hover:border-slate-400"><Workflow className="size-3.5" />Inspect topology</Link><Link href="/hr/reviews" className="inline-flex h-10 items-center justify-center gap-2 bg-slate-950 px-4 text-xs font-semibold text-white hover:bg-violet-800">Open review queue <ArrowRight className="size-3.5" /></Link></div>
    </header>

    {isDemoMode && <DemoModeBanner />}
    {runsError && <div className="mb-5 border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-800">Actual verification telemetry could not be loaded. Sample data is hidden.</div>}
    {error && <div className="mb-5 border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-800">Operational telemetry could not be loaded: {error}</div>}
    {loading && <div className="mb-5 h-1 animate-pulse bg-violet-500" />}

    <section className="relative overflow-hidden border border-slate-800 bg-[#07101f] p-4 text-white sm:p-6">
      <div className="absolute inset-y-0 right-0 w-1/2 bg-[radial-gradient(circle_at_center,rgba(124,58,237,0.22),transparent_65%)]" />
      <div className="relative grid gap-7 xl:grid-cols-[0.8fr_1.2fr] xl:items-end"><div><div className="flex items-center gap-2 font-mono text-[9px] font-bold uppercase tracking-[0.16em] text-emerald-400"><span className="size-1.5 animate-pulse rounded-full bg-emerald-400" />Production control plane online</div><h2 className="mt-4 text-2xl font-bold tracking-[-0.04em]">Policy-enforced intelligence, observable end to end.</h2><p className="mt-3 max-w-xl text-xs leading-5 text-slate-400">Every request is traceable across authentication, retrieval, verification, security assessment, and deterministic release policy.</p></div><div className="grid gap-px border border-white/10 bg-white/10 sm:grid-cols-3"><div className="bg-[#0b1424] p-4"><p className="font-mono text-[8px] uppercase text-slate-500">Release rate</p><p className="mt-2 text-2xl font-bold text-emerald-300">{telemetry.approvalRate}%</p></div><div className="bg-[#0b1424] p-4"><p className="font-mono text-[8px] uppercase text-slate-500">Failure budget</p><p className={`mt-2 text-2xl font-bold ${telemetry.failed ? "text-red-300" : "text-cyan-300"}`}>{telemetry.failed}</p></div><div className="bg-[#0b1424] p-4"><p className="font-mono text-[8px] uppercase text-slate-500">Policy mode</p><p className="mt-2 text-lg font-bold text-violet-300">DEFAULT DENY</p></div></div></div>
    </section>

    <section className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-6">{cards.map(({ label, value, detail, icon: Icon, tone }) => <article key={label} className="border border-slate-800 bg-slate-950 p-4 text-white"><div className="flex items-center justify-between"><p className="font-mono text-[8px] font-bold uppercase tracking-[0.12em] text-slate-500">{label}</p><Icon className={`size-4 ${tone}`} /></div><p className="mt-4 text-2xl font-bold tracking-[-0.04em]">{value}</p><p className="mt-1 text-[9px] text-slate-500">{detail}</p></article>)}</section>

    <ReviewerAssignmentPanel />

    <div className="mt-4 grid gap-4 2xl:grid-cols-[1.45fr_0.55fr]">
      <section className="border border-slate-200 bg-white p-5"><div className="flex items-start justify-between"><div><h2 className="text-sm font-semibold text-slate-950">Verification throughput</h2><p className="mt-1 text-[10px] text-slate-500">Requests released versus safely held</p></div><span className="font-mono text-[9px] text-slate-400">7 DAY WINDOW</span></div><div className="mt-5 h-72"><ResponsiveContainer width="100%" height="100%"><AreaChart data={timeline} margin={{ left: -24, right: 8 }}><defs><linearGradient id="requestFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#7c3aed" stopOpacity={0.35} /><stop offset="1" stopColor="#7c3aed" stopOpacity={0.02} /></linearGradient></defs><CartesianGrid stroke="#e2e8f0" strokeDasharray="3 3" vertical={false} /><XAxis dataKey="day" axisLine={false} tickLine={false} tick={{ fontSize: 10, fill: "#94a3b8" }} /><YAxis allowDecimals={false} axisLine={false} tickLine={false} tick={{ fontSize: 10, fill: "#94a3b8" }} /><Tooltip contentStyle={{ borderRadius: 0, border: "1px solid #cbd5e1", fontSize: 11 }} /><Area dataKey="requests" name="Requests" type="monotone" stroke="#7c3aed" fill="url(#requestFill)" strokeWidth={2} /><Area dataKey="released" name="Released" type="monotone" stroke="#10b981" fill="transparent" strokeWidth={2} /><Area dataKey="held" name="Held" type="monotone" stroke="#ef4444" fill="transparent" strokeWidth={2} /></AreaChart></ResponsiveContainer></div></section>
      <section className="border border-slate-200 bg-white p-5"><div><h2 className="text-sm font-semibold text-slate-950">Decision matrix</h2><p className="mt-1 text-[10px] text-slate-500">Deterministic policy outcomes</p></div><div className="h-52"><ResponsiveContainer width="100%" height="100%"><PieChart><Pie data={decisions} dataKey="value" nameKey="name" innerRadius={52} outerRadius={76} paddingAngle={3}>{decisions.map((item) => <Cell key={item.name} fill={decisionColors[item.name]} />)}</Pie><Tooltip contentStyle={{ borderRadius: 0, border: "1px solid #cbd5e1", fontSize: 11 }} /></PieChart></ResponsiveContainer></div><div className="grid grid-cols-2 gap-px bg-slate-200">{decisions.map((item) => <div key={item.name} className="flex items-center justify-between bg-white p-3"><span className="flex items-center gap-2 text-[10px] text-slate-500"><span className="size-1.5" style={{ background: decisionColors[item.name] }} />{item.name}</span><strong className="text-sm">{item.value}</strong></div>)}</div></section>
    </div>

    <div className="mt-4 grid gap-4 xl:grid-cols-[1.1fr_0.9fr]">
      <section className="border border-slate-200 bg-white p-5"><div className="flex items-start justify-between"><div><h2 className="text-sm font-semibold">Pipeline stage load</h2><p className="mt-1 text-[10px] text-slate-500">Current and historical stage distribution</p></div><Workflow className="size-4 text-violet-700" /></div><div className="mt-5 h-56"><ResponsiveContainer width="100%" height="100%"><BarChart data={stageLoad} margin={{ left: -26, right: 8 }}><CartesianGrid stroke="#e2e8f0" strokeDasharray="3 3" vertical={false} /><XAxis dataKey="stage" axisLine={false} tickLine={false} tick={{ fontSize: 9, fill: "#64748b" }} /><YAxis allowDecimals={false} axisLine={false} tickLine={false} tick={{ fontSize: 9, fill: "#94a3b8" }} /><Tooltip contentStyle={{ borderRadius: 0, border: "1px solid #cbd5e1", fontSize: 11 }} /><Bar dataKey="total" name="Observed" fill="#c4b5fd" /><Bar dataKey="active" name="Active" fill="#06b6d4" /></BarChart></ResponsiveContainer></div></section>
      <section className="border border-slate-200 bg-white"><header className="flex items-center justify-between border-b border-slate-200 p-5"><div><h2 className="text-sm font-semibold">Platform services</h2><p className="mt-1 text-[10px] text-slate-500">Health inferred from current API telemetry</p></div><ShieldCheck className="size-4 text-emerald-600" /></header><div className="grid sm:grid-cols-2">{services.map(({ name, detail, icon: Icon, healthy }, index) => <div key={name} className={`p-4 ${index % 2 === 0 ? "sm:border-r" : ""} ${index < 2 ? "border-b" : ""} border-slate-200`}><div className="flex items-start gap-3"><span className="grid size-8 place-items-center bg-slate-950 text-white"><Icon className="size-4" /></span><div className="min-w-0"><div className="flex items-center gap-2"><p className="text-xs font-semibold">{name}</p><span className={`size-1.5 rounded-full ${healthy ? "bg-emerald-500" : "bg-red-500"}`} /></div><p className="mt-1 text-[9px] text-slate-500">{detail}</p><p className={`mt-2 font-mono text-[8px] font-bold uppercase ${healthy ? "text-emerald-700" : "text-red-700"}`}>{healthy ? "Operational" : "Attention"}</p></div></div></div>)}</div></section>
    </div>

    <section className="mt-4 grid gap-4 lg:grid-cols-3"><article className="border-l-2 border-emerald-500 bg-white p-5"><p className="font-mono text-[8px] font-bold uppercase tracking-wider text-slate-400">Low risk</p><p className="mt-3 text-3xl font-bold">{riskCounts.low}</p><p className="mt-1 text-[10px] text-slate-500">No material security findings</p></article><article className="border-l-2 border-amber-500 bg-white p-5"><p className="font-mono text-[8px] font-bold uppercase tracking-wider text-slate-400">Medium risk</p><p className="mt-3 text-3xl font-bold">{riskCounts.medium}</p><p className="mt-1 text-[10px] text-slate-500">Requires elevated attention</p></article><article className="border-l-2 border-red-500 bg-white p-5"><p className="font-mono text-[8px] font-bold uppercase tracking-wider text-slate-400">High risk</p><p className="mt-3 text-3xl font-bold">{riskCounts.high}</p><p className="mt-1 text-[10px] text-slate-500">Blocked or escalated execution</p></article></section>

    <div className="mt-4"><TechnicalRunsTable runs={runs} /></div>
    <footer className="mt-5 flex flex-col gap-2 border-t border-slate-200 py-4 font-mono text-[9px] uppercase tracking-wider text-slate-400 sm:flex-row sm:justify-between"><span>Global administrator scope · Authorized telemetry only</span><span>Audit trail enabled · Default-deny policy active</span></footer>
  </div></AppShell>
}
