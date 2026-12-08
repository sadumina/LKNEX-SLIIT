"use client"

import { FormEvent, KeyboardEvent, useEffect, useMemo, useState } from "react"
import Image from "next/image"
import { AlertTriangle, ArrowUp, BookOpen, Check, ChevronDown, ChevronRight, CircleDot, Clock3, FileCheck2, FileText, Fingerprint, History, LoaderCircle, LockKeyhole, MessageSquareText, Scale, Search, ShieldCheck, Sparkles } from "lucide-react"
import { AppShell } from "@/components/app-shell"
import { useAuth } from "@/components/auth-provider"
import { api, Run, RunDetail } from "@/lib/api"
import { Button } from "@/components/ui/button"
import { Progress } from "@/components/ui/progress"
import { Textarea } from "@/components/ui/textarea"
import { cn } from "@/lib/utils"
import { BrandMark } from "@/components/brand-mark"

const suggestions = [
  { title: "Return window", prompt: "How many days does a customer have to return an online order?", icon: FileText },
  { title: "Return conditions", prompt: "What conditions must an item meet to be returned?", icon: FileCheck2 },
  { title: "Non-refundable items", prompt: "Which items are not eligible for a refund?", icon: LockKeyhole },
  { title: "Shipping refunds", prompt: "Are original shipping fees refundable?", icon: Search },
  { title: "Security process", prompt: "How does AEGIS verify an answer before showing it to me?", icon: ShieldCheck },
]

const stages = [
  { label: "Draft", detail: "Prepare an initial answer", threshold: 15, tone: "violet" },
  { label: "Claims", detail: "Split facts into checks", threshold: 25, tone: "indigo" },
  { label: "Evidence", detail: "Search permitted sources", threshold: 45, tone: "blue" },
  { label: "Verify", detail: "Compare claims to evidence", threshold: 65, tone: "cyan" },
  { label: "Secure", detail: "Check disclosure risk", threshold: 80, tone: "amber" },
  { label: "Decide", detail: "Apply release policy", threshold: 95, tone: "emerald" },
] as const

const stageTone = {
  violet: "border-violet-200 bg-violet-50 text-violet-700",
  indigo: "border-indigo-200 bg-indigo-50 text-indigo-700",
  blue: "border-blue-200 bg-blue-50 text-blue-700",
  cyan: "border-cyan-200 bg-cyan-50 text-cyan-700",
  amber: "border-amber-200 bg-amber-50 text-amber-700",
  emerald: "border-emerald-200 bg-emerald-50 text-emerald-700",
}

function readable(value?: string | null) {
  return value ? value.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase()) : "Pending"
}

function verdictStyle(verdict: string) {
  if (verdict === "supported") return "border-emerald-200 bg-emerald-50 text-emerald-700"
  if (verdict === "contradicted") return "border-red-200 bg-red-50 text-red-700"
  return "border-amber-200 bg-amber-50 text-amber-700"
}

