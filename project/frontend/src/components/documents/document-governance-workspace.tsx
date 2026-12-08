"use client"

import { useEffect, useMemo, useState } from "react"
import {
  AlertTriangle, ArrowRight, CalendarDays, Check, CheckCircle2, Clock3,
  Download, Eye, FileArchive, FileCheck2, FileClock, FileSearch, FileText,
  Filter, History, Info, LoaderCircle, LockKeyhole, Search,
  RefreshCw, ShieldCheck, UploadCloud, UserRound, X,
} from "lucide-react"
import { toast } from "sonner"
import { useAuth } from "@/components/auth-provider"
import { Button } from "@/components/ui/button"
import { Progress } from "@/components/ui/progress"
import { Textarea } from "@/components/ui/textarea"
import { cn } from "@/lib/utils"
import { documentService } from "@/lib/document-service"
import type { DocumentComparison, DocumentStatus, DocumentType, DocumentUploadInput, GovernanceDocument, ReviewDecision } from "@/types/document"

type View = "vault" | "review" | "history"

const statusStyle: Record<DocumentStatus, string> = {
  active: "border-emerald-200 bg-emerald-50 text-emerald-700",
  pending_review: "border-violet-200 bg-violet-50 text-violet-700",
  superseded: "border-slate-200 bg-slate-100 text-slate-600",
  rejected: "border-red-200 bg-red-50 text-red-700",
  processing: "border-blue-200 bg-blue-50 text-blue-700",
}

const changeStyle = {
  added: "border-emerald-200 bg-emerald-50 text-emerald-700",
  modified: "border-amber-200 bg-amber-50 text-amber-700",
  removed: "border-red-200 bg-red-50 text-red-700",
  unchanged: "border-slate-200 bg-slate-50 text-slate-600",
}

const formatDate = (value: string | null | undefined) => value ? new Intl.DateTimeFormat("en", { dateStyle: "medium" }).format(new Date(value.length === 10 ? `${value}T00:00:00` : value)) : "Not scheduled"
const readable = (value: string) => value.replaceAll("_", " ").replace(/\b\w/g, (character) => character.toUpperCase())
function savedDecisions(result: DocumentComparison | null): Record<string, ReviewDecision> {
  const decisions: Record<string, ReviewDecision> = {}
  result?.changes.forEach((change) => { if (change.decision) decisions[change.id] = change.decision })
  return decisions
}
function savedComments(result: DocumentComparison | null): Record<string, string> {
  const comments: Record<string, string> = {}
  result?.changes.forEach((change) => { if (change.comment) comments[change.id] = change.comment })
  return comments
}

