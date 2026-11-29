"use client"

import Link from "next/link"
import { useEffect, useMemo, useState } from "react"
import { ArrowLeft, Bot, CheckCircle2, Clock3, Download, FileSearch, Fingerprint, GitBranch, LockKeyhole, ShieldAlert, ShieldCheck } from "lucide-react"
import { AppShell } from "@/components/app-shell"
import { useAuth } from "@/components/auth-provider"
import { api, RunDetail } from "@/lib/api"

function label(value: string) {
  return value.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase())
}

export function AuditTraceView({ runId }: { runId: string }) {
  const { account } = useAuth()
  const [trace, setTrace] = useState<RunDetail | null>(null)
  const [error, setError] = useState("")

  useEffect(() => {
    api<RunDetail>(`/api/runs/${encodeURIComponent(runId)}/status`).then(setTrace).catch((requestError: Error) => setError(requestError.message))
  }, [runId])

  const securityEvents = useMemo(() => trace?.events.filter((event) => event.agent.toLowerCase().includes("security") || event.event.toLowerCase().includes("security")) ?? [], [trace])
  const policyEvents = useMemo(() => trace?.events.filter((event) => event.agent.toLowerCase().includes("policy") || event.event.toLowerCase().includes("decision")) ?? [], [trace])
  const citations = trace?.claims.reduce((total, claim) => total + (claim.citations?.length ?? 0), 0) ?? 0
  const canInspect = account?.role === "admin" || account?.role === "systems_engineer"

  function exportTrace() {
    if (!trace) return
    const blob = new Blob([JSON.stringify(trace, null, 2)], { type: "application/json" })
    const url = URL.createObjectURL(blob)
    const anchor = document.createElement("a")
    anchor.href = url
    anchor.download = `aegis-trace-${trace.run.run_id}.json`
    anchor.click()
    URL.revokeObjectURL(url)
  }

  if (!canInspect) return <AppShell><div className="mx-auto max-w-2xl border border-red-200 bg-red-50 p-6"><h1 className="text-lg font-bold text-red-900">Audit access denied</h1><p className="mt-2 text-sm text-red-700">Detailed system traces require Administrator or Systems Engineer privileges.</p></div></AppShell>

  return <AppShell><div className="mx-auto max-w-[1500px]">
    <header className="mb-5 flex flex-col gap-4 border-b border-slate-200 pb-5 xl:flex-row xl:items-end xl:justify-between"><div><Link href="/systems/runs" className="inline-flex items-center gap-2 text-[10px] font-semibold text-slate-500 hover:text-violet-700"><ArrowLeft className="size-3" />Back to verification runs</Link><div className="mt-4 flex items-center gap-2 font-mono text-[9px] font-bold uppercase tracking-[0.14em] text-slate-400"><span>AEGIS://AUDIT</span><span>/</span><span className="text-violet-700">TRACE DETAIL</span></div><h1 className="mt-3 text-3xl font-bold tracking-[-0.045em] text-slate-950">Verification audit trace</h1><p className="mt-2 font-mono text-[10px] text-slate-500">{runId}</p></div><button disabled={!trace} onClick={exportTrace} className="inline-flex h-9 items-center gap-2 bg-slate-950 px-4 text-xs font-semibold text-white disabled:opacity-40"><Download className="size-3.5" />Export JSON</button></header>
    {error && <div className="border border-red-200 bg-red-50 p-4 text-xs text-red-800">{error}</div>}
    {!trace && !error && <div className="h-1 animate-pulse bg-violet-500" />}
    {trace && <>
      <section className="relative overflow-hidden border border-slate-800 bg-[#07101f] p-6 text-white"><div className="absolute right-[-5rem] top-[-7rem] size-64 rounded-full bg-violet-600/20 blur-3xl" /><div className="relative grid gap-6 xl:grid-cols-[1fr_auto] xl:items-end"><div><div className="flex items-center gap-2 font-mono text-[8px] font-bold uppercase text-emerald-400"><Fingerprint className="size-3" />Persisted execution record</div><h2 className="mt-4 max-w-3xl text-xl font-bold">{trace.run.question ?? "Verification request"}</h2><p className="mt-3 text-[10px] text-slate-400">Received {new Date(trace.run.created_at).toLocaleString()} · User ID {trace.run.user_id ?? "system"}</p></div><div className="grid grid-cols-4 gap-px border border-white/10 bg-white/10"><DarkMetric label="Status" value={trace.run.status} /><DarkMetric label="Decision" value={trace.run.action ?? "pending"} /><DarkMetric label="Risk" value={trace.run.risk_level ?? "pending"} /><DarkMetric label="Latency" value={trace.run.latency_ms ? `${trace.run.latency_ms} ms` : "pending"} /></div></div></section>

      <section className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4"><Summary icon={GitBranch} label="Agent events" value={trace.events.length} tone="text-violet-700 bg-violet-50" /><Summary icon={FileSearch} label="Claims checked" value={trace.claims.length} tone="text-blue-700 bg-blue-50" /><Summary icon={CheckCircle2} label="Citations" value={citations} tone="text-emerald-700 bg-emerald-50" /><Summary icon={ShieldAlert} label="Security events" value={securityEvents.length} tone="text-amber-700 bg-amber-50" /></section>

      <div className="mt-4 grid gap-4 2xl:grid-cols-[0.8fr_1.2fr]">
        <section className="border border-slate-200 bg-white"><header className="border-b border-slate-200 p-5"><h2 className="flex items-center gap-2 text-sm font-semibold"><Clock3 className="size-4 text-violet-700" />Chronological execution</h2><p className="mt-1 text-[10px] text-slate-500">Persisted agent handoffs and decisions</p></header><div className="max-h-[720px] overflow-y-auto p-5">{trace.events.map((event, index) => <div key={event.id} className="relative grid grid-cols-[34px_1fr] gap-3 pb-6"><div className="relative"><span className="relative z-10 grid size-8 place-items-center border border-violet-200 bg-violet-50 font-mono text-[9px] font-bold text-violet-700">{index + 1}</span>{index < trace.events.length - 1 && <span className="absolute bottom-[-1.5rem] left-4 top-8 w-px bg-slate-200" />}</div><div><div className="flex flex-wrap items-center gap-2"><p className="text-xs font-semibold">{label(event.event)}</p><span className="bg-slate-100 px-2 py-1 font-mono text-[7px] uppercase text-slate-500">{event.agent}</span></div><p className="mt-1 font-mono text-[8px] text-slate-400">{new Date(event.created_at).toLocaleString()}</p>{event.details && <pre className="mt-2 overflow-x-auto border border-slate-200 bg-slate-50 p-3 text-[8px] leading-4 text-slate-600">{JSON.stringify(event.details, null, 2)}</pre>}</div></div>)}</div></section>

        <div className="space-y-4"><section className="border border-slate-200 bg-white"><header className="border-b border-slate-200 p-5"><h2 className="flex items-center gap-2 text-sm font-semibold"><FileSearch className="size-4 text-blue-700" />Claims and evidence</h2><p className="mt-1 text-[10px] text-slate-500">Claim-level verdicts with traceable source citations</p></header><div className="space-y-3 p-5">{trace.claims.map((claim, index) => <details key={claim.claim_id} className="group border border-slate-200 bg-white" open={index === 0}><summary className="flex cursor-pointer list-none items-start justify-between gap-4 p-4"><div><div className="flex items-center gap-2"><span className="font-mono text-[8px] font-bold text-violet-700">C{index + 1}</span><Verdict value={claim.verdict} /></div><p className="mt-2 text-xs font-semibold leading-5 text-slate-900">{claim.claim_text}</p></div><span className="text-lg text-slate-400 group-open:rotate-45">+</span></summary><div className="border-t border-slate-200 bg-slate-50 p-4"><p className="font-mono text-[8px] font-bold uppercase text-slate-400">Evidence chunks: {claim.evidence_chunk_ids.length}</p><div className="mt-3 space-y-2">{claim.citations?.map((citation) => <article key={citation.chunk_id} className="border border-slate-200 bg-white p-3"><div className="flex flex-wrap items-center justify-between gap-2"><p className="text-[10px] font-semibold text-slate-800">{citation.document_title ?? citation.document_id}</p><span className="font-mono text-[7px] uppercase text-violet-700">v{citation.document_version} · page {citation.page}</span></div><p className="mt-2 text-[9px] leading-4 text-slate-600">{citation.excerpt}</p><p className="mt-2 font-mono text-[7px] uppercase text-slate-400">{citation.document_status}{citation.section_id ? ` · ${citation.section_id}` : ""}</p></article>)}{!claim.citations?.length && <p className="text-[9px] text-slate-500">No citation metadata was persisted for this claim.</p>}</div></div></details>)}{!trace.claims.length && <p className="py-8 text-center text-xs text-slate-500">No claims were recorded.</p>}</div></section>

          <div className="grid gap-4 lg:grid-cols-2"><TracePanel icon={ShieldCheck} title="Security assessment" events={securityEvents} empty="No dedicated security event was recorded." tone="emerald" /><TracePanel icon={LockKeyhole} title="Policy decision" events={policyEvents} empty={`Final outcome: ${trace.run.action ?? "pending"}`} tone="violet" /></div>
          <section className="border border-slate-800 bg-slate-950 p-5 text-white"><div className="flex items-center gap-2"><Bot className="size-4 text-violet-300" /><h2 className="text-sm font-semibold">Released response</h2></div><p className="mt-4 whitespace-pre-wrap text-xs leading-6 text-slate-300">{trace.run.final_answer ?? "No response was released for this execution."}</p></section>
        </div>
      </div>
    </>}
  </div></AppShell>
}

