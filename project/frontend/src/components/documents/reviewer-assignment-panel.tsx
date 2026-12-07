"use client"

import { useEffect, useMemo, useState } from "react"
import {
  CheckCircle2,
  FileCheck2,
  LoaderCircle,
  RefreshCw,
  ShieldCheck,
  UserCheck,
  UserMinus,
} from "lucide-react"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import {
  documentService,
  type ReviewerAssignmentOverview,
} from "@/lib/document-service"

const readable = (value: string | null) => value
  ? value.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase())
  : "Unavailable"

export function ReviewerAssignmentPanel() {
  const [overview, setOverview] = useState<ReviewerAssignmentOverview | null>(null)
  const [selection, setSelection] = useState<Record<string, string>>({})
  const [busyDocument, setBusyDocument] = useState("")
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState("")

  const load = async () => {
    try {
      setError("")
      const data = await documentService.getReviewerAssignmentOverview()
      setOverview(data)
      setSelection((current) => {
        const next = { ...current }
        data.documents.forEach((document) => {
          next[document.document_id] = String(
            document.reviewer_user_id ?? data.reviewers[0]?.user_id ?? "",
          )
        })
        return next
      })
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to load reviewer assignments")
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    let active = true
    documentService.getReviewerAssignmentOverview()
      .then((data) => {
        if (!active) return
        setOverview(data)
        setSelection(Object.fromEntries(data.documents.map((document) => [
          document.document_id,
          String(document.reviewer_user_id ?? data.reviewers[0]?.user_id ?? ""),
        ])))
      })
      .catch((caught) => {
        if (active) setError(caught instanceof Error ? caught.message : "Unable to load reviewer assignments")
      })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [])

  const assignedCount = useMemo(
    () => overview?.documents.filter((document) => document.reviewer_user_id).length ?? 0,
    [overview],
  )

  const assign = async (documentId: string, versionId: string) => {
    const reviewerId = Number(selection[documentId])
    if (!reviewerId) {
      toast.error("Select an active HR Reviewer")
      return
    }
    setBusyDocument(documentId)
    try {
      await documentService.assignReviewer(documentId, versionId, reviewerId)
      await load()
      toast.success("Reviewer assigned", {
        description: "Extraction review and business approval access are now active.",
      })
    } catch (caught) {
      toast.error("Assignment failed", {
        description: caught instanceof Error ? caught.message : "The backend rejected the assignment.",
      })
    } finally {
      setBusyDocument("")
    }
  }

  const remove = async (documentId: string) => {
    setBusyDocument(documentId)
    try {
      await documentService.removeReviewer(documentId)
      await load()
      toast.success("Reviewer access removed")
    } catch (caught) {
      toast.error("Removal failed", {
        description: caught instanceof Error ? caught.message : "The backend rejected the change.",
      })
    } finally {
      setBusyDocument("")
    }
  }

  return <section className="mt-4 border border-slate-200 bg-white">
    <header className="flex flex-col gap-4 border-b border-slate-200 p-5 lg:flex-row lg:items-center lg:justify-between">
      <div className="flex items-start gap-3">
        <span className="grid size-10 shrink-0 place-items-center bg-violet-50 text-violet-700"><UserCheck className="size-5" /></span>
        <div><div className="flex items-center gap-2"><h2 className="text-sm font-bold text-slate-950">Document reviewer assignment</h2><span className="border border-violet-200 bg-violet-50 px-2 py-0.5 font-mono text-[7px] font-bold uppercase text-violet-700">Admin only</span></div><p className="mt-1 text-[10px] leading-5 text-slate-500">Assign exactly one active HR Reviewer to each pending document. Both extraction and business-review permissions are granted together.</p></div>
      </div>
      <div className="flex items-center gap-3"><div className="text-right"><p className="font-mono text-[8px] uppercase text-slate-400">Assigned</p><p className="text-sm font-bold text-slate-900">{assignedCount} / {overview?.documents.length ?? 0}</p></div><Button variant="outline" size="sm" onClick={() => void load()} disabled={loading}><RefreshCw className={loading ? "animate-spin" : ""} />Refresh</Button></div>
    </header>

    {error && <div role="alert" className="border-b border-red-200 bg-red-50 px-5 py-3 text-xs text-red-800">Reviewer assignments could not be loaded: {error}</div>}
    {loading && <div className="grid min-h-36 place-items-center"><LoaderCircle className="size-6 animate-spin text-violet-600" /></div>}
    {!loading && overview && !overview.reviewers.length && <div className="border-b border-amber-200 bg-amber-50 p-5"><div className="flex gap-3"><ShieldCheck className="mt-0.5 size-4 shrink-0 text-amber-700" /><div><p className="text-xs font-bold text-amber-950">No active HR Reviewer account</p><p className="mt-1 text-[10px] leading-5 text-amber-800">An HR account must first receive the HR Reviewer assignment. Ordinary HR accounts are not listed here.</p></div></div></div>}

    {!loading && overview && <div className="overflow-x-auto"><table className="w-full min-w-[920px] text-left"><thead className="bg-slate-50 font-mono text-[8px] uppercase tracking-wider text-slate-500"><tr><th className="px-5 py-3">Pending document</th><th className="px-4 py-3">Version</th><th className="px-4 py-3">Extraction</th><th className="px-4 py-3">Assigned reviewer</th><th className="px-5 py-3 text-right">Control</th></tr></thead><tbody className="divide-y divide-slate-100">{overview.documents.map((document) => {
      const busy = busyDocument === document.document_id
      return <tr key={document.version_id} className="hover:bg-slate-50/70"><td className="px-5 py-4"><p className="text-xs font-semibold text-slate-900">{document.title}</p><p className="mt-1 font-mono text-[8px] text-slate-400">{document.document_id}</p></td><td className="px-4 py-4 font-mono text-[10px] font-semibold text-slate-700">v{document.version_number}</td><td className="px-4 py-4"><span className="border border-blue-200 bg-blue-50 px-2 py-1 font-mono text-[7px] font-bold uppercase text-blue-700">{readable(document.extraction_status)}</span></td><td className="px-4 py-4"><select aria-label={`Reviewer for ${document.title}`} value={selection[document.document_id] ?? ""} onChange={(event) => setSelection((current) => ({ ...current, [document.document_id]: event.target.value }))} disabled={!overview.reviewers.length || busy} className="h-9 min-w-56 border border-slate-200 bg-white px-3 text-[10px] font-semibold text-slate-700 outline-none focus:border-violet-500"><option value="">Select HR Reviewer</option>{overview.reviewers.map((reviewer) => <option key={reviewer.user_id} value={reviewer.user_id}>{reviewer.email}</option>)}</select>{document.reviewer_email && <p className="mt-1.5 flex items-center gap-1 text-[8px] text-emerald-700"><CheckCircle2 className="size-3" />Current: {document.reviewer_email}</p>}</td><td className="px-5 py-4"><div className="flex justify-end gap-2">{document.reviewer_user_id && <Button variant="outline" size="sm" disabled={busy} onClick={() => void remove(document.document_id)} className="text-red-700 hover:bg-red-50"><UserMinus />Remove</Button>}<Button size="sm" disabled={busy || !selection[document.document_id]} onClick={() => void assign(document.document_id, document.version_id)} className="bg-violet-600 text-white hover:bg-violet-700">{busy ? <LoaderCircle className="animate-spin" /> : <FileCheck2 />}{document.reviewer_user_id ? "Update" : "Authorize"}</Button></div></td></tr>
    })}</tbody></table>{!overview.documents.length && <div className="px-6 py-14 text-center"><CheckCircle2 className="mx-auto size-8 text-emerald-500" /><p className="mt-3 text-sm font-bold text-slate-800">No documents are awaiting review</p></div>}</div>}
  </section>
}
