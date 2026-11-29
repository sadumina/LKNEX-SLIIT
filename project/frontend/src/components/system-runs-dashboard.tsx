"use client"

import { useEffect, useMemo, useState } from "react"
import { CalendarDays, Download, Filter, RefreshCw, RotateCcw, Search, ShieldCheck } from "lucide-react"
import { AppShell } from "@/components/app-shell"
import { useAuth } from "@/components/auth-provider"
import { TechnicalRunsTable } from "@/components/technical-runs-table"
import { api, Run } from "@/lib/api"

type Filters = {
  query: string
  decision: string
  risk: string
  status: string
  from: string
  to: string
}

const initialFilters: Filters = { query: "", decision: "all", risk: "all", status: "all", from: "", to: "" }

function csvCell(value: unknown) {
  return `"${String(value ?? "").replaceAll('"', '""')}"`
}

export function SystemRunsDashboard() {
  const { account } = useAuth()
  const [runs, setRuns] = useState<Run[]>([])
  const [filters, setFilters] = useState<Filters>(initialFilters)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState("")
  const canInspect = account?.role === "admin" || account?.role === "systems_engineer"

  async function refresh() {
    setLoading(true)
    try {
      setRuns(await api<Run[]>("/api/runs?limit=100"))
      setError("")
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unable to load verification runs")
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    const timer = window.setTimeout(refresh, 0)
    return () => window.clearTimeout(timer)
  }, [])

  const filtered = useMemo(() => {
    const query = filters.query.trim().toLowerCase()
    const from = filters.from ? new Date(`${filters.from}T00:00:00`).getTime() : null
    const to = filters.to ? new Date(`${filters.to}T23:59:59.999`).getTime() : null
    return runs.filter((run) => {
      const created = new Date(run.created_at).getTime()
      if (query && !`${run.run_id} ${run.question ?? ""}`.toLowerCase().includes(query)) return false
      if (filters.decision !== "all" && (run.action ?? "pending") !== filters.decision) return false
      if (filters.risk !== "all" && (run.risk_level ?? "pending") !== filters.risk) return false
      if (filters.status !== "all" && run.status !== filters.status) return false
      if (from !== null && created < from) return false
      if (to !== null && created > to) return false
      return true
    })
  }, [filters, runs])

  const hasFilters = Object.entries(filters).some(([key, value]) => value !== initialFilters[key as keyof Filters])
  const decisions = {
    approved: filtered.filter((run) => run.action === "approve").length,
    held: filtered.filter((run) => run.action === "block" || run.action === "human_review").length,
    failed: filtered.filter((run) => run.status === "failed").length,
  }

  function update<Key extends keyof Filters>(key: Key, value: Filters[Key]) {
    setFilters((current) => ({ ...current, [key]: value }))
  }

  function exportCsv() {
    const header = ["run_id", "received", "question", "status", "stage", "decision", "risk", "latency_ms", "user_id"]
    const rows = filtered.map((run) => [run.run_id, run.created_at, run.question, run.status, run.current_stage, run.action, run.risk_level, run.latency_ms, run.user_id])
    const csv = [header, ...rows].map((row) => row.map(csvCell).join(",")).join("\r\n")
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8" })
    const url = URL.createObjectURL(blob)
    const anchor = document.createElement("a")
    anchor.href = url
    anchor.download = `aegis-verification-runs-${new Date().toISOString().slice(0, 10)}.csv`
    anchor.click()
    URL.revokeObjectURL(url)
  }

  if (!canInspect) return <AppShell><div className="mx-auto max-w-2xl border border-red-200 bg-red-50 p-6"><h1 className="text-lg font-bold text-red-900">System registry access denied</h1><p className="mt-2 text-sm text-red-700">Global verification history requires Administrator or Systems Engineer privileges.</p></div></AppShell>

  return <AppShell><div className="mx-auto max-w-[1650px]">
    <header className="mb-5 flex flex-col gap-5 border-b border-slate-200 pb-5 xl:flex-row xl:items-end xl:justify-between"><div><div className="flex items-center gap-2 font-mono text-[9px] font-bold uppercase tracking-[0.16em] text-slate-400"><span>AEGIS://SYSTEMS</span><span>/</span><span className="text-violet-700">RUN REGISTRY</span></div><h1 className="mt-3 text-3xl font-bold tracking-[-0.045em] text-slate-950">Verification run registry</h1><p className="mt-2 text-sm text-slate-500">Search, filter, inspect, and export authorized execution records.</p></div><div className="flex gap-2"><button onClick={refresh} className="inline-flex h-9 items-center gap-2 border border-slate-300 bg-white px-4 text-xs font-semibold text-slate-700"><RefreshCw className={`size-3.5 ${loading ? "animate-spin" : ""}`} />Refresh</button><button onClick={exportCsv} disabled={!filtered.length} className="inline-flex h-9 items-center gap-2 bg-slate-950 px-4 text-xs font-semibold text-white disabled:opacity-40"><Download className="size-3.5" />Export CSV</button></div></header>
    {error && <div className="mb-4 border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-800">{error}</div>}

    <section className="border border-slate-800 bg-[#07101f] p-5 text-white"><div className="grid gap-4 xl:grid-cols-[1fr_auto] xl:items-center"><div><div className="flex items-center gap-2 font-mono text-[8px] font-bold uppercase text-emerald-400"><ShieldCheck className="size-3" />Authorized audit scope</div><p className="mt-3 text-lg font-bold">Every result links to its complete verification trace.</p><p className="mt-1 text-[10px] text-slate-400">Filters operate on the latest 100 authorized records returned by the API.</p></div><div className="grid grid-cols-4 gap-px bg-white/10"><RegistryMetric label="Matching" value={filtered.length} /><RegistryMetric label="Approved" value={decisions.approved} /><RegistryMetric label="Held" value={decisions.held} /><RegistryMetric label="Failed" value={decisions.failed} /></div></div></section>

    <section className="mt-4 border border-slate-200 bg-white"><header className="flex items-center justify-between border-b border-slate-200 px-5 py-4"><div className="flex items-center gap-2"><Filter className="size-4 text-violet-700" /><div><h2 className="text-sm font-semibold">Registry filters</h2><p className="mt-1 text-[9px] text-slate-500">Combine multiple conditions to narrow the audit scope</p></div></div><button onClick={() => setFilters(initialFilters)} disabled={!hasFilters} className="inline-flex items-center gap-2 text-[10px] font-semibold text-slate-500 hover:text-violet-700 disabled:opacity-30"><RotateCcw className="size-3" />Reset filters</button></header>
      <div className="grid gap-3 p-4 md:grid-cols-2 xl:grid-cols-[1.5fr_repeat(3,0.7fr)_0.8fr_0.8fr]"><label className="relative"><span className="sr-only">Search runs</span><Search className="absolute left-3 top-1/2 size-3.5 -translate-y-1/2 text-slate-400" /><input value={filters.query} onChange={(event) => update("query", event.target.value)} placeholder="Question or run ID" className="h-10 w-full border border-slate-200 bg-slate-50 pl-9 pr-3 text-xs outline-none focus:border-violet-400" /></label><Select label="Decision" value={filters.decision} onChange={(value) => update("decision", value)} options={["all", "approve", "correct", "block", "human_review", "pending"]} /><Select label="Risk" value={filters.risk} onChange={(value) => update("risk", value)} options={["all", "low", "medium", "high", "pending"]} /><Select label="Status" value={filters.status} onChange={(value) => update("status", value)} options={["all", "running", "completed", "failed"]} /><DateField label="From" value={filters.from} onChange={(value) => update("from", value)} /><DateField label="To" value={filters.to} onChange={(value) => update("to", value)} /></div>
      <footer className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-200 bg-slate-50 px-4 py-3 text-[9px] text-slate-500"><span><strong className="text-slate-800">{filtered.length}</strong> of {runs.length} records match</span>{hasFilters && <span className="font-mono uppercase text-violet-700">Filtered view active</span>}</footer>
    </section>

    <div className="mt-4"><TechnicalRunsTable runs={filtered} /></div>
    <footer className="mt-5 flex flex-col gap-2 border-t border-slate-200 py-4 font-mono text-[9px] uppercase text-slate-400 sm:flex-row sm:justify-between"><span>CSV export respects active filters</span><span>Click a run ID to inspect its audit trace</span></footer>
  </div></AppShell>
}

function RegistryMetric({ label, value }: { label: string; value: number }) { return <div className="min-w-24 bg-[#0b1424] p-3"><p className="font-mono text-[7px] uppercase text-slate-500">{label}</p><p className="mt-2 text-xl font-bold">{value}</p></div> }

function Select({ label, value, options, onChange }: { label: string; value: string; options: string[]; onChange: (value: string) => void }) { return <label><span className="mb-1 block font-mono text-[7px] font-bold uppercase text-slate-400">{label}</span><select value={value} onChange={(event) => onChange(event.target.value)} className="h-8 w-full border border-slate-200 bg-slate-50 px-2 text-[10px] capitalize outline-none focus:border-violet-400">{options.map((option) => <option key={option} value={option}>{option.replaceAll("_", " ")}</option>)}</select></label> }

function DateField({ label, value, onChange }: { label: string; value: string; onChange: (value: string) => void }) { return <label><span className="mb-1 flex items-center gap-1 font-mono text-[7px] font-bold uppercase text-slate-400"><CalendarDays className="size-2.5" />{label}</span><input type="date" value={value} onChange={(event) => onChange(event.target.value)} className="h-8 w-full border border-slate-200 bg-slate-50 px-2 text-[9px] outline-none focus:border-violet-400" /></label> }
