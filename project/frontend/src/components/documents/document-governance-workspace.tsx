"use client"

import { useEffect, useMemo, useState } from "react"
import {
  AlertTriangle, ArrowRight, CalendarDays, Check, CheckCircle2, Clock3,
  Download, Eye, FileArchive, FileCheck2, FileClock, FileSearch, FileText,
  Filter, History, Info, LoaderCircle, LockKeyhole, Search,
  ShieldCheck, UploadCloud, UserRound, X,
} from "lucide-react"
import { toast } from "sonner"
import { useAuth } from "@/components/auth-provider"
import { Button } from "@/components/ui/button"
import { Progress } from "@/components/ui/progress"
import { Textarea } from "@/components/ui/textarea"
import { cn } from "@/lib/utils"
import { documentService } from "@/lib/document-service"
import type { AccessLevel, DocumentComparison, DocumentStatus, DocumentType, DocumentUploadInput, GovernanceDocument, ReviewDecision } from "@/types/document"

type View = "vault" | "review" | "history"

const statusStyle: Record<DocumentStatus, string> = {
  active: "border-emerald-200 bg-emerald-50 text-emerald-700",
  pending_review: "border-violet-200 bg-violet-50 text-violet-700",
  superseded: "border-slate-200 bg-slate-100 text-slate-600",
  processing: "border-blue-200 bg-blue-50 text-blue-700",
}

const changeStyle = {
  added: "border-emerald-200 bg-emerald-50 text-emerald-700",
  modified: "border-amber-200 bg-amber-50 text-amber-700",
  removed: "border-red-200 bg-red-50 text-red-700",
  unchanged: "border-slate-200 bg-slate-50 text-slate-600",
}