export function DocumentGovernanceWorkspace() {
  const { account } = useAuth()
  const [view, setView] = useState<View>("vault")
  const [documents, setDocuments] = useState<GovernanceDocument[]>([])
  const [selectedId, setSelectedId] = useState("")
  const [comparison, setComparison] = useState<DocumentComparison | null>(null)
  const [query, setQuery] = useState("")
  const [typeFilter, setTypeFilter] = useState("all")
  const [statusFilter, setStatusFilter] = useState("all")
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState("")
  const [detailsOpen, setDetailsOpen] = useState(false)
  const [uploadOpen, setUploadOpen] = useState(false)
  const [approvalOpen, setApprovalOpen] = useState(false)
  const [decisions, setDecisions] = useState<Record<string, ReviewDecision>>({})
  const [comments, setComments] = useState<Record<string, string>>({})

  useEffect(() => {
    if (account?.role !== "hr" && account?.role !== "hr_reviewer") return
    let active = true
    documentService.listDocuments()
      .then(async (items) => {
        if (!active) return
        setDocuments(items)
        const pending = items.find(
          (item) => item.canReview && item.extractionAvailable,
        )
        const first = pending ?? items[0]
        if (!first) return
        setSelectedId(first.id)
        if (pending) {
          const result = await documentService.compareVersions(pending.id)
          if (active) {
            setComparison(result)
            setDecisions(savedDecisions(result))
            setComments(savedComments(result))
          }
        }
      })
      .catch((caught) => { if (active) setError(caught instanceof Error ? caught.message : "Unable to load document governance data") })
      .finally(() => { if (active) setLoading(false) })
    const refreshAssignments = () => {
      documentService.listDocuments()
        .then((items) => { if (active) setDocuments(items) })
        .catch((caught) => {
          if (!active) return
          setDocuments([])
          setError(caught instanceof Error ? caught.message : "Reviewer session expired")
        })
    }
    const timer = window.setInterval(refreshAssignments, 5_000)
    window.addEventListener("focus", refreshAssignments)
    return () => {
      active = false
      window.clearInterval(timer)
      window.removeEventListener("focus", refreshAssignments)
    }
  }, [account?.role])

  const selected = documents.find((document) => document.id === selectedId) ?? documents[0]
  const filteredDocuments = useMemo(() => documents.filter((document) => {
    const matchesSearch = `${document.title} ${document.owner} ${document.id}`.toLowerCase().includes(query.toLowerCase())
    return matchesSearch && (typeFilter === "all" || document.type === typeFilter) && (statusFilter === "all" || document.status === statusFilter)
  }), [documents, query, statusFilter, typeFilter])
  const stats = useMemo(() => ({
    total: documents.length,
    active: documents.filter((document) => document.status === "active").length,
    pending: documents.filter((document) => document.status === "pending_review").length,
    superseded: documents.filter((document) => document.status === "superseded").length,
  }), [documents])
  const requiredChanges = comparison?.changes.filter((change) => change.required) ?? []
  const reviewedRequired = requiredChanges.filter((change) => decisions[change.id]).length
  const allRequiredReviewed = Boolean(comparison?.ready) && reviewedRequired === requiredChanges.length

  if (account?.role !== "hr" && account?.role !== "hr_reviewer") return <AccessDenied />
  if (loading) return <div className="grid min-h-[620px] place-items-center"><div className="text-center"><LoaderCircle className="mx-auto size-7 animate-spin text-violet-600" /><p className="mt-3 text-xs font-semibold text-slate-600">Loading governed documents…</p></div></div>

  const openDocument = (document: GovernanceDocument) => { setSelectedId(document.id); setDetailsOpen(true) }
  const refreshAccess = async () => {
    setRefreshing(true)
    try {
      const items = await documentService.listDocuments()
      setDocuments(items)
      setError("")
      toast.success("Reviewer access refreshed")
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to refresh reviewer access")
    } finally {
      setRefreshing(false)
    }
  }
  const chooseForReview = async (document: GovernanceDocument) => {
    if (!document.canReview) {
      setError(
        "This document is pending, but it is not assigned to your reviewer account. An administrator must assign you before extraction can be opened.",
      )
      return
    }
    if (!document.extractionAvailable) {
      setError(
        "This assigned version has no extraction record yet. Ask an administrator to retry document extraction before review.",
      )
      return
    }
    try {
      setSelectedId(document.id)
      const result = await documentService.compareVersions(document.id)
      setComparison(result)
      setDecisions(savedDecisions(result))
      setComments(savedComments(result))
      setView("review")
      setError("")
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to load the assigned review")
    }
  }
  const stageDecision = (id: string, decision: Exclude<ReviewDecision, null>) => {
    setDecisions((current) => ({ ...current, [id]: decision }))
    toast.success(`Change ${decision}`, { description: "The decision will be persisted with the business review." })
  }
  const refreshDocuments = async () => {
    const items = await documentService.listDocuments()
    setDocuments(items)
    if (selectedId) {
      const selectedItem = items.find((item) => item.id === selectedId)
      if (selectedItem?.canReview && selectedItem.extractionAvailable) {
        const result = await documentService.compareVersions(selectedId)
        setComparison(result)
      } else {
        setComparison(null)
      }
    }
  }

  return <div className="document-governance-workspace mx-auto max-w-[1650px]">
    <header className="border border-slate-800 bg-[#07101f] px-4 py-5 text-white sm:px-7 sm:py-6">
      <div className="flex flex-col justify-between gap-5 lg:flex-row lg:items-end">
        <div><div className="flex items-center gap-2 font-mono text-[10px] font-bold uppercase tracking-[0.16em] text-cyan-300"><ShieldCheck className="size-3.5" />HR document governance</div><h1 className="mt-3 text-2xl font-bold tracking-[-0.04em] sm:text-3xl">Document vault & amendment review</h1><p className="mt-2 max-w-3xl text-sm leading-6 text-slate-400">Control effective HR knowledge, compare proposed versions, and review every amendment before it can enter the retrieval pipeline.</p></div>
        <div className="grid gap-2 sm:flex sm:flex-wrap sm:items-center"><div className="min-w-0 border border-cyan-400/30 bg-cyan-400/5 px-3 py-2 text-left sm:text-right"><p className="font-mono text-[8px] uppercase tracking-wider text-cyan-300">Authenticated reviewer</p><p className="mt-0.5 truncate text-xs font-semibold text-white">{account.email} · {readable(account.role)}</p></div><Button variant="outline" onClick={() => void refreshAccess()} disabled={refreshing} className="w-full border-slate-600 bg-transparent text-white hover:bg-white/10 hover:text-white sm:w-auto">{refreshing ? <LoaderCircle className="animate-spin" /> : <RefreshCw />}Refresh access</Button><Button onClick={() => setUploadOpen(true)} className="w-full bg-[#3478f6] text-white hover:bg-blue-600 sm:w-auto"><UploadCloud />Upload document</Button></div>
      </div>
      <div className="mt-6 flex flex-wrap items-center gap-x-5 gap-y-2 border-t border-white/10 pt-4 font-mono text-[8px] uppercase tracking-wider text-slate-400"><span className="flex items-center gap-2 text-emerald-400"><span className="size-1.5 rounded-full bg-emerald-400" />SQLite vault connected</span><span>Default-deny access</span><span>Immutable version history</span><span className="text-cyan-300">Approved resolved sections → authorized retrieval</span></div>
    </header>

    <nav className="mt-5 flex overflow-x-auto border border-slate-200 bg-white p-1" aria-label="Document governance sections">
      {([[
        "vault", "Document vault", FileArchive,
      ], ["review", "Review changes", FileCheck2], ["history", "Version history", History]] as const).map(([id, label, Icon]) => <button key={id} onClick={() => setView(id)} className={cn("flex min-w-max items-center gap-2 border-b-2 border-transparent px-5 py-3 text-xs font-semibold text-slate-500 transition hover:bg-slate-50 hover:text-slate-900", view === id && "border-violet-600 bg-violet-50 text-violet-800")}><Icon className="size-4" />{label}</button>)}
    </nav>

    {error && <div role="alert" className="mt-5 border-l-2 border-red-500 bg-red-50 px-4 py-3 text-xs text-red-700">{error}</div>}
    {view === "vault" && <VaultView documents={filteredDocuments} stats={stats} query={query} setQuery={setQuery} typeFilter={typeFilter} setTypeFilter={setTypeFilter} statusFilter={statusFilter} setStatusFilter={setStatusFilter} onOpen={openDocument} onReview={chooseForReview} onUpload={() => setUploadOpen(true)} />}
    {view === "review" && <ReviewView comparison={comparison} decisions={decisions} comments={comments} setDecision={(id, decision) => { if (decision) stageDecision(id, decision) }} setComment={(id, comment) => setComments((current) => ({ ...current, [id]: comment }))} reviewed={reviewedRequired} required={requiredChanges.length} allReviewed={allRequiredReviewed} onPrepareApproval={() => setApprovalOpen(true)} onExtractionChanged={async () => { const result = selected ? await documentService.compareVersions(selected.id) : null; setComparison(result); setDecisions(savedDecisions(result)); setComments(savedComments(result)) }} />}
    {view === "history" && <HistoryView documents={documents} selected={selected} setSelectedId={setSelectedId} />}

    {uploadOpen && <UploadOverlay documents={documents} onClose={() => setUploadOpen(false)} onUploaded={() => void refreshDocuments()} />}
    {detailsOpen && selected && <DetailsOverlay document={selected} onClose={() => setDetailsOpen(false)} onReview={() => { setDetailsOpen(false); void chooseForReview(selected) }} />}
    {approvalOpen && comparison && <ApprovalOverlay documentId={comparison.documentId} versionId={comparison.proposedVersionId} revision={comparison.revision} decisions={decisions} comments={comments} initialVersion={comparison.initialVersion} allReviewed={allRequiredReviewed} accepted={Object.values(decisions).filter((value) => value === "accepted").length} rejected={Object.values(decisions).filter((value) => value === "rejected").length} onClose={() => setApprovalOpen(false)} onApproved={() => { setApprovalOpen(false); setView("vault"); void refreshDocuments() }} />}
  </div>
}

