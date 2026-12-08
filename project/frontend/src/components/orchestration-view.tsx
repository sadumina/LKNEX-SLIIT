"use client"

import { useCallback, useEffect, useMemo, useState } from "react"
import { Activity, CheckCircle2, FileSearch, GitBranch, Radio, RefreshCw, Search, ShieldCheck, SlidersHorizontal, TriangleAlert } from "lucide-react"
import { AppShell } from "@/components/app-shell"
import { TechnicalRunsTable } from "@/components/technical-runs-table"
import { VerificationTopology } from "@/components/verification-topology"
import { api, Run, RunDetail } from "@/lib/api"
import { DemoModeBanner } from "@/components/demo-mode-banner"
import { DEMO_OVERVIEW_RUNS } from "@/data/demo/overview-runs"

const agents = [
  { id: "claim", name: "Claim extraction", detail: "Atomic claim parsing", icon: FileSearch, tone: "border-violet-200 bg-violet-50 text-violet-700" },
  { id: "evidence", name: "Evidence retrieval", detail: "Authorized hybrid search", icon: Search, tone: "border-cyan-200 bg-cyan-50 text-cyan-700" },
  { id: "verification", name: "Fact verification", detail: "Claim-to-evidence checks", icon: CheckCircle2, tone: "border-emerald-200 bg-emerald-50 text-emerald-700" },
  { id: "security", name: "Security assessment", detail: "Injection and exposure checks", icon: ShieldCheck, tone: "border-amber-200 bg-amber-50 text-amber-700" },
] as const

function title(value: string) {
  return value.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase())
}