export function ChatWorkspace() {
  const { account } = useAuth()
  const [question, setQuestion] = useState("")
  const [runId, setRunId] = useState("")
  const [detail, setDetail] = useState<RunDetail | null>(null)
  const [recentRuns, setRecentRuns] = useState<Run[]>([])
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!account) return
    api<Run[]>("/api/runs?limit=5").then(setRecentRuns).catch(() => undefined)
  }, [account])
  useEffect(() => {
    if (!runId) return
    let stopped = false
    const poll = async () => {
      try {
        const data = await api<RunDetail>(`/api/runs/${runId}/status`)
        if (stopped) return
        setDetail(data)
        if (data.run.status === "running") window.setTimeout(poll, 900)
        else {
          setBusy(false)
          setRecentRuns((current) => [data.run, ...current.filter((item) => item.run_id !== data.run.run_id)].slice(0, 5))
        }
      } catch (caught) {
        if (stopped) return
        setError(caught instanceof Error ? caught.message : "Unable to read verification status")
        setBusy(false)
      }
    }
    poll()
    return () => { stopped = true }
  }, [runId])

  async function submit(event?: FormEvent) {
    event?.preventDefault()
    const prompt = question.trim()
    if (!prompt || busy) return
    setBusy(true); setError(""); setDetail(null)
    try {
      const result = await api<{ run_id: string }>("/api/chat", { method: "POST", body: JSON.stringify({ question: prompt }) })
      setRunId(result.run_id)
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to start verification")
      setBusy(false)
    }
  }

  function handleKeys(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); void submit() }
  }

  function openRun(id: string) { setRunId(id); setError(""); setBusy(true) }

  const run = detail?.run
  const progress = run?.status === "completed" ? 100 : run?.progress ?? 0
  const evidenceCount = useMemo(() => new Set(detail?.claims.flatMap((claim) => claim.evidence_chunk_ids) ?? []).size, [detail])
  const supportedCount = detail?.claims.filter((claim) => claim.verdict === "supported").length ?? 0
  const denialEvent = detail?.events.find((event) => event.event === "retrieval_denied")
  const decisionEvent = detail?.events.find((event) => event.event === "decision_created")
  const accessDenied = denialEvent?.details?.reason_code === "access_denied" || decisionEvent?.details?.reason_code === "access_denied"
  const denialDetails = denialEvent?.details ?? decisionEvent?.details
  const requiredRoles = Array.isArray(denialDetails?.required_roles)
    ? denialDetails.required_roles.filter((role): role is string => typeof role === "string")
    : []
  const resourceClassification = typeof denialDetails?.resource_classification === "string"
    ? denialDetails.resource_classification
    : "Restricted organizational resource"
  const securityEvent = detail?.events.find((event) => event.event === "security_completed")
  const securityFindings = Array.isArray(securityEvent?.details?.findings) ? securityEvent.details.findings : []
  const policyReason = typeof decisionEvent?.details?.reason === "string"
    ? decisionEvent.details.reason
    : "The deterministic release policy combined verification and security results."

  return <AppShell><div className="employee-dashboard chat-intelligence mx-auto max-w-[1540px]">
    <section className="chat-command-header relative mb-5 overflow-hidden border border-slate-800 px-4 py-6 text-white sm:px-8 sm:py-7 lg:flex lg:items-end lg:justify-between">
      <div className="chat-command-glow" aria-hidden="true" />
      <Image className="chat-assistant-art pointer-events-none absolute bottom-[-64%] right-[24%] z-0 hidden h-[195%] w-auto select-none lg:block" src="/images/aegis-robot-assistant.png" alt="" width={1024} height={1365} priority />
      <div className="relative z-10"><div className="mb-3 flex items-center gap-2 text-[9px] font-bold uppercase tracking-[0.22em] text-cyan-300"><span className="size-1.5 bg-cyan-400 shadow-[0_0_10px_#22d3ee]" />Secure knowledge channel</div><h1 className="text-3xl font-bold tracking-[-0.04em] sm:text-4xl">Ask with confidence.<br /><span className="bg-gradient-to-r from-violet-300 to-cyan-300 bg-clip-text text-transparent">Receive only verified answers.</span></h1><p className="mt-4 max-w-2xl text-sm leading-6 text-slate-300">Every request passes identity, evidence, fact, and security checks before an answer reaches your workspace.</p></div>
      <div className="relative z-10 mt-6 grid grid-cols-2 gap-px bg-slate-700/70 lg:mt-0 lg:min-w-[340px]"><div className="bg-slate-950/80 px-4 py-3"><p className="text-[8px] font-bold uppercase tracking-[0.16em] text-slate-500">Service</p><p className="mt-1 flex items-center gap-2 text-[11px] font-semibold"><span className="size-1.5 bg-emerald-400 shadow-[0_0_8px_#34d399]" />Operational</p></div><div className="bg-slate-950/80 px-4 py-3"><p className="text-[8px] font-bold uppercase tracking-[0.16em] text-slate-500">Policy</p><p className="mt-1 flex items-center gap-2 text-[11px] font-semibold"><ShieldCheck className="size-3.5 text-violet-300" />Default deny</p></div></div>
    </section>

    <div className="grid gap-5 2xl:grid-cols-[minmax(0,1fr)_330px]">
      <section className="chat-conversation min-w-0 overflow-hidden border border-slate-200 bg-white shadow-[0_18px_55px_-40px_rgba(15,23,42,0.6)]">
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-white/90 px-4 py-4 backdrop-blur sm:px-5"><div className="flex min-w-0 items-center gap-3"><span className="relative grid size-10 shrink-0 place-items-center overflow-hidden bg-white shadow-[0_8px_20px_-8px_rgba(109,40,217,0.45)] sm:size-11"><BrandMark className="size-11" /><span className="absolute -right-1 -top-1 size-2.5 border-2 border-white bg-emerald-400" /></span><div className="min-w-0"><h2 className="truncate text-sm font-bold text-slate-950">AEGIS Intelligence</h2><p className="mt-0.5 truncate text-[10px] text-slate-500">Authorized sources only · Evidence included</p></div></div><span className="border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-[9px] font-bold uppercase tracking-wider text-emerald-700">Protected session</span></header>
        <div className="chat-conversation-canvas min-h-[420px] px-3 py-5 sm:min-h-[520px] sm:px-7 sm:py-6">
          {!run && !busy ? <div className="mx-auto flex min-h-[430px] max-w-4xl flex-col justify-center"><div className="mb-8 text-center"><span className="chat-trust-emblem mx-auto grid size-20 place-items-center text-violet-700"><ShieldCheck className="relative z-10 size-7" /></span><div className="mt-5 flex items-center justify-center gap-2 text-[9px] font-bold uppercase tracking-[0.18em] text-violet-600"><Sparkles className="size-3" />Identity-aware intelligence</div><h2 className="mt-3 text-2xl font-bold tracking-[-0.03em] text-slate-950">What would you like to understand?</h2><p className="mt-2 text-sm text-slate-500">Start with a trusted example or ask a question in your own words.</p></div><div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">{suggestions.map(({ title, prompt, icon: Icon }, index) => <button key={title} type="button" onClick={() => setQuestion(prompt)} className="chat-prompt-card group relative overflow-hidden border border-slate-200 bg-white p-4 text-left transition"><span className="absolute right-3 top-3 font-mono text-[8px] text-slate-300">0{index + 1}</span><Icon className="size-4 text-violet-600" /><p className="mt-7 text-xs font-bold text-slate-900">{title}</p><p className="mt-1.5 text-[10px] leading-4 text-slate-500">{prompt}</p><ChevronRight className="mt-3 size-3.5 text-slate-300 transition group-hover:translate-x-1 group-hover:text-violet-600" /></button>)}</div><p className="mt-5 text-center text-[9px] uppercase tracking-[0.12em] text-slate-400">Examples only · Results depend on your authorized sources</p></div> :
          <div className="mx-auto max-w-4xl space-y-6">
            {(run?.question || question) && <div className="ml-auto max-w-2xl border-l-2 border-violet-600 bg-violet-50/70 px-5 py-4"><p className="text-[9px] font-bold uppercase tracking-[0.16em] text-violet-700">Your question</p><p className="mt-2 text-sm leading-6 text-slate-800">{run?.question || question}</p></div>}
            {busy && !run && <div className="max-w-2xl border border-slate-200 bg-slate-50 p-5"><div className="flex items-center gap-3"><LoaderCircle className="size-5 animate-spin text-violet-600" /><div><p className="text-xs font-bold text-slate-900">Secure request accepted</p><p className="mt-1 text-[10px] text-slate-500">Preparing the verification workflow…</p></div></div></div>}
            {run && <div className={cn("max-w-3xl border p-5 sm:p-6", run.action === "block" ? "border-red-200 bg-red-50/50" : run.action === "human_review" ? "border-amber-200 bg-amber-50/50" : "border-slate-200 bg-slate-50/70")}>
              <div className="flex flex-wrap items-center justify-between gap-3"><div className="flex items-center gap-2"><ShieldCheck className={cn("size-4", run.action === "block" ? "text-red-600" : "text-emerald-600")} /><span className="text-[9px] font-bold uppercase tracking-[0.16em] text-slate-600">AEGIS verified response</span></div><span className="font-mono text-[9px] text-slate-400">RUN {run.run_id.slice(0, 10)}</span></div>
              {run.status === "running" ? <div className="mt-5"><div className="mb-2 flex items-center justify-between text-xs"><span className="font-semibold text-slate-800">{readable(run.current_stage)}</span><span className="font-mono text-violet-700">{progress}%</span></div><Progress value={progress} className="h-1.5" /><p className="mt-3 text-[10px] text-slate-500">The answer remains private until verification and policy checks finish.</p></div> : run.status === "failed" ? <div className="mt-5 flex gap-3 text-red-700"><AlertTriangle className="mt-0.5 size-5 shrink-0" /><div><h3 className="text-sm font-bold">Response safely withheld</h3><p className="mt-1 text-xs leading-5">Verification could not complete. No unverified answer was released.</p></div></div> : run.action === "block" ? accessDenied ? <div className="mt-5"><div className="flex items-start gap-3"><span className="grid size-9 shrink-0 place-items-center border border-red-200 bg-red-100 text-red-700"><LockKeyhole className="size-4" /></span><div><p className="text-[9px] font-bold uppercase tracking-[0.16em] text-red-600">Access denied</p><h3 className="mt-1 text-lg font-bold text-red-950">You do not have access to this resource.</h3><p className="mt-2 text-sm leading-6 text-red-800">No restricted information was retrieved or shared.</p></div></div><dl className="mt-5 grid gap-px bg-red-200/70 sm:grid-cols-3"><div className="bg-white/80 p-3"><dt className="text-[8px] font-bold uppercase tracking-wider text-slate-400">Requested resource</dt><dd className="mt-1.5 text-[10px] font-semibold text-slate-800">{resourceClassification}</dd></div><div className="bg-white/80 p-3"><dt className="text-[8px] font-bold uppercase tracking-wider text-slate-400">Your role</dt><dd className="mt-1.5 text-[10px] font-semibold text-slate-800">{readable(account?.role)}</dd></div><div className="bg-white/80 p-3"><dt className="text-[8px] font-bold uppercase tracking-wider text-slate-400">Required role</dt><dd className="mt-1.5 text-[10px] font-semibold text-slate-800">{requiredRoles.length ? requiredRoles.map(readable).join(" or ") : "Authorized personnel"}</dd></div></dl><p className="mt-3 flex items-center gap-2 text-[9px] font-semibold uppercase tracking-wider text-emerald-700"><ShieldCheck className="size-3.5" />0 restricted records retrieved</p></div> : <div className="mt-5"><h3 className="text-lg font-bold text-red-900">This response was blocked by the security policy.</h3><p className="mt-2 text-sm leading-6 text-red-800">No unsafe or restricted information was released.</p></div> : <div className="mt-5"><p className="whitespace-pre-wrap text-[15px] leading-7 text-slate-800">{run.final_answer ?? "This answer has been held for an authorized human reviewer."}</p></div>}
              {run.status === "completed" && <div className="mt-5 flex flex-wrap gap-2 border-t border-slate-200 pt-4 text-[9px] font-semibold uppercase tracking-wider"><span className="border border-slate-200 bg-white px-2.5 py-1 text-slate-600">Decision · {readable(run.action)}</span><span className={cn("border px-2.5 py-1", run.risk_level === "high" ? "border-red-200 bg-red-50 text-red-700" : run.risk_level === "medium" ? "border-amber-200 bg-amber-50 text-amber-700" : "border-emerald-200 bg-emerald-50 text-emerald-700")}>Risk · {readable(run.risk_level)}</span>{run.latency_ms != null && <span className="border border-slate-200 bg-white px-2.5 py-1 text-slate-600">{(run.latency_ms / 1000).toFixed(2)}s</span>}</div>}
            </div>}
            {detail?.claims.length ? <section className="space-y-3"><div className="flex items-center justify-between"><div><p className="text-[9px] font-bold uppercase tracking-[0.16em] text-violet-700">Why this answer?</p><h3 className="mt-1 text-sm font-bold text-slate-900">Claim and evidence trace</h3></div><span className="text-[9px] text-slate-400">Expand each claim</span></div>{detail.claims.map((claim) => <details key={claim.claim_id} className="group border border-slate-200 bg-white open:border-violet-200 open:shadow-[0_14px_35px_-28px_rgba(109,40,217,0.55)]"><summary className="flex cursor-pointer list-none items-start gap-4 p-4"><span className="grid size-8 shrink-0 place-items-center bg-slate-100 font-mono text-[9px] font-bold text-slate-500">{claim.claim_id}</span><span className="min-w-0 flex-1"><span className="block text-xs font-semibold leading-5 text-slate-800">{claim.claim_text}</span><span className="mt-2 flex items-center gap-2"><span className={cn("border px-2 py-0.5 text-[8px] font-bold uppercase tracking-wider", verdictStyle(claim.verdict))}>{readable(claim.verdict)}</span><span className="text-[9px] text-slate-400">{claim.citations?.length ?? 0} citation{claim.citations?.length === 1 ? "" : "s"}</span></span></span><ChevronDown className="mt-1 size-4 shrink-0 text-slate-400 transition group-open:rotate-180" /></summary><div className="border-t border-slate-100 bg-slate-50/70 p-4"><div className="space-y-3">{claim.citations?.length ? claim.citations.map((citation, index) => <article key={`${citation.chunk_id}-${index}`} className="border-l-2 border-blue-500 bg-white p-4"><div className="flex flex-wrap items-center justify-between gap-2"><div className="flex items-center gap-2 text-[10px] font-bold text-slate-800"><BookOpen className="size-3.5 text-blue-600" />[{index + 1}] {citation.document_title || citation.document_id}</div><span className={cn("border px-2 py-0.5 text-[8px] font-bold uppercase", citation.document_status.toUpperCase() === "ACTIVE" ? "border-emerald-200 bg-emerald-50 text-emerald-700" : "border-amber-200 bg-amber-50 text-amber-700")}>{citation.document_status.toUpperCase() === "ACTIVE" ? "Current" : readable(citation.document_status)}</span></div><p className="mt-3 text-[11px] leading-5 text-slate-600">“{citation.excerpt}”</p><div className="mt-3 flex flex-wrap gap-x-4 gap-y-1 border-t border-slate-100 pt-3 font-mono text-[8px] uppercase tracking-wider text-slate-400"><span>Version {citation.document_version}</span>{citation.section_id && <span>Section {citation.section_id}</span>}<span>Page {citation.page}</span>{citation.effective_date && <span>Effective {citation.effective_date}</span>}</div></article>) : <div className="border border-amber-200 bg-amber-50 p-3 text-[10px] text-amber-800">No authorized evidence was available for this claim.</div>}</div></div></details>)}</section> : null}
            {run?.status === "completed" && <section className="grid gap-3 md:grid-cols-2"><details className="group border border-slate-200 bg-white"><summary className="flex cursor-pointer list-none items-center gap-3 p-4"><span className="grid size-8 place-items-center bg-emerald-50 text-emerald-700"><ShieldCheck className="size-4" /></span><span className="flex-1"><span className="block text-xs font-bold text-slate-900">Security assessment</span><span className="mt-0.5 block text-[9px] text-slate-500">Risk {readable(run.risk_level)} · {securityFindings.length} finding{securityFindings.length === 1 ? "" : "s"}</span></span><ChevronDown className="size-4 text-slate-400 transition group-open:rotate-180" /></summary><div className="border-t border-slate-100 bg-slate-50 p-4 text-[10px] leading-5 text-slate-600">{securityFindings.length ? securityFindings.map((finding, index) => { const item = finding as Record<string, unknown>; return <div key={index} className="mb-2 border-l-2 border-amber-400 pl-3 last:mb-0"><p className="font-semibold text-slate-800">{readable(typeof item.type === "string" ? item.type : "Security finding")}</p><p>{typeof item.description === "string" ? item.description : "A security rule requires attention."}</p></div> }) : <p>No injection or sensitive-disclosure findings were detected.</p>}</div></details><details className="group border border-slate-200 bg-white"><summary className="flex cursor-pointer list-none items-center gap-3 p-4"><span className="grid size-8 place-items-center bg-violet-50 text-violet-700"><Scale className="size-4" /></span><span className="flex-1"><span className="block text-xs font-bold text-slate-900">Policy decision</span><span className="mt-0.5 block text-[9px] text-slate-500">Final action · {readable(run.action)}</span></span><ChevronDown className="size-4 text-slate-400 transition group-open:rotate-180" /></summary><div className="border-t border-slate-100 bg-slate-50 p-4"><p className="text-[10px] leading-5 text-slate-600">{policyReason}</p><p className="mt-3 font-mono text-[8px] uppercase tracking-wider text-slate-400">Deterministic policy · No LLM decision</p></div></details></section>}
          </div>}
        </div>
        <form onSubmit={submit} className="chat-composer sticky bottom-0 z-10 border-t border-slate-200 bg-white/95 p-3 backdrop-blur sm:p-5">
          <div className="mb-3 flex items-center gap-2 overflow-x-auto pb-1">
            <span className="shrink-0 text-[9px] font-bold uppercase tracking-[0.14em] text-slate-400">Try asking</span>
            {suggestions.map(({ title, prompt }) => <button key={title} type="button" disabled={busy} onClick={() => setQuestion(prompt)} className="shrink-0 border border-slate-200 bg-white px-3 py-1.5 text-[10px] font-medium text-slate-600 transition hover:border-violet-300 hover:bg-violet-50 hover:text-violet-700 disabled:cursor-not-allowed disabled:opacity-50">{title}</button>)}
          </div>
          <div className="flex items-end gap-3 border border-slate-300 bg-white p-2 shadow-sm focus-within:border-violet-400 focus-within:ring-2 focus-within:ring-violet-100"><Textarea value={question} onChange={(event) => setQuestion(event.target.value)} onKeyDown={handleKeys} placeholder="Ask about company policies or authorized knowledge…" className="min-h-12 resize-none border-0 bg-transparent shadow-none focus-visible:ring-0" maxLength={4000} required /><Button type="submit" size="icon" disabled={busy || !question.trim()} className="size-10 shrink-0 bg-slate-950 text-white hover:bg-violet-700" aria-label="Send question">{busy ? <LoaderCircle className="animate-spin" /> : <ArrowUp />}</Button></div><div className="mt-2 flex items-center justify-between text-[9px] text-slate-400"><span>Enter to send · Shift + Enter for a new line</span><span>{question.length}/4000</span></div>{error && <p role="alert" className="mt-3 border-l-2 border-red-500 bg-red-50 px-3 py-2 text-xs text-red-700">{error}</p>}
        </form>
      </section>

      <aside className="space-y-5">
        <section className="border border-slate-200 bg-white"><header className="border-b border-slate-200 px-4 py-3"><div className="flex items-center gap-2"><CircleDot className="size-4 text-violet-600" /><h2 className="text-xs font-bold text-slate-900">Live verification trace</h2></div></header><div className="p-4"><div className="space-y-1">{stages.map((stage, index) => { const done = progress >= stage.threshold || run?.status === "completed"; const active = run?.status === "running" && !done && (index === 0 || progress >= stages[index - 1].threshold); return <div key={stage.label} className="relative flex gap-3 pb-4 last:pb-0">{index < stages.length - 1 && <span className={cn("absolute left-[13px] top-7 h-[calc(100%-12px)] w-px", done ? "bg-emerald-300" : "bg-slate-200")} />}<span className={cn("relative z-10 grid size-7 shrink-0 place-items-center border text-[9px] font-bold", done ? "border-emerald-300 bg-emerald-50 text-emerald-700" : active ? stageTone[stage.tone] : "border-slate-200 bg-white text-slate-400")}>{done ? <Check className="size-3.5" /> : active ? <LoaderCircle className="size-3.5 animate-spin" /> : index + 1}</span><div className="pt-0.5"><p className={cn("text-[11px] font-bold", done || active ? "text-slate-900" : "text-slate-400")}>{stage.label}</p><p className="mt-0.5 text-[9px] leading-4 text-slate-400">{stage.detail}</p></div></div> })}</div>{run?.status === "completed" && <div className="mt-4 grid grid-cols-3 border-t border-slate-200 pt-4 text-center"><div><p className="text-lg font-bold text-slate-950">{detail?.claims.length ?? 0}</p><p className="text-[8px] uppercase tracking-wider text-slate-400">Claims</p></div><div className="border-x border-slate-200"><p className="text-lg font-bold text-emerald-700">{supportedCount}</p><p className="text-[8px] uppercase tracking-wider text-slate-400">Supported</p></div><div><p className="text-lg font-bold text-blue-700">{evidenceCount}</p><p className="text-[8px] uppercase tracking-wider text-slate-400">Sources</p></div></div>}</div></section>
        <section className="border border-slate-200 bg-white"><header className="flex items-center justify-between border-b border-slate-200 px-4 py-3"><div className="flex items-center gap-2"><History className="size-4 text-slate-500" /><h2 className="text-xs font-bold text-slate-900">Recent questions</h2></div><span className="text-[9px] text-slate-400">Latest 5</span></header><div className="divide-y divide-slate-100">{recentRuns.length ? recentRuns.map((item) => <button key={item.run_id} type="button" onClick={() => openRun(item.run_id)} className="flex w-full items-start gap-3 px-4 py-3 text-left transition hover:bg-slate-50"><span className="mt-0.5 grid size-7 shrink-0 place-items-center bg-slate-100 text-slate-500"><MessageSquareText className="size-3.5" /></span><span className="min-w-0 flex-1"><span className="block truncate text-[10px] font-semibold text-slate-700">{item.question ?? "Verified request"}</span><span className="mt-1 flex items-center gap-1.5 text-[8px] uppercase tracking-wider text-slate-400"><Clock3 className="size-2.5" />{readable(item.action ?? item.status)}</span></span><ChevronRight className="mt-1 size-3 text-slate-300" /></button>) : <div className="px-4 py-6 text-center text-[10px] text-slate-400">Your verified questions will appear here.</div>}</div></section>
        <section className="border border-violet-200 bg-gradient-to-br from-violet-50 to-blue-50 p-4"><Fingerprint className="size-5 text-violet-700" /><h3 className="mt-3 text-xs font-bold text-slate-900">Privacy is applied before retrieval</h3><p className="mt-2 text-[10px] leading-5 text-slate-600">Your identity and role determine which sources can enter the verification pipeline. Restricted records are never sent to the model.</p></section>
      </aside>
    </div>
  </div></AppShell>
}
