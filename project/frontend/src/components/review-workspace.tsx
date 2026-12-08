"use client"

import { useCallback, useEffect, useMemo, useState } from "react"
import { AlertTriangle, ArrowLeft, Check, CheckCircle2, ChevronDown, ChevronRight, Clock3, FileCheck2, Gavel, Inbox, LoaderCircle, LockKeyhole, MessageSquareText, RefreshCw, Search, ShieldCheck, UserCheck, XCircle } from "lucide-react"
import type { LucideIcon } from "lucide-react"
import { api, Citation } from "@/lib/api"
import { Button } from "@/components/ui/button"
import { Textarea } from "@/components/ui/textarea"
import { toast } from "sonner"
import { cn } from "@/lib/utils"
import { DemoModeBanner } from "@/components/demo-mode-banner"
import { useOverviewData } from "@/hooks/use-overview-data"

type Review = { review_id: number; run_id: string; status: "pending" | "resolved"; question?: string | null; draft_answer?: string | null; final_answer?: string | null; risk_level?: string | null; user_role: string; action?: string | null; created_at: string; run_created_at: string; reviewer?: string | null; decision?: string | null; notes?: string | null; resolved_at?: string | null }
type ReviewClaim = { claim_id: string; claim_text: string; verdict: string; citations?: Citation[] }
type ReviewDetail = { review: Review; claims: ReviewClaim[]; events: Array<{ event: string; agent: string; details: Record<string, unknown> | null; created_at: string }> }

function readable(value?: string | null) { return value ? value.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase()) : "Not available" }
function verdictTone(value: string) { return value === "supported" ? "bg-emerald-50 text-emerald-700 border-emerald-200" : value === "contradicted" ? "bg-red-50 text-red-700 border-red-200" : "bg-amber-50 text-amber-700 border-amber-200" }