export function OrchestrationView() {
  const [runs, setRuns] = useState<Run[]>([])
  const [selectedId, setSelectedId] = useState("")
  const [detail, setDetail] = useState<RunDetail | null>(null)
  const [error, setError] = useState("")
  const [refreshing, setRefreshing] = useState(true)
  const [runsError, setRunsError] = useState(false)

  const refreshRuns = useCallback(async () => {
    try {
      const data = await api<Run[]>("/api/runs?limit=100")
      setRuns(data)
      setRunsError(false)
      setSelectedId((current) => current || data[0]?.run_id || "")
      setError("")
    } catch (requestError) {
      setRunsError(true)
      setError(requestError instanceof Error ? requestError.message : "Unable to load orchestration telemetry")
    } finally {
      setRefreshing(false)
    }
  }, [])

  useEffect(() => {
    const initial = window.setTimeout(refreshRuns, 0)
    const timer = window.setInterval(refreshRuns, 5_000)
    return () => {
      window.clearTimeout(initial)
      window.clearInterval(timer)
    }
  }, [refreshRuns])

  useEffect(() => {
    if (!selectedId || selectedId.startsWith("DEMO-")) return
    let active = true
    api<RunDetail>(`/api/runs/${selectedId}/status`)
      .then((result) => { if (active) setDetail(result) })
      .catch((requestError: Error) => { if (active) setError(requestError.message) })
    return () => { active = false }
  }, [selectedId, runs])

  const isDemoMode = !refreshing && !runsError && runs.length === 0
  const displayRuns = isDemoMode ? DEMO_OVERVIEW_RUNS : runs
  const activeRuns = displayRuns.filter((run) => run.status === "running")
  const failedRuns = displayRuns.filter((run) => run.status === "failed")
  const completedRuns = displayRuns.filter((run) => run.status === "completed")
  const selectedRun = detail?.run ?? displayRuns.find((run) => run.run_id === selectedId) ?? null
  const agentTelemetry = useMemo(() => agents.map((agent) => ({
    ...agent,
    active: activeRuns.filter((run) => (run.current_stage ?? "").includes(agent.id)).length,
    observed: displayRuns.filter((run) => (run.current_stage ?? "").includes(agent.id)).length,
  })), [activeRuns, displayRuns])
  const evidenceCount = detail?.claims.reduce((total, claim) => total + claim.evidence_chunk_ids.length, 0) ?? 0
  const completionRate = displayRuns.length ? Math.round((completedRuns.length / displayRuns.length) * 1000) / 10 : 0

  return <AppShell><div className="mx-auto max-w-[1700px]">
    <header className="mb-5 flex flex-col gap-5 border-b border-slate-200 pb-5 xl:flex-row xl:items-end xl:justify-between"><div><div className="flex flex-wrap items-center gap-2 font-mono text-[9px] font-bold uppercase tracking-[0.16em] text-slate-400"><span>AEGIS://SYSTEMS</span><span>/</span><span className="text-violet-700">ORCHESTRATION</span></div><h1 className="mt-3 text-2xl font-bold tracking-[-0.045em] text-slate-950 sm:text-3xl">Multi-agent execution console</h1><p className="mt-2 max-w-3xl text-sm leading-6 text-slate-500">Live supervisor coordination, shared-state progress, and deterministic policy routing.</p></div><button onClick={() => { setRefreshing(true); refreshRuns() }} className="inline-flex h-10 w-full items-center justify-center gap-2 border border-slate-300 bg-white px-4 text-xs font-semibold text-slate-700 hover:border-slate-400 sm:w-auto"><RefreshCw className={`size-3.5 ${refreshing ? "animate-spin" : ""}`} />Refresh telemetry</button></header>
    {isDemoMode && <DemoModeBanner />}
    {error && <div className="mb-4 border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-800">{error}{runsError ? " Sample data is hidden because actual telemetry could not be loaded." : ""}</div>}

    <section className="relative overflow-hidden border border-slate-800 bg-[#07101f] p-4 text-white sm:p-6"><div className="absolute right-[-6rem] top-[-9rem] size-80 rounded-full bg-violet-600/20 blur-3xl" /><div className="relative grid gap-7 xl:grid-cols-[1fr_auto] xl:items-end"><div><div className="flex items-center gap-2 font-mono text-[9px] font-bold uppercase tracking-[0.16em] text-emerald-400"><span className="size-1.5 animate-pulse rounded-full bg-emerald-400" />Live polling · 5 second interval</div><h2 className="mt-4 max-w-2xl text-xl font-bold tracking-[-0.04em] sm:text-2xl">Supervisor-led verification with every handoff observable.</h2><p className="mt-3 max-w-2xl text-xs leading-5 text-slate-400">Specialist outputs converge in shared state before the policy engine approves, corrects, blocks, or escalates the response.</p></div><div className="grid grid-cols-2 gap-px border border-white/10 bg-white/10 sm:grid-cols-4"><Metric label="Active" value={activeRuns.length} color="text-cyan-300" /><Metric label="Complete" value={`${completionRate}%`} color="text-emerald-300" /><Metric label="Failed" value={failedRuns.length} color={failedRuns.length ? "text-red-300" : "text-slate-200"} /><Metric label="Agents" value="4/4" color="text-violet-300" /></div></div></section>

    <section className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">{agentTelemetry.map(({ name, detail: description, icon: Icon, tone, active, observed }) => <article key={name} className="border border-slate-200 bg-white p-4"><div className="flex items-start justify-between"><span className={`grid size-9 place-items-center border ${tone}`}><Icon className="size-4" /></span><div className="text-right"><div className="flex items-center justify-end gap-1.5 font-mono text-[8px] font-bold uppercase text-emerald-700"><span className="size-1.5 rounded-full bg-emerald-500" />Online</div><p className="mt-2 text-[9px] text-slate-400">{active} active · {observed} observed</p></div></div><h3 className="mt-4 text-sm font-semibold text-slate-950">{name}</h3><p className="mt-1 text-[10px] text-slate-500">{description}</p></article>)}</section>

    <section className="mt-4"><div className="mb-3 flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between"><div><h2 className="text-sm font-semibold text-slate-950">Live agent topology</h2><p className="mt-1 text-[10px] text-slate-500">Animated handoffs for the selected execution</p></div><span className="flex items-center gap-2 font-mono text-[9px] text-emerald-700"><Radio className="size-3" />STREAM CONNECTED</span></div><VerificationTopology activeStage={selectedRun?.current_stage ?? "idle"} /></section>

    <div className="mt-4 grid gap-4 2xl:grid-cols-[0.72fr_1.28fr]">
      <section className="border border-slate-200 bg-white"><header className="border-b border-slate-200 p-4"><div className="flex items-center justify-between"><div><h2 className="text-sm font-semibold">Execution selector</h2><p className="mt-1 text-[10px] text-slate-500">Active and recent verification requests</p></div><Activity className="size-4 text-violet-700" /></div></header><div className="max-h-[520px] overflow-y-auto">{displayRuns.slice(0, 20).map((run) => <button key={run.run_id} onClick={() => setSelectedId(run.run_id)} className={`w-full border-b border-slate-100 p-4 text-left transition hover:bg-slate-50 ${selectedId === run.run_id ? "border-l-2 border-l-violet-600 bg-violet-50/60" : "border-l-2 border-l-transparent"}`}><div className="flex items-center justify-between gap-3"><span className="font-mono text-[9px] text-violet-700">{run.run_id.slice(0, 14)}</span><Status value={run.status} /></div><p className="mt-2 truncate text-xs font-semibold text-slate-800">{run.question ?? "Verification request"}</p><div className="mt-2 flex items-center justify-between text-[9px] text-slate-400"><span>{title(run.current_stage ?? run.status)}</span><span>{run.progress ?? (run.status === "completed" ? 100 : 0)}%</span></div><div className="mt-2 h-0.5 bg-slate-100"><div className="h-full bg-violet-600" style={{ width: `${run.progress ?? (run.status === "completed" ? 100 : 0)}%` }} /></div></button>)}{!displayRuns.length && <div className="p-10 text-center text-xs text-slate-500">No verification executions are available.</div>}</div></section>

      <section className="border border-slate-200 bg-white"><header className="flex flex-col gap-4 border-b border-slate-200 p-5 sm:flex-row sm:items-center sm:justify-between"><div><div className="flex items-center gap-2"><h2 className="text-sm font-semibold">Shared-state inspector</h2>{selectedRun && <span className="bg-slate-950 px-2 py-1 font-mono text-[8px] text-white">{selectedRun.run_id.slice(0, 16)}</span>}</div><p className="mt-1 text-[10px] text-slate-500">Supervisor events and specialist outputs for the selected run</p></div><Decision value={selectedRun?.action ?? selectedRun?.status ?? "idle"} /></header>
        <div className="grid grid-cols-2 gap-px border-b border-slate-200 bg-slate-200 sm:grid-cols-4"><StateMetric label="Events" value={detail?.events.length ?? 0} /><StateMetric label="Claims" value={detail?.claims.length ?? 0} /><StateMetric label="Evidence" value={evidenceCount} /><StateMetric label="Risk" value={(selectedRun?.risk_level ?? "—").toUpperCase()} /></div>
        <div className="grid gap-4 p-4 sm:p-5 xl:grid-cols-[1fr_0.8fr]"><div><h3 className="flex items-center gap-2 text-xs font-semibold"><GitBranch className="size-3.5 text-violet-700" />Execution timeline</h3><div className="mt-4 max-h-80 overflow-y-auto">{detail?.events.map((event, index) => <div key={event.id} className="relative grid grid-cols-[28px_1fr] gap-3 pb-5"><div className="relative"><span className="relative z-10 grid size-7 place-items-center border border-violet-200 bg-violet-50 font-mono text-[8px] font-bold text-violet-700">{index + 1}</span>{index < detail.events.length - 1 && <span className="absolute bottom-[-1.25rem] left-3.5 top-7 w-px bg-slate-200" />}</div><div className="min-w-0"><div className="flex flex-wrap items-center gap-2"><p className="text-[11px] font-semibold text-slate-900">{title(event.event)}</p><span className="font-mono text-[8px] uppercase text-violet-600">{event.agent}</span></div><p className="mt-1 font-mono text-[8px] text-slate-400">{new Date(event.created_at).toLocaleString()}</p>{event.details && <p className="mt-2 line-clamp-2 break-all text-[9px] leading-4 text-slate-500">{JSON.stringify(event.details)}</p>}</div></div>)}{!detail?.events.length && <p className="py-8 text-center text-xs text-slate-500">Select a run to inspect its execution events.</p>}</div></div>
          <div><h3 className="flex items-center gap-2 text-xs font-semibold"><SlidersHorizontal className="size-3.5 text-slate-700" />Policy state</h3><dl className="mt-4 border border-slate-200 bg-slate-50 p-4 text-[10px]"><PolicyRow label="Stage" value={title(selectedRun?.current_stage ?? "idle")} /><PolicyRow label="Progress" value={`${selectedRun?.progress ?? (selectedRun?.status === "completed" ? 100 : 0)}%`} /><PolicyRow label="Decision" value={(selectedRun?.action ?? "pending").toUpperCase()} /><PolicyRow label="Latency" value={selectedRun?.latency_ms ? `${selectedRun.latency_ms} ms` : "pending"} /><div className="flex justify-between pt-3"><dt className="text-slate-500">Release policy</dt><dd className="font-semibold text-violet-700">Default deny</dd></div></dl>{selectedRun?.status === "failed" && <div className="mt-3 flex gap-2 border border-red-200 bg-red-50 p-3 text-[9px] leading-4 text-red-800"><TriangleAlert className="size-4 shrink-0" />This execution failed and requires operator inspection.</div>}</div></div>
      </section>
    </div>

    <div className="mt-4"><TechnicalRunsTable runs={runs} /></div>
    <footer className="mt-5 flex flex-col gap-2 border-t border-slate-200 py-4 font-mono text-[9px] uppercase tracking-wider text-slate-400 sm:flex-row sm:justify-between"><span>Supervisor state synchronized · Audit events persisted</span><span>Automatic refresh: 5 seconds · Default-deny release</span></footer>
  </div></AppShell>
}