function VaultView({ documents, stats, query, setQuery, typeFilter, setTypeFilter, statusFilter, setStatusFilter, onOpen, onReview, onUpload }: {
  documents: GovernanceDocument[]; stats: { total: number; active: number; pending: number; superseded: number }; query: string; setQuery: (value: string) => void; typeFilter: string; setTypeFilter: (value: string) => void; statusFilter: string; setStatusFilter: (value: string) => void; onOpen: (document: GovernanceDocument) => void; onReview: (document: GovernanceDocument) => void; onUpload: () => void
}) {
  const cards = [["Total documents", stats.total, FileText, "blue"], ["Active documents", stats.active, CheckCircle2, "emerald"], ["Pending reviews", stats.pending, FileClock, "violet"], ["Superseded", stats.superseded, History, "slate"]] as const
  return <div className="mt-5 space-y-5">
    <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">{cards.map(([label, value, Icon, tone]) => <div key={label} className={cn("border bg-white p-4", tone === "blue" && "border-l-2 border-blue-500", tone === "emerald" && "border-l-2 border-emerald-500", tone === "violet" && "border-l-2 border-violet-500", tone === "slate" && "border-l-2 border-slate-400")}><div className="flex items-center justify-between"><div><p className="font-mono text-[8px] font-bold uppercase tracking-[0.14em] text-slate-400">{label}</p><p className="mt-2 text-2xl font-bold text-slate-950">{value}</p></div><span className="grid size-10 place-items-center bg-slate-50 text-slate-600"><Icon className="size-4" /></span></div></div>)}</section>
    <section className="border border-slate-200 bg-white"><header className="flex flex-col gap-4 border-b border-slate-200 p-4 xl:flex-row xl:items-center xl:justify-between"><div><h2 className="text-sm font-bold text-slate-950">Governed HR documents</h2><p className="mt-1 text-[10px] text-slate-500">Live metadata from the authenticated SQLite document vault</p></div><div className="flex flex-col gap-2 sm:flex-row"><label className="relative"><Search className="absolute left-3 top-1/2 size-3.5 -translate-y-1/2 text-slate-400" /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search documents" className="h-10 w-full border border-slate-200 bg-slate-50 pl-9 pr-3 text-xs outline-none focus:border-blue-500 sm:w-64" /></label><Select value={typeFilter} onChange={setTypeFilter} label="Document type" options={["all", "Document", "Policy", "Procedure", "Handbook", "Standard"]} /><Select value={statusFilter} onChange={setStatusFilter} label="Status" options={["all", "active", "pending_review", "superseded", "rejected"]} /></div></header>
      <div className="overflow-x-auto"><table className="w-full min-w-[900px] text-left"><thead className="bg-slate-50 font-mono text-[8px] uppercase tracking-wider text-slate-500"><tr><th className="px-5 py-3">Document</th><th className="px-4 py-3">Category</th><th className="px-4 py-3">Owner</th><th className="px-4 py-3">Version</th><th className="px-4 py-3">Last updated</th><th className="px-4 py-3">Status</th><th className="px-5 py-3 text-right">Actions</th></tr></thead><tbody className="divide-y divide-slate-100">{documents.map((document) => <tr key={document.id} className="transition hover:bg-slate-50/80"><td className="px-5 py-4"><button onClick={() => onOpen(document)} className="text-left"><span className="block text-xs font-semibold text-slate-900 hover:text-blue-700">{document.title}</span><span className="mt-1 block font-mono text-[8px] text-slate-400">{document.id} · {document.access}</span></button></td><td className="px-4 py-4 text-[10px] text-slate-600">{document.type}</td><td className="px-4 py-4 text-[10px] text-slate-600">{document.owner}</td><td className="px-4 py-4 font-mono text-[10px] font-semibold text-slate-700">{document.currentVersion}</td><td className="px-4 py-4 text-[10px] text-slate-600">{formatDate(document.updatedAt)}</td><td className="px-4 py-4"><StatusBadge status={document.status} /></td><td className="px-5 py-4"><div className="flex items-center justify-end gap-2"><Button size="sm" variant="outline" onClick={() => onOpen(document)}><Eye />Details</Button>{document.canReview && document.extractionAvailable && <Button size="sm" onClick={() => void onReview(document)} className="bg-violet-600 text-white hover:bg-violet-700"><FileCheck2 />Review</Button>}{document.status === "pending_review" && !document.canReview && <span className="font-mono text-[8px] uppercase text-slate-400">Awaiting assignment</span>}{document.canReview && !document.extractionAvailable && <span className="font-mono text-[8px] uppercase text-amber-600">Extraction unavailable</span>}</div></td></tr>)}</tbody></table></div>
      <div className="divide-y divide-slate-200 md:hidden">{documents.map((document) => <article key={document.id} className="p-4"><div className="flex items-start justify-between gap-3"><button onClick={() => onOpen(document)} className="min-w-0 text-left"><span className="block text-sm font-semibold leading-5 text-slate-950">{document.title}</span><span className="mt-1 block truncate font-mono text-[9px] text-slate-400">{document.id}</span></button><StatusBadge status={document.status} /></div><dl className="mt-4 grid grid-cols-2 gap-x-4 gap-y-3 text-xs"><div><dt className="font-mono text-[9px] font-bold uppercase text-slate-400">Category</dt><dd className="mt-1 text-slate-700">{document.type}</dd></div><div><dt className="font-mono text-[9px] font-bold uppercase text-slate-400">Version</dt><dd className="mt-1 font-semibold text-slate-700">{document.currentVersion}</dd></div><div><dt className="font-mono text-[9px] font-bold uppercase text-slate-400">Owner</dt><dd className="mt-1 truncate text-slate-700">{document.owner}</dd></div><div><dt className="font-mono text-[9px] font-bold uppercase text-slate-400">Updated</dt><dd className="mt-1 text-slate-700">{formatDate(document.updatedAt)}</dd></div></dl><div className="mt-4 grid grid-cols-2 gap-2"><Button size="sm" variant="outline" onClick={() => onOpen(document)}><Eye />Details</Button>{document.canReview && document.extractionAvailable ? <Button size="sm" onClick={() => void onReview(document)} className="bg-violet-600 text-white hover:bg-violet-700"><FileCheck2 />Review</Button> : <div className="flex min-h-9 items-center justify-center border border-slate-200 bg-slate-50 px-2 text-center font-mono text-[9px] uppercase text-slate-500">{document.canReview ? "Extraction unavailable" : "Awaiting assignment"}</div>}</div></article>)}</div>
      {!documents.length && <div className="px-6 py-16 text-center"><FileSearch className="mx-auto size-8 text-slate-300" /><p className="mt-3 text-sm font-semibold text-slate-700">No documents match these filters</p><button onClick={onUpload} className="mt-3 text-xs font-semibold text-blue-700">Upload a new document</button></div>}
    </section>
  </div>
}