export function ReviewWorkspace() {
  const { isDemoMode, error: runsError } = useOverviewData()
  const [reviews, setReviews] = useState<Review[]>([])
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [detail, setDetail] = useState<ReviewDetail | null>(null)
  const [filter, setFilter] = useState<"pending" | "resolved">("pending")
  const [query, setQuery] = useState("")
  const [notes, setNotes] = useState("")
  const [correctedAnswer, setCorrectedAnswer] = useState("")
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState("")
  const [mobileDetailOpen, setMobileDetailOpen] = useState(false)

  const loadQueue = useCallback(async () => {
    setLoading(true); setError("")
    try {
      const data = await api<Review[]>(`/api/reviews?status=${filter}`)
      setReviews(data)
      setSelectedId((current) => data.some((item) => item.review_id === current) ? current : data[0]?.review_id ?? null)
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Unable to load review queue") }
    finally { setLoading(false) }
  }, [filter])

  useEffect(() => { const timer = window.setTimeout(() => void loadQueue(), 0); return () => window.clearTimeout(timer) }, [loadQueue])
  useEffect(() => {
    if (selectedId == null) return
    api<ReviewDetail>(`/api/reviews/${selectedId}`).then(setDetail).catch((caught) => setError(caught instanceof Error ? caught.message : "Unable to load case"))
  }, [selectedId])

  function selectReview(id: number) { setDetail(null); setNotes(""); setCorrectedAnswer(""); setSelectedId(id); setMobileDetailOpen(true) }
  function changeFilter(value: "pending" | "resolved") { setDetail(null); setSelectedId(null); setMobileDetailOpen(false); setFilter(value) }

  async function resolve(decision: "approve" | "correct" | "block") {
    if (decision === "correct" && !correctedAnswer.trim()) { setError("Enter a corrected answer before resolving this case."); return }
    setSaving(true); setError("")
    try {
      await api(`/api/reviews/${selectedId}/resolve`, { method: "POST", body: JSON.stringify({ decision, notes: notes.trim() || null, corrected_answer: decision === "correct" ? correctedAnswer.trim() : null }) })
      toast.success("Done successfully", { description: `Review case ${selectedId} resolved.` })
      setSelectedId(null); setDetail(null); setMobileDetailOpen(false); await loadQueue()
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Unable to resolve review") }
    finally { setSaving(false) }
  }

  const filtered = useMemo(() => reviews.filter((review) => `${review.question} ${review.run_id}`.toLowerCase().includes(query.toLowerCase())), [query, reviews])
  const stats = useMemo(() => ({ pending: reviews.filter((item) => item.status === "pending").length, highRisk: reviews.filter((item) => item.risk_level === "high").length, mediumRisk: reviews.filter((item) => item.risk_level === "medium").length }), [reviews])
  const selected = detail?.review
  const policyEvent = detail?.events.find((event) => event.event === "decision_created")
  const securityEvent = detail?.events.find((event) => event.event === "security_completed")
  const policyReason = typeof policyEvent?.details?.reason === "string" ? policyEvent.details.reason : "This response requires an authorized reviewer decision."
  const metricCards: Array<[string, string | number, LucideIcon, string]> = [
    ["Queue status", isDemoMode ? "3 pending" : `${stats.pending} pending`, Inbox, "violet"],
    ["High-risk cases", isDemoMode ? 1 : stats.highRisk, AlertTriangle, "red"],
    ["Medium risk", isDemoMode ? 1 : stats.mediumRisk, ShieldCheck, "amber"],
    ["Reviewer policy", "HR + Admin", UserCheck, "emerald"],
  ]

  return <div data-mobile-detail={mobileDetailOpen} className="review-workspace employee-dashboard mx-auto max-w-[1600px]">
    {isDemoMode && <DemoModeBanner />}
    {runsError && <div className="mb-5 border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-800">Unable to check actual verification history. Sample data is hidden.</div>}
    <section className="dashboard-control-plane border border-slate-800 bg-[#07101f] p-4 text-white sm:p-7"><div className="flex flex-col justify-between gap-5 lg:flex-row lg:items-end"><div><div className="flex items-center gap-2 text-[10px] font-bold uppercase tracking-[0.16em] text-amber-300"><span className="size-1.5 bg-amber-400" />Authorized reviewer workspace</div><h1 className="mt-3 text-2xl font-bold tracking-[-0.04em] sm:text-3xl">Human review control desk</h1><p className="mt-2 max-w-2xl text-sm leading-6 text-slate-400">Resolve responses held by evidence, security, or policy controls. Every reviewer action is recorded in the audit trail.</p></div><Button variant="outline" onClick={() => void loadQueue()} disabled={loading} className="w-full border-slate-700 bg-slate-900 text-slate-200 hover:bg-slate-800 hover:text-white sm:w-auto"><RefreshCw className={cn("size-4", loading && "animate-spin")} />Refresh queue</Button></div></section>

    <section className="mt-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">{metricCards.map(([label, value, Icon, tone]) => <div key={label} className={cn("dashboard-kpi relative overflow-hidden border border-slate-200 bg-white p-4", `dashboard-kpi-${tone}`)}><div className="flex items-center justify-between"><div><p className="text-[9px] font-bold uppercase tracking-[0.13em] text-slate-400">{label}</p><p className="mt-2 text-xl font-bold text-slate-950">{value}</p></div><span className="grid size-9 place-items-center bg-slate-50 text-slate-500"><Icon className="size-4" /></span></div></div>)}</section>

    {error && <div role="alert" className="mt-4 border-l-2 border-red-500 bg-red-50 px-4 py-3 text-xs text-red-700">{error}</div>}

    {mobileDetailOpen && <button type="button" onClick={() => setMobileDetailOpen(false)} className="mt-5 flex h-10 w-full items-center gap-2 border border-slate-200 bg-white px-3 text-left text-xs font-semibold text-slate-700 xl:hidden"><ArrowLeft className="size-4 text-violet-700" />Back to review queue</button>}
    <div className="review-master-detail-grid mt-5 grid gap-5 xl:min-h-[650px] xl:grid-cols-[390px_minmax(0,1fr)]">
      <section className="border border-slate-200 bg-white"><header className="border-b border-slate-200 p-4"><div className="flex items-center justify-between"><h2 className="text-sm font-bold text-slate-900">Review queue</h2><span className="font-mono text-[9px] text-slate-400">{filtered.length} CASES</span></div><div className="mt-4 grid grid-cols-2 border border-slate-200 p-1 text-[10px] font-semibold"><button className={cn("px-3 py-2", filter === "pending" ? "bg-slate-950 text-white" : "text-slate-500")} onClick={() => changeFilter("pending")}>Pending</button><button className={cn("px-3 py-2", filter === "resolved" ? "bg-slate-950 text-white" : "text-slate-500")} onClick={() => changeFilter("resolved")}>Resolved</button></div><label className="relative mt-3 block"><Search className="absolute left-3 top-1/2 size-3.5 -translate-y-1/2 text-slate-400" /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search question or run ID" className="h-10 w-full border border-slate-200 bg-slate-50 pl-9 pr-3 text-xs outline-none focus:border-violet-400" /></label></header><div className="max-h-[600px] divide-y divide-slate-100 overflow-y-auto">{loading ? <div className="grid h-40 place-items-center"><LoaderCircle className="size-5 animate-spin text-violet-600" /></div> : isDemoMode ? <div className="divide-y divide-slate-100">{[{ id: "DEMO-HR-01", question: "Review a response about external sharing of confidential reports", risk: "high" }, { id: "DEMO-HR-02", question: "Review a response about customer data retention", risk: "medium" }, { id: "DEMO-HR-03", question: "Review a response about employee access permissions", risk: "low" }].map((item) => <div key={item.id} className="flex gap-3 p-4 opacity-80"><span className={cn("mt-0.5 grid size-8 shrink-0 place-items-center", item.risk === "high" ? "bg-red-50 text-red-600" : "bg-amber-50 text-amber-600")}><MessageSquareText className="size-4" /></span><span className="min-w-0 flex-1"><span className="block text-[11px] font-semibold leading-5 text-slate-800">{item.question}</span><span className="mt-2 flex items-center justify-between text-[8px] uppercase tracking-wider text-slate-400"><span>{item.risk} risk · sample</span><span>{item.id}</span></span></span></div>)}</div> : filtered.length ? filtered.map((review) => <button key={review.review_id} onClick={() => selectReview(review.review_id)} className={cn("flex w-full gap-3 border-l-2 border-transparent p-4 text-left transition hover:bg-slate-50", selectedId === review.review_id && "border-violet-600 bg-violet-50/60")}><span className={cn("mt-0.5 grid size-8 shrink-0 place-items-center", review.risk_level === "high" ? "bg-red-50 text-red-600" : "bg-amber-50 text-amber-600")}><MessageSquareText className="size-4" /></span><span className="min-w-0 flex-1"><span className="line-clamp-2 text-[11px] font-semibold leading-5 text-slate-800">{review.question || "Untitled verification"}</span><span className="mt-2 flex items-center justify-between text-[8px] uppercase tracking-wider text-slate-400"><span>{readable(review.risk_level)} risk</span><span>#{review.review_id}</span></span></span><ChevronRight className="mt-1 size-3.5 text-slate-300" /></button>) : <div className="px-6 py-14 text-center"><CheckCircle2 className="mx-auto size-8 text-emerald-500" /><p className="mt-3 text-xs font-semibold text-slate-700">Queue is clear</p><p className="mt-1 text-[10px] text-slate-400">No {filter} cases require attention.</p></div>}</div></section>

      <section className="border border-slate-200 bg-white">{selected && detail ? <><header className="border-b border-slate-200 p-5"><div className="flex flex-wrap items-start justify-between gap-4"><div><div className="flex items-center gap-2 text-[9px] font-bold uppercase tracking-wider text-violet-700">Case #{selected.review_id}<span className="text-slate-300">·</span><span className="font-mono text-slate-400">{selected.run_id.slice(0, 12)}</span></div><h2 className="mt-2 max-w-3xl text-lg font-bold leading-7 text-slate-950">{selected.question}</h2></div><span className={cn("border px-2.5 py-1 text-[9px] font-bold uppercase", selected.status === "pending" ? "border-amber-200 bg-amber-50 text-amber-700" : "border-emerald-200 bg-emerald-50 text-emerald-700")}>{selected.status}</span></div><div className="mt-4 flex flex-wrap gap-4 text-[9px] uppercase tracking-wider text-slate-400"><span className="flex items-center gap-1.5"><Clock3 className="size-3" />{new Date(selected.created_at).toLocaleString()}</span><span>Requester · {readable(selected.user_role)}</span><span>Risk · {readable(selected.risk_level)}</span></div></header><div className="space-y-5 p-5"><section className="grid gap-3 lg:grid-cols-2"><div className="border border-slate-200 bg-slate-50 p-4"><p className="text-[9px] font-bold uppercase tracking-wider text-slate-400">Held response</p><p className="mt-3 whitespace-pre-wrap text-xs leading-6 text-slate-700">{selected.draft_answer || "No draft response was released."}</p></div><div className="border border-violet-200 bg-violet-50/60 p-4"><p className="text-[9px] font-bold uppercase tracking-wider text-violet-700">Policy reason</p><p className="mt-3 text-xs leading-6 text-slate-700">{policyReason}</p><div className="mt-3 flex items-center gap-2 text-[9px] font-semibold text-slate-500"><ShieldCheck className="size-3.5 text-emerald-600" />Security risk: {readable(typeof securityEvent?.details?.risk === "string" ? securityEvent.details.risk : selected.risk_level)}</div></div></section><section><div className="mb-3 flex items-center justify-between"><h3 className="text-sm font-bold text-slate-900">Claims and evidence</h3><span className="text-[9px] text-slate-400">{detail.claims.length} claims</span></div><div className="space-y-2">{detail.claims.map((claim) => <details key={claim.claim_id} className="group border border-slate-200"><summary className="flex cursor-pointer list-none items-center gap-3 p-4"><span className="font-mono text-[9px] font-bold text-slate-400">{claim.claim_id}</span><span className="flex-1 text-[11px] font-medium text-slate-700">{claim.claim_text}</span><span className={cn("border px-2 py-0.5 text-[8px] font-bold uppercase", verdictTone(claim.verdict))}>{readable(claim.verdict)}</span><ChevronDown className="size-3.5 text-slate-400 transition group-open:rotate-180" /></summary><div className="border-t border-slate-100 bg-slate-50 p-4">{claim.citations?.length ? claim.citations.map((citation, index) => <div key={citation.chunk_id} className="mb-3 border-l-2 border-blue-500 bg-white p-3 last:mb-0"><p className="text-[10px] font-bold text-slate-800">[{index + 1}] {citation.document_title || citation.document_id}</p><p className="mt-2 text-[10px] leading-5 text-slate-600">“{citation.excerpt}”</p><p className="mt-2 font-mono text-[8px] uppercase tracking-wider text-slate-400">v{citation.document_version} · section {citation.section_id || "—"} · page {citation.page}</p></div>) : <p className="text-[10px] text-amber-700">No authorized supporting citations were available.</p>}</div></details>)}</div></section>{selected.status === "pending" ? <section className="border-t border-slate-200 pt-5"><div className="flex items-center gap-2"><Gavel className="size-4 text-violet-700" /><h3 className="text-sm font-bold text-slate-900">Reviewer decision</h3></div><label className="mt-4 block text-[10px] font-bold uppercase tracking-wider text-slate-500">Corrected answer <span className="font-normal normal-case text-slate-400">(required only for correction)</span><Textarea value={correctedAnswer} onChange={(event) => setCorrectedAnswer(event.target.value)} placeholder="Write an evidence-grounded corrected answer…" className="mt-2 min-h-24 bg-slate-50 text-xs normal-case tracking-normal" /></label><label className="mt-4 block text-[10px] font-bold uppercase tracking-wider text-slate-500">Reviewer notes<Textarea value={notes} onChange={(event) => setNotes(event.target.value)} placeholder="Explain the decision for the audit record…" className="mt-2 min-h-20 bg-slate-50 text-xs normal-case tracking-normal" maxLength={2000} /></label><div className="mt-5 grid gap-2 sm:grid-cols-3"><Button disabled={saving} onClick={() => void resolve("approve")} className={cn("bg-emerald-600 text-white hover:bg-emerald-700 active:scale-95 transition-transform duration-100")}>{saving ? <LoaderCircle className="animate-spin" /> : <Check />}Approve</Button><Button disabled={saving || !correctedAnswer.trim()} onClick={() => void resolve("correct")} className={cn("bg-violet-600 text-white hover:bg-violet-700 active:scale-95 transition-transform duration-100")}><FileCheck2 />Correct & release</Button><Button disabled={saving} onClick={() => void resolve("block")} variant="destructive" className={cn("active:scale-95 transition-transform duration-100")}><XCircle />Block</Button></div></section> : <section className="border border-emerald-200 bg-emerald-50 p-4"><div className="flex items-center gap-2 text-xs font-bold text-emerald-800"><CheckCircle2 className="size-4" />Resolved · {readable(selected.decision)}</div><p className="mt-2 text-[10px] text-emerald-800">Reviewer: {selected.reviewer}</p>{selected.notes && <p className="mt-2 text-[10px] leading-5 text-slate-600">{selected.notes}</p>}</section>}</div></> : <div className="grid h-full min-h-[600px] place-items-center text-center"><div><LockKeyhole className="mx-auto size-9 text-slate-300" /><p className="mt-3 text-sm font-semibold text-slate-700">Select a review case</p><p className="mt-1 text-[10px] text-slate-400">Claims, evidence, and decision controls will appear here.</p></div></div>}</section>
    </div>
  </div>
}