function Metric({ label, value, color }: { label: string; value: string | number; color: string }) {
  return <div className="bg-[#0b1424] p-4"><p className="font-mono text-[8px] uppercase text-slate-500">{label}</p><p className={`mt-2 text-2xl font-bold ${color}`}>{value}</p></div>
}

function StateMetric({ label, value }: { label: string; value: string | number }) {
  return <div className="bg-white p-3"><p className="font-mono text-[8px] uppercase text-slate-400">{label}</p><p className="mt-2 text-lg font-bold">{value}</p></div>
}

function PolicyRow({ label, value }: { label: string; value: string }) {
  return <div className="flex justify-between border-b border-slate-200 py-3 first:pt-0"><dt className="text-slate-500">{label}</dt><dd className="font-mono text-slate-800">{value}</dd></div>
}

function Status({ value }: { value: Run["status"] }) {
  return <span className={`px-2 py-1 font-mono text-[8px] font-bold uppercase ${value === "running" ? "bg-cyan-50 text-cyan-700" : value === "failed" ? "bg-red-50 text-red-700" : "bg-emerald-50 text-emerald-700"}`}>{value}</span>
}

function Decision({ value }: { value: string }) {
  return <span className={`self-start px-2 py-1 font-mono text-[8px] font-bold uppercase ${value === "block" || value === "failed" ? "bg-red-50 text-red-700" : value === "human_review" ? "bg-amber-50 text-amber-700" : "bg-emerald-50 text-emerald-700"}`}>{value}</span>
}