function DarkMetric({ label: name, value }: { label: string; value: string }) { return <div className="min-w-24 bg-[#0b1424] p-3"><p className="font-mono text-[7px] uppercase text-slate-500">{name}</p><p className="mt-2 text-xs font-bold uppercase text-slate-100">{value}</p></div> }
function Summary({ icon: Icon, label: name, value, tone }: { icon: typeof GitBranch; label: string; value: number; tone: string }) { return <article className="border border-slate-200 bg-white p-4"><div className="flex items-center justify-between"><p className="font-mono text-[8px] font-bold uppercase text-slate-400">{name}</p><span className={`grid size-8 place-items-center ${tone}`}><Icon className="size-4" /></span></div><p className="mt-3 text-2xl font-bold">{value}</p></article> }
function Verdict({ value }: { value: string }) { const style = value === "supported" ? "bg-emerald-50 text-emerald-700" : value === "contradicted" ? "bg-red-50 text-red-700" : "bg-amber-50 text-amber-700"; return <span className={`px-2 py-1 font-mono text-[7px] font-bold uppercase ${style}`}>{value}</span> }
function TracePanel({ icon: Icon, title, events, empty, tone }: { icon: typeof ShieldCheck; title: string; events: RunDetail["events"]; empty: string; tone: "emerald" | "violet" }) { return <section className={`border p-4 ${tone === "emerald" ? "border-emerald-200 bg-emerald-50/50" : "border-violet-200 bg-violet-50/50"}`}><div className="flex items-center gap-2"><Icon className={`size-4 ${tone === "emerald" ? "text-emerald-700" : "text-violet-700"}`} /><h3 className="text-xs font-semibold">{title}</h3></div><div className="mt-3 space-y-2">{events.map((event) => <div key={event.id} className="border border-white bg-white/80 p-2"><p className="text-[9px] font-semibold">{label(event.event)}</p><p className="mt-1 line-clamp-2 text-[8px] text-slate-500">{event.details ? JSON.stringify(event.details) : "Recorded"}</p></div>)}{!events.length && <p className="text-[9px] leading-4 text-slate-600">{empty}</p>}</div></section> }