function ReviewView({ comparison, decisions, comments, setDecision, setComment, reviewed, required, allReviewed, onPrepareApproval, onExtractionChanged }: { comparison: DocumentComparison | null; decisions: Record<string, ReviewDecision>; comments: Record<string, string>; setDecision: (id: string, decision: ReviewDecision) => void; setComment: (id: string, comment: string) => void; reviewed: number; required: number; allReviewed: boolean; onPrepareApproval: () => void; onExtractionChanged: () => Promise<void> }) {
  if (!comparison) return <section className="mt-5 border border-slate-200 bg-white px-6 py-20 text-center"><FileCheck2 className="mx-auto size-9 text-slate-300" /><h2 className="mt-3 text-sm font-bold">No proposed amendment selected</h2><p className="mt-1 text-xs text-slate-500">Choose a pending document from the vault to start comparison.</p></section>
  const counts = comparison.changes.reduce<Record<string, number>>((result, change) => ({ ...result, [change.type]: (result[change.type] ?? 0) + 1 }), {})
  return <div className="mt-5 space-y-5">
    {comparison.extraction && comparison.extraction.status !== "EXTRACTION_APPROVED" && <ExtractionReviewPanel extraction={comparison.extraction} onUpdated={onExtractionChanged} />}
    {!comparison.ready && <div role="status" className="flex gap-3 border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900"><AlertTriangle className="size-4 shrink-0" /><p>Comparison and business approval remain unavailable until extraction is finalized with complete coverage and all blocks approved.</p></div>}
    {comparison.ready && <div className="grid gap-5 2xl:grid-cols-[minmax(0,1fr)_360px]">
      <div className="space-y-5">
        <section className="border border-slate-200 bg-white">
          <header className="border-b border-slate-200 p-5"><div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-center"><div><p className="font-mono text-[8px] font-bold uppercase tracking-wider text-violet-700">{comparison.initialVersion ? "Original document" : "Document comparison"}</p><h2 className="mt-2 text-lg font-bold text-slate-950">{comparison.initialVersion ? "Review the original effective content" : "Current effective content vs amendment"}</h2></div><div className="flex items-center gap-3"><VersionChip label="Current approved" version={comparison.currentVersion} date={comparison.currentEffectiveDate} tone="slate" /><ArrowRight className="size-4 text-slate-300" /><VersionChip label="Proposed" version={comparison.proposedVersion} date={comparison.proposedEffectiveDate} tone="violet" /></div></div></header>
          <div className="grid divide-y divide-slate-200 sm:grid-cols-4 sm:divide-x sm:divide-y-0">{(["added", "modified", "removed", "unchanged"] as const).map((type) => <div key={type} className="p-4"><p className="font-mono text-[8px] uppercase text-slate-400">{type}</p><p className={cn("mt-1 text-xl font-bold", type === "added" && "text-emerald-700", type === "modified" && "text-amber-700", type === "removed" && "text-red-700", type === "unchanged" && "text-slate-700")}>{counts[type] ?? 0}</p></div>)}</div>
        </section>
        <section className="space-y-3">{comparison.changes.map((change, index) => <article key={change.id} className={cn("border bg-white transition", decisions[change.id] === "accepted" && "border-emerald-300 shadow-[inset_3px_0_0_#16a34a]", decisions[change.id] === "rejected" && "border-red-300 shadow-[inset_3px_0_0_#dc2626]", !decisions[change.id] && "border-slate-200")}><header className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 p-4"><div className="flex gap-3"><span className="grid size-7 place-items-center bg-slate-100 font-mono text-[9px] font-bold text-slate-500">{String(index + 1).padStart(2, "0")}</span><div><div className="flex flex-wrap items-center gap-2"><h3 className="text-xs font-bold text-slate-900">{change.section}</h3><span className={cn("border px-2 py-0.5 font-mono text-[7px] font-bold uppercase", changeStyle[change.type])}>{change.type}</span>{change.required && <span className="font-mono text-[7px] font-bold uppercase text-violet-700">Review required</span>}</div><p className="mt-1 text-[10px] text-slate-500">{change.summary}</p></div></div><span className="font-mono text-[8px] text-slate-400">{change.id}</span></header><div className="grid lg:grid-cols-2"><ContentPanel label="Current approved content" content={change.oldContent} tone={change.type === "removed" ? "red" : "slate"} /><ContentPanel label="Proposed content" content={change.proposedContent} tone={change.type === "added" ? "green" : change.type === "modified" ? "amber" : "slate"} /></div>{change.required && <footer className="grid gap-3 border-t border-slate-100 bg-slate-50 p-4 lg:grid-cols-[1fr_auto]"><Textarea value={comments[change.id] ?? ""} onChange={(event) => setComment(change.id, event.target.value)} placeholder="Add reviewer comment for the audit record…" className="min-h-16 bg-white text-xs" /><div className="flex items-end gap-2"><Button size="sm" variant="outline" onClick={() => setDecision(change.id, "rejected")} className={cn("border-red-200 text-red-700 hover:bg-red-50", decisions[change.id] === "rejected" && "bg-red-600 text-white hover:bg-red-700")}><X />Reject section</Button><Button size="sm" onClick={() => setDecision(change.id, "accepted")} className={cn("bg-emerald-600 text-white hover:bg-emerald-700", decisions[change.id] === "accepted" && "ring-2 ring-emerald-200")}><Check />Accept section</Button></div></footer>}</article>)}</section>
      </div>
      <aside className="space-y-4 2xl:sticky 2xl:top-24 2xl:self-start"><section className="border border-slate-200 bg-white p-5"><div className="flex items-center justify-between"><div><p className="font-mono text-[8px] font-bold uppercase tracking-wider text-slate-400">Review progress</p><p className="mt-2 text-2xl font-bold text-slate-950">{reviewed} / {required}</p></div><span className="grid size-10 place-items-center bg-violet-50 text-violet-700"><FileCheck2 className="size-5" /></span></div><Progress value={required ? (reviewed / required) * 100 : 100} className="mt-4" /><p className="mt-3 text-[10px] leading-5 text-slate-500">Every proposed change needs an explicit decision. Rejected sections retain their prior approved text and sources.</p></section>
        <section className="border border-slate-200 bg-white p-5"><div className="flex items-center gap-2"><Eye className="size-4 text-blue-600" /><h3 className="text-sm font-bold">Effective document preview</h3></div><div className="mt-4 space-y-3 border border-slate-200 bg-slate-50 p-4">{comparison.initialVersion ? <p className="text-[9px] text-slate-500">The approved extraction becomes the original effective content.</p> : comparison.changes.filter((change) => decisions[change.id] === "accepted" && change.proposedContent).map((change) => <div key={change.id}><p className="text-[9px] font-bold text-slate-800">{change.section}</p><p className="mt-1 line-clamp-3 text-[9px] leading-4 text-slate-500">{change.proposedContent}</p></div>)}</div><p className="mt-3 flex gap-2 text-[9px] leading-4 text-slate-500"><Info className="mt-0.5 size-3 shrink-0 text-blue-600" />Unchanged and rejected sections keep their original approved source references.</p></section>
        <Button disabled={!allReviewed} onClick={onPrepareApproval} className="h-11 w-full bg-violet-600 text-white hover:bg-violet-700"><ShieldCheck />Prepare {comparison.initialVersion ? "original" : "amendment"} approval</Button>{!allReviewed && <p className="text-center text-[9px] text-amber-700">Review all {required} required changes to continue.</p>}
      </aside>
    </div>}
  </div>
}

function ExtractionReviewPanel({ extraction, onUpdated }: { extraction: NonNullable<DocumentComparison["extraction"]>; onUpdated: () => Promise<void> }) {
  const [busy, setBusy] = useState(false)
  const unresolved = extraction.blocks.filter((block) => block.review_status === "PENDING" || block.review_status === "CORRECTED")
  const hasHighQualityPending = extraction.blocks.some((block) => block.review_status === "PENDING" && block.quality === "HIGH_QUALITY")
  const update = async (operation: () => Promise<unknown>) => {
    setBusy(true)
    try { await operation(); await onUpdated() }
    catch (caught) { toast.error("Extraction review failed", { description: caught instanceof Error ? caught.message : "The backend rejected the extraction review." }) }
    finally { setBusy(false) }
  }
  return <section className="border border-amber-200 bg-white">
    <header className="flex flex-wrap items-center justify-between gap-3 border-b border-amber-100 bg-amber-50 p-4"><div><p className="font-mono text-[8px] font-bold uppercase tracking-wider text-amber-800">Extraction review · {extraction.status}</p><p className="mt-1 text-xs text-amber-900">Approve extracted blocks and finalize complete coverage before business review.</p></div>
      <div className="flex gap-2">{hasHighQualityPending && <Button size="sm" variant="outline" disabled={busy} onClick={() => void update(() => documentService.approveRemaining(extraction.version_id, extraction.revision))}>Approve high-quality blocks</Button>}{unresolved.length === 0 && !extraction.finalized_at && <Button size="sm" disabled={busy} onClick={() => void update(() => documentService.finalizeExtraction(extraction.version_id, extraction.revision))} className="bg-amber-700 text-white">Finalize extraction</Button>}</div>
    </header>
    {extraction.coverage_warnings.length > 0 && <div className="border-b border-amber-100 px-4 py-3 text-[10px] text-amber-900">Coverage warnings: {extraction.coverage_warnings.join(", ")}</div>}
    <div className="divide-y divide-slate-100">{extraction.blocks.map((block) => <article key={block.block_id} className="flex flex-wrap items-start justify-between gap-3 p-4"><div className="min-w-0 flex-1"><div className="flex flex-wrap items-center gap-2"><span className="font-mono text-[8px] text-slate-400">{block.block_id}</span><span className="text-[8px] font-bold uppercase text-slate-600">{block.review_status} · {block.quality}</span>{block.section && <span className="text-[8px] text-slate-500">Section {block.section}</span>}</div><p className="mt-2 whitespace-pre-wrap text-[10px] leading-5 text-slate-700">{block.corrected_text ?? block.extracted_text}</p></div>{(block.review_status === "PENDING" || block.review_status === "CORRECTED") && <Button size="sm" variant="outline" disabled={busy} onClick={() => void update(() => documentService.approveExtractionBlock(extraction.version_id, block.block_id, extraction.revision))}><Check />Approve block</Button>}</article>)}</div>
    {extraction.blocks.length === 0 && <p className="p-4 text-xs text-red-700">No extractable blocks were produced. This version cannot be approved.</p>}
  </section>
}

function HistoryView({ documents, selected, setSelectedId }: { documents: GovernanceDocument[]; selected?: GovernanceDocument; setSelectedId: (id: string) => void }) {
  return <div className="mt-5 grid gap-5 xl:grid-cols-[330px_minmax(0,1fr)]"><section className="border border-slate-200 bg-white p-4"><p className="font-mono text-[8px] font-bold uppercase tracking-wider text-slate-400">Select document</p><div className="mt-3 space-y-1">{documents.map((document) => <button key={document.id} onClick={() => setSelectedId(document.id)} className={cn("w-full border-l-2 border-transparent p-3 text-left transition hover:bg-slate-50", selected?.id === document.id && "border-violet-600 bg-violet-50")}><span className="block text-[11px] font-semibold text-slate-800">{document.title}</span><span className="mt-1 block font-mono text-[8px] text-slate-400">{document.id} · {document.versions.length} versions</span></button>)}</div></section><section className="border border-slate-200 bg-white p-6"><div className="flex items-start justify-between gap-4"><div><p className="font-mono text-[8px] font-bold uppercase tracking-wider text-violet-700">Immutable version timeline</p><h2 className="mt-2 text-xl font-bold text-slate-950">{selected?.title}</h2></div><History className="size-5 text-slate-400" /></div><div className="relative mt-7 space-y-0 before:absolute before:bottom-5 before:left-[17px] before:top-5 before:w-px before:bg-slate-200">{selected?.versions.map((version) => <div key={version.id} className="relative flex gap-5 pb-7 last:pb-0"><span className={cn("z-10 mt-1 grid size-9 shrink-0 place-items-center border bg-white", version.status === "effective" ? "border-emerald-300 text-emerald-700" : version.status === "proposed" ? "border-violet-300 text-violet-700" : "border-slate-200 text-slate-400")}><FileText className="size-4" /></span><div className="flex-1 border border-slate-200 p-4"><div className="flex flex-wrap items-start justify-between gap-2"><div><div className="flex items-center gap-2"><span className="text-sm font-bold text-slate-900">{version.version}</span><span className={cn("border px-2 py-0.5 font-mono text-[7px] font-bold uppercase", version.status === "effective" ? "border-emerald-200 bg-emerald-50 text-emerald-700" : version.status === "proposed" ? "border-violet-200 bg-violet-50 text-violet-700" : version.status === "rejected" ? "border-red-200 bg-red-50 text-red-700" : "border-slate-200 bg-slate-50 text-slate-500")}>{version.status}</span></div><p className="mt-2 text-[10px] text-slate-500">Uploaded {formatDate(version.uploadedAt)} · effective {formatDate(version.effectiveDate)}</p></div><Button size="sm" variant="outline" onClick={() => toast.info("Historical comparison is read-only in demonstration mode.")}><FileSearch />Compare</Button></div><div className="mt-3 flex flex-wrap gap-4 border-t border-slate-100 pt-3 font-mono text-[8px] text-slate-400"><span>Extraction quality not reported</span><span>{version.reviewer ? `Reviewed by ${version.reviewer}` : "Reviewer identity unavailable"}</span></div></div></div>)}</div></section></div>
}

function UploadOverlay({ documents, onClose, onUploaded }: { documents: GovernanceDocument[]; onClose: () => void; onUploaded: () => void }) {
  const [file, setFile] = useState<File | null>(null)
  const [title, setTitle] = useState("")
  const type: DocumentType = "Document"
  const [kind, setKind] = useState<"original" | "amendment">("original")
  const [parentId, setParentId] = useState("")
  const [effectiveDate, setEffectiveDate] = useState("")
  const [progress, setProgress] = useState(0)
  const [processing, setProcessing] = useState(false)
  const [dragging, setDragging] = useState(false)
  const [formError, setFormError] = useState("")
  const stages = ["Uploading", "Text extraction", "Extraction review", "Amendment comparison", "Business decision"]
  const activeStage = Math.min(4, Math.floor(progress / 21))
  const eligibleParents = documents.filter((document) => document.status === "active")
  const chooseFile = (candidate?: File) => { if (!candidate) return; const allowed = ["pdf", "docx", "txt", "md", "csv", "html", "htm", "rtf", "xlsx", "pptx", "png", "jpg", "jpeg", "tif", "tiff", "bmp", "webp"]; const extension = candidate.name.split(".").pop()?.toLowerCase(); if (!extension || !allowed.includes(extension)) { setFormError("Select a supported PDF, Word, spreadsheet, presentation, image, or text file."); return }; setFile(candidate); setFormError(""); if (!title) setTitle(candidate.name.replace(/\.[^.]+$/, "")) }
  const submit = async () => {
    if (kind === "amendment" && eligibleParents.length === 0) { setFormError("Upload and approve an original document before creating an amendment."); return }
    if (kind === "amendment" && !parentId) { setFormError("Select the effective parent document for this amendment."); return }
    if (!file || !title.trim()) { setFormError("Complete the file and document title fields."); return }
    setProcessing(true); setFormError("")
    try {
      const input: DocumentUploadInput = { file, title: title.trim(), type, uploadKind: kind, parentDocumentId: parentId || undefined, effectiveDate: kind === "amendment" ? effectiveDate : undefined }
      const result = await documentService.upload(input, setProgress)
      toast.success("Document saved for review", { description: `${result.version} is in the private vault. Extraction and business review are both required before retrieval.` })
      onUploaded()
      onClose()
    } catch (caught) { setFormError(caught instanceof Error ? caught.message : "Upload processing failed") }
    finally { setProcessing(false) }
  }
  return <Overlay title="Upload governed document" subtitle="Prepare an original or amendment for extraction review and business approval." onClose={processing ? undefined : onClose} wide>
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_310px]">
      <div className="space-y-4">
        <div onDragOver={(event) => { event.preventDefault(); setDragging(true) }} onDragLeave={() => setDragging(false)} onDrop={(event) => { event.preventDefault(); setDragging(false); chooseFile(event.dataTransfer.files[0]) }} className={cn("border-2 border-dashed p-8 text-center transition", dragging ? "border-blue-500 bg-blue-50" : "border-slate-300 bg-slate-50")}>
          <UploadCloud className="mx-auto size-8 text-blue-600" />
          <p className="mt-3 text-sm font-bold text-slate-800">Drop a document here</p>
          <p className="mt-1 text-[10px] text-slate-500">PDF, Word, spreadsheet, presentation, image, or text file</p>
          <label className="mt-4 inline-flex h-9 cursor-pointer items-center border border-slate-300 bg-white px-4 text-xs font-semibold text-slate-700 hover:border-blue-400">
            <input type="file" accept=".pdf,.docx,.txt,.md,.csv,.html,.htm,.rtf,.xlsx,.pptx,.png,.jpg,.jpeg,.tif,.tiff,.bmp,.webp" className="sr-only" onChange={(event) => chooseFile(event.target.files?.[0])} />Browse files
          </label>
          {file && <p className="mt-3 font-mono text-[9px] text-emerald-700">{file.name} · {(file.size / 1024).toFixed(1)} KB</p>}
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Document title"><input value={title} onChange={(event) => setTitle(event.target.value)} className="form-control" /></Field>
          <Field label="Upload type"><select value={kind} onChange={(event) => { const next = event.target.value as "original" | "amendment"; setKind(next); if (next === "original") setParentId(""); setFormError("") }} className="form-control"><option value="original">Original document</option><option value="amendment" disabled={eligibleParents.length === 0}>Amendment{eligibleParents.length === 0 ? " (requires an active document)" : ""}</option></select></Field>
          {kind === "amendment" && <Field label="Effective date (optional)"><input type="date" value={effectiveDate} onChange={(event) => setEffectiveDate(event.target.value)} className="form-control" /></Field>}
          {kind === "amendment" && <Field label="Parent document"><select value={parentId} onChange={(event) => setParentId(event.target.value)} className="form-control"><option value="">Select effective parent</option>{eligibleParents.map((document) => <option key={document.id} value={document.id}>{document.title} ({document.currentVersion})</option>)}</select></Field>}
        </div>
        {eligibleParents.length === 0 && <p className="flex items-start gap-2 border border-blue-200 bg-blue-50 px-3 py-2 text-[10px] leading-5 text-blue-800"><Info className="mt-0.5 size-3.5 shrink-0" />Upload and approve an original document before creating an amendment.</p>}
        {formError && <p role="alert" className="border-l-2 border-red-500 bg-red-50 px-3 py-2 text-[10px] text-red-700">{formError}</p>}
      </div>
      <aside className="border border-slate-200 bg-slate-50 p-5">
        <p className="font-mono text-[8px] font-bold uppercase tracking-wider text-slate-500">Processing pipeline</p>
        <div className="mt-5 space-y-4">{stages.map((stage, index) => <div key={stage} className="flex items-center gap-3"><span className={cn("grid size-7 place-items-center border text-[9px] font-bold", progress === 100 || index < activeStage ? "border-emerald-300 bg-emerald-50 text-emerald-700" : index === activeStage && progress ? "border-blue-300 bg-blue-50 text-blue-700" : "border-slate-200 bg-white text-slate-400")}>{progress === 100 || index < activeStage ? <Check className="size-3" /> : index + 1}</span><span className="text-[10px] font-semibold text-slate-700">{stage}</span></div>)}</div>
        {processing && <div className="mt-6"><Progress value={progress} /><p className="mt-2 text-right font-mono text-[8px] text-slate-500">{progress}%</p></div>}
        <div className="mt-6 border-t border-slate-200 pt-4 text-[9px] leading-5 text-slate-500"><LockKeyhole className="mb-2 size-4 text-violet-600" />The document remains private and pending until extraction and business approval. An administrator must grant reviewer and reader access explicitly.</div>
      </aside>
    </div>
    <div className="mt-6 flex justify-end gap-2"><Button variant="outline" onClick={onClose} disabled={processing}>Cancel</Button><Button onClick={() => void submit()} disabled={processing} className="bg-blue-600 text-white hover:bg-blue-700">{processing ? <LoaderCircle className="animate-spin" /> : <UploadCloud />}Process document</Button></div>
  </Overlay>
}

function DetailsOverlay({ document, onClose, onReview }: { document: GovernanceDocument; onClose: () => void; onReview: () => void }) {
  const downloadable = document.versions.find((version) => version.status === "effective") ?? document.versions[0]
  return <Overlay title={document.title} subtitle={`${document.id} · secure document vault`} onClose={onClose}>
    <div className="grid gap-4 sm:grid-cols-2">
      <Detail label="Owner" value={document.owner} icon={UserRound} />
      <Detail label="Reader scope" value={document.access} icon={LockKeyhole} />
      <Detail label="Effective version" value={document.currentVersion} icon={FileText} />
      <Detail label="Extraction quality" value="Not reported by the vault" icon={FileSearch} />
      <Detail label="Last updated" value={formatDate(document.updatedAt)} icon={CalendarDays} />
      <Detail label="Review status" value={readable(document.status)} icon={ShieldCheck} />
    </div>
    <div className="mt-5 border border-slate-200 bg-slate-50 p-4"><p className="font-mono text-[8px] font-bold uppercase text-slate-400">Document purpose</p><p className="mt-2 text-xs leading-6 text-slate-700">{document.description}</p></div>
    <div className="mt-5"><p className="font-mono text-[8px] font-bold uppercase text-slate-400">Version history</p><div className="mt-3 space-y-2">{document.versions.map((version) => <div key={version.id} className="flex items-center gap-3 border border-slate-200 p-3"><Clock3 className="size-4 text-slate-400" /><div className="flex-1"><p className="text-[10px] font-semibold text-slate-800">{version.version} · {readable(version.status)}</p><p className="mt-1 text-[8px] text-slate-400">Uploaded {formatDate(version.uploadedAt)} · effective {formatDate(version.effectiveDate)}</p></div></div>)}</div></div>
    <div className="mt-6 flex flex-wrap justify-end gap-2"><Button variant="outline" disabled={!downloadable} onClick={() => downloadable && void documentService.downloadOriginal(document.id, downloadable.id).catch((caught: unknown) => toast.error("Download failed", { description: caught instanceof Error ? caught.message : "The vault denied this download." }))}><Download />Download original</Button>{document.canReview && document.extractionAvailable && <Button onClick={onReview} className="bg-violet-600 text-white hover:bg-violet-700"><FileCheck2 />Review pending version</Button>}{document.status === "pending_review" && !document.canReview && <span className="self-center font-mono text-[8px] uppercase text-slate-400">Awaiting reviewer assignment</span>}{document.canReview && !document.extractionAvailable && <span className="self-center font-mono text-[8px] uppercase text-amber-600">Extraction unavailable</span>}</div>
  </Overlay>
}

function ApprovalOverlay({ documentId, versionId, revision, decisions, comments, initialVersion, allReviewed, accepted, rejected, onClose, onApproved }: { documentId: string; versionId: string; revision: number; decisions: Record<string, ReviewDecision>; comments: Record<string, string>; initialVersion: boolean; allReviewed: boolean; accepted: number; rejected: number; onClose: () => void; onApproved: () => void }) {
  const [saving, setSaving] = useState(false)
  const [notes, setNotes] = useState("")
  const approve = async () => {
    setSaving(true)
    try {
      const result = await documentService.reviewVersion(documentId, versionId, revision, decisions, comments, notes, "approve")
      toast.success(result.business_status === "EFFECTIVE" ? "Version is now effective" : "Business approval recorded", { description: result.business_status === "EFFECTIVE" ? "Resolved sections are available through authorized vault retrieval." : "The version remains private until its effective date." })
      onApproved()
    } catch (caught) { toast.error("Approval was not completed", { description: caught instanceof Error ? caught.message : "The backend rejected the approval." }) }
    finally { setSaving(false) }
  }
  const reject = async () => {
    if (!notes.trim()) {
      toast.error("A rejection note is required")
      return
    }
    setSaving(true)
    try {
      await documentService.reviewVersion(documentId, versionId, revision, {}, {}, notes, "reject")
      toast.success("Version rejected", { description: "The current effective version and its evidence remain unchanged." })
      onApproved()
    } catch (caught) { toast.error("Rejection was not recorded", { description: caught instanceof Error ? caught.message : "The backend rejected the review." }) }
    finally { setSaving(false) }
  }
  return <Overlay title="Confirm business review" subtitle="The backend stores the section decisions and resolved source lineage before activation." onClose={saving ? undefined : onClose}>
    <div className="grid grid-cols-2 gap-3"><div className="border border-emerald-200 bg-emerald-50 p-4"><p className="font-mono text-[8px] uppercase text-emerald-700">Accepted sections</p><p className="mt-1 text-xl font-bold text-emerald-800">{accepted}</p></div><div className="border border-red-200 bg-red-50 p-4"><p className="font-mono text-[8px] uppercase text-red-700">Rejected sections</p><p className="mt-1 text-xl font-bold text-red-800">{rejected}</p></div></div>
    <label className="mt-4 block"><span className="mb-2 block text-[9px] font-bold uppercase tracking-wider text-slate-500">Business review notes</span><Textarea value={notes} onChange={(event) => setNotes(event.target.value)} placeholder={initialVersion ? "Record the original document approval rationale…" : "Record the amendment approval or rejection rationale…"} className="min-h-20" /></label>
    <div className="mt-4 flex gap-3 border border-blue-200 bg-blue-50 p-4 text-[10px] leading-5 text-blue-900"><Info className="mt-0.5 size-4 shrink-0" /><p>Approval publishes a provenance-checked effective artifact. Rejected sections retain their prior approved source; the vault authorizes retrieval per reader.</p></div>
    <div className="mt-6 flex justify-between gap-2"><Button variant="outline" onClick={() => void reject()} disabled={saving} className="border-red-200 text-red-700">Reject entire version</Button><div className="flex gap-2"><Button variant="outline" onClick={onClose} disabled={saving}>Return to review</Button><Button onClick={() => void approve()} disabled={!allReviewed || saving} className="bg-violet-600 text-white"><ShieldCheck />{saving ? "Saving review…" : "Approve reviewed sections"}</Button></div></div>
  </Overlay>
}

function AccessDenied() { return <div className="grid min-h-[620px] place-items-center border border-slate-200 bg-white p-8 text-center"><div><span className="mx-auto grid size-14 place-items-center bg-red-50 text-red-600"><LockKeyhole className="size-6" /></span><h1 className="mt-4 text-xl font-bold text-slate-950">HR access required</h1><p className="mx-auto mt-2 max-w-md text-xs leading-6 text-slate-500">Document governance is restricted to authenticated HR reviewers. No document metadata was requested from the backend.</p></div></div> }
function Overlay({ title, subtitle, onClose, wide, children }: { title: string; subtitle: string; onClose?: () => void; wide?: boolean; children: React.ReactNode }) { return <div className="fixed inset-0 z-50 grid place-items-center bg-[#020817]/70 p-0 backdrop-blur-md sm:p-4" role="dialog" aria-modal="true" aria-label={title}><section className={cn("h-dvh max-h-none w-full overflow-y-auto border border-slate-200 bg-white shadow-[0_30px_100px_rgba(2,8,23,0.35)] sm:h-auto sm:max-h-[94vh]", wide ? "governance-upload-modal sm:max-w-6xl" : "sm:max-w-2xl")}><header className="sticky top-0 z-20 flex items-start justify-between gap-3 border-b border-slate-200 bg-white/95 px-4 py-4 backdrop-blur sm:gap-4 sm:px-6 sm:py-5"><div className="flex min-w-0 items-start gap-4"><span className="mt-0.5 hidden size-10 place-items-center bg-blue-600 text-white shadow-[0_8px_24px_rgba(37,99,235,0.25)] sm:grid"><UploadCloud className="size-5" /></span><div className="min-w-0"><p className="font-mono text-[9px] font-bold uppercase tracking-[0.16em] text-blue-600">Secure document intake</p><h2 className="mt-1 text-base font-bold text-slate-950 sm:text-lg">{title}</h2><p className="mt-1 text-xs text-slate-500">{subtitle}</p></div></div>{onClose && <Button size="icon-sm" variant="ghost" onClick={onClose} aria-label="Close dialog" className="shrink-0 hover:bg-red-50 hover:text-red-600"><X /></Button>}</header><div className={cn("p-4 sm:p-6", wide && "bg-[#f8fafc]")}>{children}</div></section></div> }
function Select({ value, onChange, label, options }: { value: string; onChange: (value: string) => void; label: string; options: string[] }) { return <label className="relative"><Filter className="absolute left-3 top-1/2 size-3 -translate-y-1/2 text-slate-400" /><span className="sr-only">{label}</span><select value={value} onChange={(event) => onChange(event.target.value)} className="h-10 w-full appearance-none border border-slate-200 bg-white pl-8 pr-8 text-[10px] text-slate-600 outline-none focus:border-blue-500 sm:w-40">{options.map((option) => <option key={option} value={option}>{option === "all" ? `All ${label.toLowerCase()}s` : readable(option)}</option>)}</select></label> }
function StatusBadge({ status }: { status: DocumentStatus }) { return <span className={cn("inline-flex border px-2 py-1 font-mono text-[7px] font-bold uppercase", statusStyle[status])}>{readable(status)}</span> }
function VersionChip({ label, version, date, tone }: { label: string; version: string; date: string | null; tone: "slate" | "violet" }) { return <div className={cn("border px-3 py-2", tone === "violet" ? "border-violet-200 bg-violet-50" : "border-slate-200 bg-slate-50")}><p className="font-mono text-[7px] uppercase text-slate-400">{label}</p><p className="mt-1 text-[10px] font-bold text-slate-800">{version} · {formatDate(date)}</p></div> }
function ContentPanel({ label, content, tone }: { label: string; content: string | null; tone: "slate" | "red" | "green" | "amber" }) { return <div className={cn("min-h-32 p-4 lg:first:border-r lg:first:border-slate-100", tone === "red" && "bg-red-50/70", tone === "green" && "bg-emerald-50/70", tone === "amber" && "bg-amber-50/60")}><p className="font-mono text-[8px] font-bold uppercase text-slate-400">{label}</p><p className={cn("mt-3 whitespace-pre-wrap text-[11px] leading-6", !content && "italic text-slate-400", tone === "red" && "text-red-900 line-through decoration-red-400", tone === "green" && "text-emerald-900", tone === "amber" && "text-amber-950", tone === "slate" && "text-slate-700")}>{content ?? "No corresponding content"}</p></div> }
function Field({ label, children }: { label: string; children: React.ReactNode }) { return <label className="block"><span className="mb-2 block text-[9px] font-bold uppercase tracking-wider text-slate-500">{label}</span>{children}</label> }
function Detail({ label, value, icon: Icon }: { label: string; value: string; icon: typeof FileText }) { return <div className="flex gap-3 border border-slate-200 p-4"><span className="grid size-9 shrink-0 place-items-center bg-slate-50 text-blue-600"><Icon className="size-4" /></span><div><p className="font-mono text-[8px] uppercase text-slate-400">{label}</p><p className="mt-1 text-[11px] font-semibold text-slate-800">{value}</p></div></div> }