const formatDate = (value: string) => new Intl.DateTimeFormat("en", { dateStyle: "medium" }).format(new Date(`${value}T00:00:00`))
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
  const hasHrAccess = account?.role === "hr" || account?.role === "hr_reviewer"
  const isReviewer = account?.role === "hr_reviewer"
  const [view, setView] = useState<View>("vault")
  const [documents, setDocuments] = useState<GovernanceDocument[]>([])
  const [selectedId, setSelectedId] = useState("")
  const [comparison, setComparison] = useState<DocumentComparison | null>(null)
  const [query, setQuery] = useState("")
  const [typeFilter, setTypeFilter] = useState("all")
  const [statusFilter, setStatusFilter] = useState("all")
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState("")
  const [detailsOpen, setDetailsOpen] = useState(false)
  const [uploadOpen, setUploadOpen] = useState(false)
  const [approvalOpen, setApprovalOpen] = useState(false)
  const [decisions, setDecisions] = useState<Record<string, ReviewDecision>>({})
  const [comments, setComments] = useState<Record<string, string>>({})

  useEffect(() => {
    if (!hasHrAccess) return
    let active = true
    documentService.listDocuments()
      .then(async (items) => {
        if (!active) return
        setDocuments(items)
        const pending = items.find((item) => item.status === "pending_review")
        const first = pending ?? items[0]
        if (!first) return
        setSelectedId(first.id)
        if (pending && isReviewer) {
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
    return () => { active = false }
  }, [hasHrAccess, isReviewer])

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
  const allRequiredReviewed = requiredChanges.length > 0 && reviewedRequired === requiredChanges.length

  if (!hasHrAccess) return <AccessDenied />
  if (loading) return <div className="grid min-h-[620px] place-items-center"><div className="text-center"><LoaderCircle className="mx-auto size-7 animate-spin text-violet-600" /><p className="mt-3 text-xs font-semibold text-slate-600">Loading governed documents…</p></div></div>

  const openDocument = (document: GovernanceDocument) => { setSelectedId(document.id); setDetailsOpen(true) }
  const chooseForReview = async (document: GovernanceDocument) => {
    if (!isReviewer) return
    setSelectedId(document.id)
    const result = await documentService.compareVersions(document.id)
    setComparison(result)
    setDecisions(savedDecisions(result))
    setComments(savedComments(result))
    setView("review")
  }
  const persistDecision = async (id: string, decision: Exclude<ReviewDecision, null>) => {
    if (!comparison || comparison.assignedReviewer !== account.email || comparison.uploadedBy === account.email) {
      setError("Claim this review before recording decisions. Uploaders cannot review their own document version.")
      return
    }
    try {
      await documentService.decideChange(id, decision, comments[id])
      setDecisions((current) => ({ ...current, [id]: decision }))
      toast.success(`Change ${decision}`, { description: "The HR decision was saved to the audit trail." })
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Unable to save reviewer decision") }
  }
  const refreshDocuments = async () => {
    const items = await documentService.listDocuments()
    setDocuments(items)
    if (selectedId && isReviewer) {
      const result = await documentService.compareVersions(selectedId)
      setComparison(result)
    }
  }
  const claimReview = async () => {
    if (!comparison) return
    try {
      const assignment = await documentService.claimReview(comparison.proposedVersionId)
      setComparison({ ...comparison, assignedReviewer: assignment.assignedReviewer })
      setError("")
      toast.success("Review claimed", { description: "This version is now assigned to you and ready for an auditable decision." })
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Unable to claim this review") }
  }
  const canReview = Boolean(isReviewer && comparison && comparison.assignedReviewer === account.email && comparison.uploadedBy !== account.email)

  return <div className="mx-auto max-w-[1650px]">
    <header className="border border-slate-800 bg-[#07101f] px-6 py-6 text-white sm:px-7">
      <div className="flex flex-col justify-between gap-5 lg:flex-row lg:items-end">
        <div><div className="flex items-center gap-2 font-mono text-[9px] font-bold uppercase tracking-[0.2em] text-cyan-300"><ShieldCheck className="size-3.5" />HR document governance</div><h1 className="mt-3 text-3xl font-bold tracking-[-0.04em]">Document vault & amendment review</h1><p className="mt-2 max-w-3xl text-sm leading-6 text-slate-400">Control effective HR knowledge, compare proposed versions, and review every amendment before it can enter the retrieval pipeline.</p></div>
        <Button onClick={() => setUploadOpen(true)} className="bg-[#3478f6] text-white hover:bg-blue-600"><UploadCloud />Upload document</Button>
      </div>
      <div className="mt-6 flex flex-wrap items-center gap-x-5 gap-y-2 border-t border-white/10 pt-4 font-mono text-[8px] uppercase tracking-wider text-slate-400"><span className="flex items-center gap-2 text-emerald-400"><span className="size-1.5 rounded-full bg-emerald-400" />SQLite vault connected</span><span>Default-deny access</span><span>Immutable version history</span><span className="text-cyan-300">Approved content → ChromaDB</span></div>
    </header>

    <nav className="mt-5 flex overflow-x-auto border border-slate-200 bg-white p-1" aria-label="Document governance sections">
      {([[
        "vault", "Document vault", FileArchive,
      ], ...(isReviewer ? [["review", "Review changes", FileCheck2] as const] : []), ["history", "Version history", History]] as const).map(([id, label, Icon]) => <button key={id} onClick={() => setView(id)} className={cn("flex min-w-max items-center gap-2 border-b-2 border-transparent px-5 py-3 text-xs font-semibold text-slate-500 transition hover:bg-slate-50 hover:text-slate-900", view === id && "border-violet-600 bg-violet-50 text-violet-800")}><Icon className="size-4" />{label}</button>)}
    </nav>

    {error && <div role="alert" className="mt-5 border-l-2 border-red-500 bg-red-50 px-4 py-3 text-xs text-red-700">{error}</div>}
    {view === "vault" && <VaultView documents={filteredDocuments} stats={stats} query={query} setQuery={setQuery} typeFilter={typeFilter} setTypeFilter={setTypeFilter} statusFilter={statusFilter} setStatusFilter={setStatusFilter} onOpen={openDocument} onReview={isReviewer ? chooseForReview : undefined} onUpload={() => setUploadOpen(true)} />}
    {view === "review" && isReviewer && <ReviewView comparison={comparison} currentEmail={account.email} canReview={canReview} onClaim={() => void claimReview()} decisions={decisions} comments={comments} setDecision={(id, decision) => { if (decision) void persistDecision(id, decision) }} setComment={(id, comment) => setComments((current) => ({ ...current, [id]: comment }))} reviewed={reviewedRequired} required={requiredChanges.length} allReviewed={allRequiredReviewed} onPrepareApproval={() => setApprovalOpen(true)} />}
    {view === "history" && <HistoryView documents={documents} selected={selected} setSelectedId={setSelectedId} />}

    {uploadOpen && <UploadOverlay documents={documents} onClose={() => setUploadOpen(false)} onUploaded={() => void refreshDocuments()} />}
    {detailsOpen && selected && <DetailsOverlay document={selected} onClose={() => setDetailsOpen(false)} onReview={isReviewer ? () => { setDetailsOpen(false); void chooseForReview(selected) } : undefined} />}
    {approvalOpen && comparison && <ApprovalOverlay versionId={comparison.proposedVersionId} allReviewed={allRequiredReviewed} accepted={Object.values(decisions).filter((value) => value === "accepted").length} rejected={Object.values(decisions).filter((value) => value === "rejected").length} onClose={() => setApprovalOpen(false)} onApproved={() => { setApprovalOpen(false); setView("vault"); void refreshDocuments() }} />}
  </div>
}

function VaultView({ documents, stats, query, setQuery, typeFilter, setTypeFilter, statusFilter, setStatusFilter, onOpen, onReview, onUpload }: {
  documents: GovernanceDocument[]; stats: { total: number; active: number; pending: number; superseded: number }; query: string; setQuery: (value: string) => void; typeFilter: string; setTypeFilter: (value: string) => void; statusFilter: string; setStatusFilter: (value: string) => void; onOpen: (document: GovernanceDocument) => void; onReview?: (document: GovernanceDocument) => void; onUpload: () => void
}) {
  const cards = [["Total documents", stats.total, FileText, "blue"], ["Active documents", stats.active, CheckCircle2, "emerald"], ["Pending reviews", stats.pending, FileClock, "violet"], ["Superseded", stats.superseded, History, "slate"]] as const
  return <div className="mt-5 space-y-5">
    <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">{cards.map(([label, value, Icon, tone]) => <div key={label} className={cn("border bg-white p-4", tone === "blue" && "border-l-2 border-blue-500", tone === "emerald" && "border-l-2 border-emerald-500", tone === "violet" && "border-l-2 border-violet-500", tone === "slate" && "border-l-2 border-slate-400")}><div className="flex items-center justify-between"><div><p className="font-mono text-[8px] font-bold uppercase tracking-[0.14em] text-slate-400">{label}</p><p className="mt-2 text-2xl font-bold text-slate-950">{value}</p></div><span className="grid size-10 place-items-center bg-slate-50 text-slate-600"><Icon className="size-4" /></span></div></div>)}</section>
    <section className="border border-slate-200 bg-white"><header className="flex flex-col gap-4 border-b border-slate-200 p-4 xl:flex-row xl:items-center xl:justify-between"><div><h2 className="text-sm font-bold text-slate-950">Governed HR documents</h2><p className="mt-1 text-[10px] text-slate-500">Live metadata from the authenticated SQLite document vault</p></div><div className="flex flex-col gap-2 sm:flex-row"><label className="relative"><Search className="absolute left-3 top-1/2 size-3.5 -translate-y-1/2 text-slate-400" /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search documents" className="h-10 w-full border border-slate-200 bg-slate-50 pl-9 pr-3 text-xs outline-none focus:border-blue-500 sm:w-64" /></label><Select value={typeFilter} onChange={setTypeFilter} label="Document type" options={["all", "Policy", "Procedure", "Handbook", "Standard"]} /><Select value={statusFilter} onChange={setStatusFilter} label="Status" options={["all", "active", "pending_review", "superseded"]} /></div></header>
      <div className="overflow-x-auto"><table className="w-full min-w-[900px] text-left"><thead className="bg-slate-50 font-mono text-[8px] uppercase tracking-wider text-slate-500"><tr><th className="px-5 py-3">Document</th><th className="px-4 py-3">Category</th><th className="px-4 py-3">Owner</th><th className="px-4 py-3">Version</th><th className="px-4 py-3">Last updated</th><th className="px-4 py-3">Status</th><th className="px-5 py-3 text-right">Actions</th></tr></thead><tbody className="divide-y divide-slate-100">{documents.map((document) => <tr key={document.id} className="transition hover:bg-slate-50/80"><td className="px-5 py-4"><button onClick={() => onOpen(document)} className="text-left"><span className="block text-xs font-semibold text-slate-900 hover:text-blue-700">{document.title}</span><span className="mt-1 block font-mono text-[8px] text-slate-400">{document.id} · {document.access}</span></button></td><td className="px-4 py-4 text-[10px] text-slate-600">{document.type}</td><td className="px-4 py-4 text-[10px] text-slate-600">{document.owner}</td><td className="px-4 py-4 font-mono text-[10px] font-semibold text-slate-700">{document.currentVersion}</td><td className="px-4 py-4 text-[10px] text-slate-600">{formatDate(document.updatedAt)}</td><td className="px-4 py-4"><StatusBadge status={document.status} /></td><td className="px-5 py-4"><div className="flex justify-end gap-2"><Button size="sm" variant="outline" onClick={() => onOpen(document)}><Eye />Details</Button>{document.status === "pending_review" && onReview && <Button size="sm" onClick={() => onReview(document)} className="bg-violet-600 text-white hover:bg-violet-700"><FileCheck2 />Review</Button>}</div></td></tr>)}</tbody></table></div>
      {!documents.length && <div className="px-6 py-16 text-center"><FileSearch className="mx-auto size-8 text-slate-300" /><p className="mt-3 text-sm font-semibold text-slate-700">No documents match these filters</p><button onClick={onUpload} className="mt-3 text-xs font-semibold text-blue-700">Upload a new document</button></div>}
    </section>
  </div>
}

function ReviewView({ comparison, currentEmail, canReview, onClaim, decisions, comments, setDecision, setComment, reviewed, required, allReviewed, onPrepareApproval }: { comparison: DocumentComparison | null; currentEmail: string; canReview: boolean; onClaim: () => void; decisions: Record<string, ReviewDecision>; comments: Record<string, string>; setDecision: (id: string, decision: ReviewDecision) => void; setComment: (id: string, comment: string) => void; reviewed: number; required: number; allReviewed: boolean; onPrepareApproval: () => void }) {
  if (!comparison) return <section className="mt-5 border border-slate-200 bg-white px-6 py-20 text-center"><FileCheck2 className="mx-auto size-9 text-slate-300" /><h2 className="mt-3 text-sm font-bold">No proposed amendment selected</h2><p className="mt-1 text-xs text-slate-500">Choose a pending document from the vault to start comparison.</p></section>
  const counts = comparison.changes.reduce<Record<string, number>>((result, change) => ({ ...result, [change.type]: (result[change.type] ?? 0) + 1 }), {})
  return <div className="mt-5 grid gap-5 2xl:grid-cols-[minmax(0,1fr)_360px]">
    {!canReview && <div className="2xl:col-span-2"><ReviewAssignment comparison={comparison} currentEmail={currentEmail} onClaim={onClaim} /></div>}
    <div className="space-y-5"><section className="border border-slate-200 bg-white"><header className="border-b border-slate-200 p-5"><div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-center"><div><p className="font-mono text-[8px] font-bold uppercase tracking-wider text-violet-700">Document comparison</p><h2 className="mt-2 text-lg font-bold text-slate-950">Current policy vs proposed amendment</h2></div><div className="flex items-center gap-3"><VersionChip label="Current approved" version={comparison.currentVersion} date={comparison.currentEffectiveDate} tone="slate" /><ArrowRight className="size-4 text-slate-300" /><VersionChip label="Proposed" version={comparison.proposedVersion} date={comparison.proposedEffectiveDate} tone="violet" /></div></div></header>
      <div className="grid divide-y divide-slate-200 sm:grid-cols-4 sm:divide-x sm:divide-y-0">{(["added", "modified", "removed", "unchanged"] as const).map((type) => <div key={type} className="p-4"><p className="font-mono text-[8px] uppercase text-slate-400">{type}</p><p className={cn("mt-1 text-xl font-bold", type === "added" && "text-emerald-700", type === "modified" && "text-amber-700", type === "removed" && "text-red-700", type === "unchanged" && "text-slate-700")}>{counts[type] ?? 0}</p></div>)}</div>
      {comparison.qualityWarnings.map((warning) => <div key={warning} className="flex gap-3 border-t border-amber-200 bg-amber-50 px-5 py-4 text-[10px] leading-5 text-amber-900"><AlertTriangle className="mt-0.5 size-4 shrink-0" /><span><strong>Partial amendment safeguard:</strong> {warning}</span></div>)}</section>
      <section className="space-y-3">{comparison.changes.map((change, index) => <article key={change.id} className={cn("border bg-white transition", decisions[change.id] === "accepted" && "border-emerald-300 shadow-[inset_3px_0_0_#16a34a]", decisions[change.id] === "rejected" && "border-red-300 shadow-[inset_3px_0_0_#dc2626]", !decisions[change.id] && "border-slate-200")}><header className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 p-4"><div className="flex gap-3"><span className="grid size-7 place-items-center bg-slate-100 font-mono text-[9px] font-bold text-slate-500">{String(index + 1).padStart(2, "0")}</span><div><div className="flex flex-wrap items-center gap-2"><h3 className="text-xs font-bold text-slate-900">{change.section}</h3><span className={cn("border px-2 py-0.5 font-mono text-[7px] font-bold uppercase", changeStyle[change.type])}>{change.type}</span>{change.required && <span className="font-mono text-[7px] font-bold uppercase text-violet-700">Review required</span>}</div><p className="mt-1 text-[10px] text-slate-500">{change.summary}</p></div></div><span className="font-mono text-[8px] text-slate-400">{change.id}</span></header><div className="grid lg:grid-cols-2"><ContentPanel label="Current approved content" content={change.oldContent} tone={change.type === "removed" ? "red" : "slate"} /><ContentPanel label="Proposed content" content={change.proposedContent} tone={change.type === "added" ? "green" : change.type === "modified" ? "amber" : "slate"} /></div>{change.required && <footer className="grid gap-3 border-t border-slate-100 bg-slate-50 p-4 lg:grid-cols-[1fr_auto]"><Textarea value={comments[change.id] ?? ""} onChange={(event) => setComment(change.id, event.target.value)} placeholder="Add reviewer comment for the audit record…" className="min-h-16 bg-white text-xs" /><div className="flex items-end gap-2"><Button size="sm" variant="outline" onClick={() => setDecision(change.id, "rejected")} className={cn("border-red-200 text-red-700 hover:bg-red-50", decisions[change.id] === "rejected" && "bg-red-600 text-white hover:bg-red-700")}><X />Reject</Button><Button size="sm" onClick={() => setDecision(change.id, "accepted")} className={cn("bg-emerald-600 text-white hover:bg-emerald-700", decisions[change.id] === "accepted" && "ring-2 ring-emerald-200")}><Check />Accept</Button></div></footer>}</article>)}</section></div>
    <aside className="space-y-4 2xl:sticky 2xl:top-24 2xl:self-start"><section className="border border-slate-200 bg-white p-5"><div className="flex items-center justify-between"><div><p className="font-mono text-[8px] font-bold uppercase tracking-wider text-slate-400">Review progress</p><p className="mt-2 text-2xl font-bold text-slate-950">{reviewed} / {required}</p></div><span className="grid size-10 place-items-center bg-violet-50 text-violet-700"><FileCheck2 className="size-5" /></span></div><Progress value={required ? (reviewed / required) * 100 : 0} className="mt-4" /><p className="mt-3 text-[10px] leading-5 text-slate-500">Every required change must receive a reviewer decision before approval can be prepared.</p></section>
      <section className="border border-slate-200 bg-white p-5"><div className="flex items-center gap-2"><Eye className="size-4 text-blue-600" /><h3 className="text-sm font-bold">Effective document preview</h3></div><div className="mt-4 space-y-3 border border-slate-200 bg-slate-50 p-4">{comparison.changes.filter((change) => decisions[change.id] !== "rejected" && change.proposedContent).map((change) => <div key={change.id}><p className="text-[9px] font-bold text-slate-800">{change.section}</p><p className="mt-1 line-clamp-3 text-[9px] leading-4 text-slate-500">{change.proposedContent}</p></div>)}</div><p className="mt-3 flex gap-2 text-[9px] leading-4 text-slate-500"><Info className="mt-0.5 size-3 shrink-0 text-blue-600" />This preview merges accepted changes with preserved sections. It is not an activated version.</p></section>
      <Button disabled={!allReviewed || !canReview} onClick={onPrepareApproval} className="h-11 w-full bg-violet-600 text-white hover:bg-violet-700"><ShieldCheck />Prepare amendment approval</Button>{(!allReviewed || !canReview) && <p className="text-center text-[9px] text-amber-700">{!canReview ? "Claim this review before making or approving decisions." : `Review all ${required} required changes to continue.`}</p>}
    </aside>
  </div>
}

function ReviewAssignment({ comparison, currentEmail, onClaim }: { comparison: DocumentComparison; currentEmail: string; onClaim: () => void }) {
  const isUploader = comparison.uploadedBy === currentEmail
  const assignedElsewhere = Boolean(comparison.assignedReviewer && comparison.assignedReviewer !== currentEmail)
  return <section className={cn("flex flex-col justify-between gap-4 border p-4 sm:flex-row sm:items-center", isUploader || assignedElsewhere ? "border-amber-200 bg-amber-50" : "border-violet-200 bg-violet-50")}><div><p className="font-mono text-[8px] font-bold uppercase tracking-wider text-slate-500">Reviewer assignment</p><p className="mt-1 text-xs font-semibold text-slate-900">{isUploader ? "Separation of duties applies" : assignedElsewhere ? `Assigned to ${comparison.assignedReviewer}` : "This version is unassigned"}</p><p className="mt-1 text-[10px] text-slate-600">{isUploader ? "You uploaded this version, so another HR reviewer must claim and decide it." : assignedElsewhere ? "Only the assigned reviewer can record decisions or activate this version." : "Claiming prevents another reviewer from editing the same review concurrently."}</p></div>{!isUploader && !assignedElsewhere && <Button onClick={onClaim} className="bg-violet-600 text-white hover:bg-violet-700"><UserRound />Claim review</Button>}</section>
}

function HistoryView({ documents, selected, setSelectedId }: { documents: GovernanceDocument[]; selected?: GovernanceDocument; setSelectedId: (id: string) => void }) {
  return <div className="mt-5 grid gap-5 xl:grid-cols-[330px_minmax(0,1fr)]"><section className="border border-slate-200 bg-white p-4"><p className="font-mono text-[8px] font-bold uppercase tracking-wider text-slate-400">Select document</p><div className="mt-3 space-y-1">{documents.map((document) => <button key={document.id} onClick={() => setSelectedId(document.id)} className={cn("w-full border-l-2 border-transparent p-3 text-left transition hover:bg-slate-50", selected?.id === document.id && "border-violet-600 bg-violet-50")}><span className="block text-[11px] font-semibold text-slate-800">{document.title}</span><span className="mt-1 block font-mono text-[8px] text-slate-400">{document.id} · {document.versions.length} versions</span></button>)}</div></section><section className="border border-slate-200 bg-white p-6"><div className="flex items-start justify-between gap-4"><div><p className="font-mono text-[8px] font-bold uppercase tracking-wider text-violet-700">Immutable version timeline</p><h2 className="mt-2 text-xl font-bold text-slate-950">{selected?.title}</h2></div><History className="size-5 text-slate-400" /></div><div className="relative mt-7 space-y-0 before:absolute before:bottom-5 before:left-[17px] before:top-5 before:w-px before:bg-slate-200">{selected?.versions.map((version) => <div key={version.id} className="relative flex gap-5 pb-7 last:pb-0"><span className={cn("z-10 mt-1 grid size-9 shrink-0 place-items-center border bg-white", version.status === "effective" ? "border-emerald-300 text-emerald-700" : version.status === "proposed" ? "border-violet-300 text-violet-700" : "border-slate-200 text-slate-400")}><FileText className="size-4" /></span><div className="flex-1 border border-slate-200 p-4"><div className="flex flex-wrap items-start justify-between gap-2"><div><div className="flex items-center gap-2"><span className="text-sm font-bold text-slate-900">{version.version}</span><span className={cn("border px-2 py-0.5 font-mono text-[7px] font-bold uppercase", version.status === "effective" ? "border-emerald-200 bg-emerald-50 text-emerald-700" : version.status === "proposed" ? "border-violet-200 bg-violet-50 text-violet-700" : "border-slate-200 bg-slate-50 text-slate-500")}>{version.status}</span></div><p className="mt-2 text-[10px] text-slate-500">Uploaded {formatDate(version.uploadedAt)} · effective {formatDate(version.effectiveDate)}</p></div><Button size="sm" variant="outline" onClick={() => toast.info("Historical comparison is read-only in demonstration mode.")}><FileSearch />Compare</Button></div><div className="mt-3 flex flex-wrap gap-4 border-t border-slate-100 pt-3 font-mono text-[8px] text-slate-400"><span>Quality {version.extractionQuality}%</span><span>{version.reviewer ? `Reviewed by ${version.reviewer}` : "Awaiting reviewer"}</span></div></div></div>)}</div></section></div>
}

function UploadOverlay({ documents, onClose, onUploaded }: { documents: GovernanceDocument[]; onClose: () => void; onUploaded: () => void }) {
  const [file, setFile] = useState<File | null>(null)
  const [title, setTitle] = useState("")
  const [type, setType] = useState<DocumentType>("Policy")
  const [kind, setKind] = useState<"original" | "amendment">("original")
  const [parentId, setParentId] = useState("")
  const [effectiveDate, setEffectiveDate] = useState("")
  const [access, setAccess] = useState<AccessLevel>("All employees")
  const [progress, setProgress] = useState(0)
  const [processing, setProcessing] = useState(false)
  const [dragging, setDragging] = useState(false)
  const [formError, setFormError] = useState("")
  const stages = ["Uploading", "Text extraction", "Quality assessment", "Version comparison", "Ready for review"]
  const activeStage = Math.min(4, Math.floor(progress / 21))
  const eligibleParents = documents.filter((document) => document.status === "active")
  const chooseFile = (candidate?: File) => { if (!candidate) return; const allowed = ["pdf", "docx", "txt", "png", "jpg", "jpeg"]; const extension = candidate.name.split(".").pop()?.toLowerCase(); if (!extension || !allowed.includes(extension)) { setFormError("Select a PDF, DOCX, TXT, PNG, or JPG file."); return }; setFile(candidate); setFormError(""); if (!title) setTitle(candidate.name.replace(/\.[^.]+$/, "")) }
  const submit = async () => {
    if (kind === "amendment" && eligibleParents.length === 0) { setFormError("Upload and approve an original document before creating an amendment."); return }
    if (kind === "amendment" && !parentId) { setFormError("Select the effective parent document for this amendment."); return }
    if (!file || !title.trim() || !effectiveDate) { setFormError("Complete the file, document title, and effective date fields."); return }
    setProcessing(true); setFormError("")
    try {
      const input: DocumentUploadInput = { file, title: title.trim(), type, uploadKind: kind, parentDocumentId: parentId || undefined, effectiveDate, access }
      const result = await documentService.upload(input, setProgress)
      toast.success("Document saved for HR review", { description: `${result.version} is persisted in SQLite. It will enter ChromaDB only after approval.` })
      onUploaded()
      onClose()
    } catch (caught) { setFormError(caught instanceof Error ? caught.message : "Upload processing failed") }
    finally { setProcessing(false) }
  }
  return <Overlay title="Upload governed document" subtitle="Prepare an original policy or amendment for extraction and human review." onClose={processing ? undefined : onClose} wide><div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_310px]"><div className="space-y-4"><div onDragOver={(event) => { event.preventDefault(); setDragging(true) }} onDragLeave={() => setDragging(false)} onDrop={(event) => { event.preventDefault(); setDragging(false); chooseFile(event.dataTransfer.files[0]) }} className={cn("border-2 border-dashed p-8 text-center transition", dragging ? "border-blue-500 bg-blue-50" : "border-slate-300 bg-slate-50")}><UploadCloud className="mx-auto size-8 text-blue-600" /><p className="mt-3 text-sm font-bold text-slate-800">Drop a document here</p><p className="mt-1 text-[10px] text-slate-500">PDF, DOCX, TXT, PNG, or JPG</p><label className="mt-4 inline-flex h-9 cursor-pointer items-center border border-slate-300 bg-white px-4 text-xs font-semibold text-slate-700 hover:border-blue-400"><input type="file" accept=".pdf,.docx,.txt,.png,.jpg,.jpeg" className="sr-only" onChange={(event) => chooseFile(event.target.files?.[0])} />Browse files</label>{file && <p className="mt-3 font-mono text-[9px] text-emerald-700">{file.name} · {(file.size / 1024).toFixed(1)} KB</p>}</div><div className="grid gap-4 sm:grid-cols-2"><Field label="Document title"><input value={title} onChange={(event) => setTitle(event.target.value)} className="form-control" /></Field><Field label="Category"><select value={type} onChange={(event) => setType(event.target.value as DocumentType)} className="form-control"><option>Policy</option><option>Procedure</option><option>Handbook</option><option>Standard</option></select></Field><Field label="Upload type"><select value={kind} onChange={(event) => { const next = event.target.value as "original" | "amendment"; setKind(next); if (next === "original") setParentId(""); setFormError("") }} className="form-control"><option value="original">Original document</option><option value="amendment" disabled={eligibleParents.length === 0}>Amendment{eligibleParents.length === 0 ? " (requires an active document)" : ""}</option></select></Field><Field label="Effective date"><input type="date" value={effectiveDate} onChange={(event) => setEffectiveDate(event.target.value)} className="form-control" /></Field>{kind === "amendment" && <Field label="Parent document"><select value={parentId} onChange={(event) => setParentId(event.target.value)} className="form-control"><option value="">Select effective parent</option>{eligibleParents.map((document) => <option key={document.id} value={document.id}>{document.title} ({document.currentVersion})</option>)}</select></Field>}<Field label="Access permission"><select value={access} onChange={(event) => setAccess(event.target.value as AccessLevel)} className="form-control"><option>All employees</option><option>Managers and HR</option><option>HR only</option></select></Field></div>{eligibleParents.length === 0 && <p className="flex items-start gap-2 border border-blue-200 bg-blue-50 px-3 py-2 text-[10px] leading-5 text-blue-800"><Info className="mt-0.5 size-3.5 shrink-0" />This vault has no active parent document yet. Upload an original document, complete HR review, and activate it before uploading an amendment.</p>}{formError && <p role="alert" className="border-l-2 border-red-500 bg-red-50 px-3 py-2 text-[10px] text-red-700">{formError}</p>}</div><aside className="border border-slate-200 bg-slate-50 p-5"><p className="font-mono text-[8px] font-bold uppercase tracking-wider text-slate-500">Processing pipeline</p><div className="mt-5 space-y-4">{stages.map((stage, index) => <div key={stage} className="flex items-center gap-3"><span className={cn("grid size-7 place-items-center border text-[9px] font-bold", progress === 100 || index < activeStage ? "border-emerald-300 bg-emerald-50 text-emerald-700" : index === activeStage && progress ? "border-blue-300 bg-blue-50 text-blue-700" : "border-slate-200 bg-white text-slate-400")}>{progress === 100 || index < activeStage ? <Check className="size-3" /> : index + 1}</span><span className="text-[10px] font-semibold text-slate-700">{stage}</span></div>)}</div>{processing && <div className="mt-6"><Progress value={progress} /><p className="mt-2 text-right font-mono text-[8px] text-slate-500">{progress}%</p></div>}<div className="mt-6 border-t border-slate-200 pt-4 text-[9px] leading-5 text-slate-500"><LockKeyhole className="mb-2 size-4 text-violet-600" />Uploaded content remains pending and cannot enter employee retrieval until backend-confirmed approval.</div></aside></div><div className="mt-6 flex justify-end gap-2"><Button variant="outline" onClick={onClose} disabled={processing}>Cancel</Button><Button onClick={() => void submit()} disabled={processing} className="bg-blue-600 text-white hover:bg-blue-700">{processing ? <LoaderCircle className="animate-spin" /> : <UploadCloud />}Process document</Button></div></Overlay>
}

function DetailsOverlay({ document, onClose, onReview }: { document: GovernanceDocument; onClose: () => void; onReview?: () => void }) {
  return <Overlay title={document.title} subtitle={`${document.id} · governed HR knowledge`} onClose={onClose}><div className="grid gap-4 sm:grid-cols-2"><Detail label="Owner" value={document.owner} icon={UserRound} /><Detail label="Access permission" value={document.access} icon={LockKeyhole} /><Detail label="Effective version" value={document.currentVersion} icon={FileText} /><Detail label="Extraction quality" value={`${document.extractionQuality}%`} icon={FileSearch} /><Detail label="Last updated" value={formatDate(document.updatedAt)} icon={CalendarDays} /><Detail label="Review status" value={readable(document.status)} icon={ShieldCheck} /></div><div className="mt-5 border border-slate-200 bg-slate-50 p-4"><p className="font-mono text-[8px] font-bold uppercase text-slate-400">Document purpose</p><p className="mt-2 text-xs leading-6 text-slate-700">{document.description}</p></div><div className="mt-5"><p className="font-mono text-[8px] font-bold uppercase text-slate-400">Recent audit activity</p><div className="mt-3 space-y-2">{document.versions.slice(0, 3).map((version) => <div key={version.id} className="flex items-center gap-3 border border-slate-200 p-3"><Clock3 className="size-4 text-slate-400" /><div className="flex-1"><p className="text-[10px] font-semibold text-slate-800">{version.version} · {readable(version.status)}</p><p className="mt-1 text-[8px] text-slate-400">Uploaded {formatDate(version.uploadedAt)} · {version.reviewer ?? "review pending"}</p></div></div>)}</div></div><div className="mt-6 flex flex-wrap justify-end gap-2"><Button variant="outline" onClick={() => toast.info("Download requires the document backend endpoint.")}><Download />Download</Button>{document.status === "pending_review" && <Button onClick={onReview} className="bg-violet-600 text-white hover:bg-violet-700"><FileCheck2 />Review amendment</Button>}</div></Overlay>
}

function ApprovalOverlay({ versionId, allReviewed, accepted, rejected, onClose, onApproved }: { versionId: string; allReviewed: boolean; accepted: number; rejected: number; onClose: () => void; onApproved: () => void }) {
  const [saving, setSaving] = useState(false)
  const [notes, setNotes] = useState("")
  const approve = async () => {
    setSaving(true)
    try {
      const result = await documentService.approveVersion(versionId, notes)
      toast.success("New document version activated", { description: `${result.indexedChunkCount} approved chunks were indexed in ChromaDB.` })
      onApproved()
    } catch (caught) { toast.error("Activation was not completed", { description: caught instanceof Error ? caught.message : "The backend rejected the approval." }) }
    finally { setSaving(false) }
  }
  return <Overlay title="Confirm amendment activation" subtitle="Review the decision summary before creating a new effective version." onClose={saving ? undefined : onClose}><div className="grid grid-cols-2 gap-3"><div className="border border-emerald-200 bg-emerald-50 p-4"><p className="font-mono text-[8px] uppercase text-emerald-700">Accepted</p><p className="mt-1 text-xl font-bold text-emerald-800">{accepted}</p></div><div className="border border-red-200 bg-red-50 p-4"><p className="font-mono text-[8px] uppercase text-red-700">Rejected</p><p className="mt-1 text-xl font-bold text-red-800">{rejected}</p></div></div><label className="mt-4 block"><span className="mb-2 block text-[9px] font-bold uppercase tracking-wider text-slate-500">Activation notes</span><Textarea value={notes} onChange={(event) => setNotes(event.target.value)} placeholder="Explain why this version is ready to become effective…" className="min-h-20" /></label><div className="mt-4 flex gap-3 border border-blue-200 bg-blue-50 p-4 text-[10px] leading-5 text-blue-900"><Info className="mt-0.5 size-4 shrink-0" /><p>The backend will atomically mark the version effective, supersede the previous version, record the HR reviewer, and index only approved content in ChromaDB.</p></div>{rejected > 0 && <div className="mt-3 flex gap-3 border border-red-200 bg-red-50 p-3 text-[10px] text-red-800"><AlertTriangle className="size-4 shrink-0" />Rejected changes require a revised upload before activation.</div>}<div className="mt-6 flex justify-end gap-2"><Button variant="outline" onClick={onClose} disabled={saving}>Return to review</Button><Button onClick={() => void approve()} disabled={!allReviewed || rejected > 0 || saving} className="bg-violet-600 text-white"><ShieldCheck />{saving ? "Indexing approved version…" : "Approve & activate"}</Button></div></Overlay>
}

function AccessDenied() { return <div className="grid min-h-[620px] place-items-center border border-slate-200 bg-white p-8 text-center"><div><span className="mx-auto grid size-14 place-items-center bg-red-50 text-red-600"><LockKeyhole className="size-6" /></span><h1 className="mt-4 text-xl font-bold text-slate-950">HR access required</h1><p className="mx-auto mt-2 max-w-md text-xs leading-6 text-slate-500">Document governance is restricted to authenticated HR reviewers. No document metadata was requested from the backend.</p></div></div> }
function Overlay({ title, subtitle, onClose, wide, children }: { title: string; subtitle: string; onClose?: () => void; wide?: boolean; children: React.ReactNode }) { return <div className="fixed inset-0 z-50 grid place-items-center bg-[#020817]/70 p-4 backdrop-blur-md" role="dialog" aria-modal="true" aria-label={title}><section className={cn("max-h-[94vh] w-full overflow-y-auto border border-slate-200 bg-white shadow-[0_30px_100px_rgba(2,8,23,0.35)]", wide ? "governance-upload-modal max-w-6xl" : "max-w-2xl")}><header className="sticky top-0 z-20 flex items-start justify-between gap-4 border-b border-slate-200 bg-white/95 px-6 py-5 backdrop-blur"><div className="flex items-start gap-4"><span className="mt-0.5 hidden size-10 place-items-center bg-blue-600 text-white shadow-[0_8px_24px_rgba(37,99,235,0.25)] sm:grid"><UploadCloud className="size-5" /></span><div><p className="font-mono text-[8px] font-bold uppercase tracking-[0.18em] text-blue-600">Secure document intake</p><h2 className="mt-1 text-lg font-bold text-slate-950">{title}</h2><p className="mt-1 text-[10px] text-slate-500">{subtitle}</p></div></div>{onClose && <Button size="icon-sm" variant="ghost" onClick={onClose} aria-label="Close dialog" className="hover:bg-red-50 hover:text-red-600"><X /></Button>}</header><div className={cn("p-6", wide && "bg-[#f8fafc]")}>{children}</div></section></div> }
function Select({ value, onChange, label, options }: { value: string; onChange: (value: string) => void; label: string; options: string[] }) { return <label className="relative"><Filter className="absolute left-3 top-1/2 size-3 -translate-y-1/2 text-slate-400" /><span className="sr-only">{label}</span><select value={value} onChange={(event) => onChange(event.target.value)} className="h-10 w-full appearance-none border border-slate-200 bg-white pl-8 pr-8 text-[10px] text-slate-600 outline-none focus:border-blue-500 sm:w-40">{options.map((option) => <option key={option} value={option}>{option === "all" ? `All ${label.toLowerCase()}s` : readable(option)}</option>)}</select></label> }
function StatusBadge({ status }: { status: DocumentStatus }) { return <span className={cn("inline-flex border px-2 py-1 font-mono text-[7px] font-bold uppercase", statusStyle[status])}>{readable(status)}</span> }
function VersionChip({ label, version, date, tone }: { label: string; version: string; date: string; tone: "slate" | "violet" }) { return <div className={cn("border px-3 py-2", tone === "violet" ? "border-violet-200 bg-violet-50" : "border-slate-200 bg-slate-50")}><p className="font-mono text-[7px] uppercase text-slate-400">{label}</p><p className="mt-1 text-[10px] font-bold text-slate-800">{version} · {formatDate(date)}</p></div> }
function ContentPanel({ label, content, tone }: { label: string; content: string | null; tone: "slate" | "red" | "green" | "amber" }) { return <div className={cn("min-h-32 p-4 lg:first:border-r lg:first:border-slate-100", tone === "red" && "bg-red-50/70", tone === "green" && "bg-emerald-50/70", tone === "amber" && "bg-amber-50/60")}><p className="font-mono text-[8px] font-bold uppercase text-slate-400">{label}</p><p className={cn("mt-3 whitespace-pre-wrap text-[11px] leading-6", !content && "italic text-slate-400", tone === "red" && "text-red-900 line-through decoration-red-400", tone === "green" && "text-emerald-900", tone === "amber" && "text-amber-950", tone === "slate" && "text-slate-700")}>{content ?? "No corresponding content"}</p></div> }
function Field({ label, children }: { label: string; children: React.ReactNode }) { return <label className="block"><span className="mb-2 block text-[9px] font-bold uppercase tracking-wider text-slate-500">{label}</span>{children}</label> }
function Detail({ label, value, icon: Icon }: { label: string; value: string; icon: typeof FileText }) { return <div className="flex gap-3 border border-slate-200 p-4"><span className="grid size-9 shrink-0 place-items-center bg-slate-50 text-blue-600"><Icon className="size-4" /></span><div><p className="font-mono text-[8px] uppercase text-slate-400">{label}</p><p className="mt-1 text-[11px] font-semibold text-slate-800">{value}</p></div></div> }
