"use client"

import { useCallback, useEffect, useMemo, useState } from "react"
import {
  CheckCircle2,
  FileCheck2,
  KeyRound,
  LoaderCircle,
  RefreshCw,
  ShieldCheck,
  ShieldPlus,
  UserCheck,
  UserMinus,
} from "lucide-react"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import {
  documentService,
  type HrReviewerAccount,
  type ReviewerAssignmentOverview,
} from "@/lib/document-service"

const readable = (value: string | null) => value
  ? value.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase())
  : "Unavailable"

export function ReviewerAssignmentPanel() {
  const [accounts, setAccounts] = useState<HrReviewerAccount[]>([])
  const [overview, setOverview] = useState<ReviewerAssignmentOverview | null>(null)
  const [selection, setSelection] = useState<Record<string, string>>({})
  const [busyDocument, setBusyDocument] = useState("")
  const [busyAccount, setBusyAccount] = useState<number | null>(null)
  const [bulkReviewerId, setBulkReviewerId] = useState("")
  const [bulkAssigning, setBulkAssigning] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState("")

  const applyData = useCallback((
    accountData: HrReviewerAccount[],
    assignmentData: ReviewerAssignmentOverview,
  ) => {
    setAccounts(accountData)
    setOverview(assignmentData)
    setBulkReviewerId((current) => assignmentData.reviewers.some(
      (reviewer) => String(reviewer.user_id) === current,
    ) ? current : String(assignmentData.reviewers[0]?.user_id ?? ""))
    setSelection((current) => {
      const next = { ...current }
      assignmentData.documents.forEach((document) => {
        next[document.document_id] = String(
          document.reviewer_user_id ?? assignmentData.reviewers[0]?.user_id ?? "",
        )
      })
      return next
    })
  }, [])

  const load = useCallback(async () => {
    setLoading(true)
    try {
      setError("")
      const [accountData, assignmentData] = await Promise.all([
        documentService.listHrReviewerAccounts(),
        documentService.getReviewerAssignmentOverview(),
      ])
      applyData(accountData, assignmentData)
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to load reviewer access")
    } finally {
      setLoading(false)
    }
  }, [applyData])

  useEffect(() => {
    let active = true
    Promise.all([
      documentService.listHrReviewerAccounts(),
      documentService.getReviewerAssignmentOverview(),
    ])
      .then(([accountData, assignmentData]) => {
        if (active) applyData(accountData, assignmentData)
      })
      .catch((caught) => {
        if (active) setError(caught instanceof Error ? caught.message : "Unable to load reviewer access")
      })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [applyData])

  const activeReviewerCount = useMemo(
    () => accounts.filter((account) => account.reviewer_active).length,
    [accounts],
  )
  const assignedCount = useMemo(
    () => overview?.documents.filter((document) => document.reviewer_user_id).length ?? 0,
    [overview],
  )

  const updateReviewerAccess = async (account: HrReviewerAccount) => {
    const active = !account.reviewer_active
    if (!active && !window.confirm(
      `Revoke HR Reviewer access for ${account.email}? Their sessions and document assignments will be removed.`,
    )) return

    setBusyAccount(account.id)
    try {
      await documentService.setHrReviewerAccess(account.id, active)
      await load()
      toast.success(active ? "HR Reviewer access granted" : "HR Reviewer access revoked", {
        description: active
          ? `${account.email} must sign in again before assigned documents become available.`
          : "Active sessions and document reviewer grants were removed.",
      })
    } catch (caught) {
      toast.error("Reviewer access update failed", {
        description: caught instanceof Error ? caught.message : "The backend rejected the role change.",
      })
    } finally {
      setBusyAccount(null)
    }
  }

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

  const assignAllPending = async () => {
    const reviewerId = Number(bulkReviewerId)
    if (!reviewerId) {
      toast.error("Select an active HR Reviewer")
      return
    }
    const reviewerEmail = overview?.reviewers.find(
      (reviewer) => reviewer.user_id === reviewerId,
    )?.email
    if (!window.confirm(
      `Assign every pending document to ${reviewerEmail ?? "the selected reviewer"}? Existing assignments to other reviewers will be replaced.`,
    )) return

    setBulkAssigning(true)
    try {
      const result = await documentService.assignAllPendingDocuments(reviewerId)
      await load()
      toast.success("Pending documents assigned", {
        description: result.assigned_documents || result.reassigned_documents
          ? `${result.assigned_documents} newly assigned, ${result.reassigned_documents} reassigned, and ${result.unchanged_documents} already correct. The reviewer can refresh their governance workspace now.`
          : `All ${result.unchanged_documents} pending assignments were already correct.`,
      })
    } catch (caught) {
      toast.error("Bulk assignment failed", {
        description: caught instanceof Error ? caught.message : "The backend rejected the assignment.",
      })
    } finally {
      setBulkAssigning(false)
    }
  }

  const remove = async (documentId: string) => {
    setBusyDocument(documentId)
    try {
      await documentService.removeReviewer(documentId)
      await load()
      toast.success("Document reviewer removed")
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
        <div>
          <div className="flex items-center gap-2"><h2 className="text-sm font-bold text-slate-950">HR reviewer authorization</h2><span className="border border-violet-200 bg-violet-50 px-2 py-0.5 font-mono text-[7px] font-bold uppercase text-violet-700">Admin only</span></div>
          <p className="mt-1 text-[10px] leading-5 text-slate-500">First grant an HR account reviewer capability, then assign that reviewer to a pending document.</p>
        </div>
      </div>
      <div className="flex items-center gap-4">
        <div className="text-right"><p className="font-mono text-[8px] uppercase text-slate-400">Active reviewers</p><p className="text-sm font-bold text-slate-900">{activeReviewerCount} / {accounts.length}</p></div>
        <Button variant="outline" size="sm" onClick={() => void load()} disabled={loading}><RefreshCw className={loading ? "animate-spin" : ""} />Refresh</Button>
      </div>
    </header>

    {error && <div role="alert" className="border-b border-red-200 bg-red-50 px-5 py-3 text-xs text-red-800">Reviewer controls could not be loaded: {error}</div>}
    {loading && <div className="grid min-h-36 place-items-center"><LoaderCircle className="size-6 animate-spin text-violet-600" /></div>}

    {!loading && !error && <>
      <section className="border-b border-slate-200 bg-slate-50/60 p-5">
        <div className="mb-3 flex items-center gap-2"><KeyRound className="size-4 text-blue-700" /><h3 className="text-xs font-bold text-slate-900">Step 1 · Authorize an HR Reviewer</h3></div>
        {accounts.length ? <div className="grid gap-3 lg:grid-cols-2 2xl:grid-cols-3">{accounts.map((account) => {
          const busy = busyAccount === account.id
          return <article key={account.id} className="flex items-center justify-between gap-4 border border-slate-200 bg-white p-4">
            <div className="min-w-0">
              <div className="flex items-center gap-2"><span className={`size-2 ${account.reviewer_active ? "bg-emerald-500" : "bg-slate-300"}`} /><p className="truncate text-[11px] font-bold text-slate-900">{account.email}</p></div>
              <p className="mt-1 font-mono text-[8px] uppercase text-slate-400">{account.reviewer_active ? "HR Reviewer · Active" : "HR · Reviewer access disabled"}</p>
              {account.assigned_by && <p className="mt-1 truncate text-[8px] text-slate-400">Last changed by {account.assigned_by}</p>}
            </div>
            <Button
              size="sm"
              variant={account.reviewer_active ? "outline" : "default"}
              disabled={busyAccount !== null}
              onClick={() => void updateReviewerAccess(account)}
              className={account.reviewer_active ? "text-red-700 hover:bg-red-50" : "bg-blue-600 text-white hover:bg-blue-700"}
            >
              {busy ? <LoaderCircle className="animate-spin" /> : account.reviewer_active ? <UserMinus /> : <ShieldPlus />}
              {account.reviewer_active ? "Revoke" : "Grant access"}
            </Button>
          </article>
        })}</div> : <div className="border border-amber-200 bg-amber-50 p-4 text-[10px] leading-5 text-amber-900"><strong>No HR accounts are available.</strong> Create an account with an approved HR email domain before granting reviewer access.</div>}
      </section>

      <section>
        <div className="flex flex-col gap-3 border-b border-slate-200 p-5 xl:flex-row xl:items-center xl:justify-between">
          <div><div className="flex items-center gap-2"><FileCheck2 className="size-4 text-violet-700" /><h3 className="text-xs font-bold text-slate-900">Step 2 · Assign pending documents</h3></div><p className="mt-1 text-[10px] text-slate-500">Only active HR Reviewers appear in the assignment selector.</p></div>
          <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
            <label><span className="mb-1 block font-mono text-[8px] font-bold uppercase text-slate-400">Quick assignment reviewer</span><select aria-label="Reviewer for all pending documents" value={bulkReviewerId} onChange={(event) => setBulkReviewerId(event.target.value)} disabled={!overview?.reviewers.length || bulkAssigning} className="h-9 min-w-60 border border-slate-200 bg-white px-3 text-[10px] font-semibold text-slate-700 outline-none focus:border-violet-500"><option value="">Select HR Reviewer</option>{overview?.reviewers.map((reviewer) => <option key={reviewer.user_id} value={reviewer.user_id}>{reviewer.email}</option>)}</select></label>
            <Button size="sm" disabled={!bulkReviewerId || bulkAssigning} onClick={() => void assignAllPending()} className="bg-violet-600 text-white hover:bg-violet-700">{bulkAssigning ? <LoaderCircle className="animate-spin" /> : <ShieldPlus />}Assign all pending</Button>
            <div className="text-right"><p className="font-mono text-[8px] uppercase text-slate-400">Documents assigned</p><p className="text-sm font-bold text-slate-900">{assignedCount} / {overview?.documents.length ?? 0}</p></div>
          </div>
        </div>

        {overview && !overview.reviewers.length && <div className="border-b border-amber-200 bg-amber-50 p-5"><div className="flex gap-3"><ShieldCheck className="mt-0.5 size-4 shrink-0 text-amber-700" /><div><p className="text-xs font-bold text-amber-950">No active HR Reviewer account</p><p className="mt-1 text-[10px] leading-5 text-amber-800">Grant reviewer access in Step 1. The account must sign in again after authorization.</p></div></div></div>}

        {overview && <div className="overflow-x-auto"><table className="w-full min-w-[920px] text-left"><thead className="bg-slate-50 font-mono text-[8px] uppercase tracking-wider text-slate-500"><tr><th className="px-5 py-3">Pending document</th><th className="px-4 py-3">Version</th><th className="px-4 py-3">Extraction</th><th className="px-4 py-3">Assigned reviewer</th><th className="px-5 py-3 text-right">Control</th></tr></thead><tbody className="divide-y divide-slate-100">{overview.documents.map((document) => {
          const busy = busyDocument === document.document_id
          return <tr key={document.version_id} className="hover:bg-slate-50/70"><td className="px-5 py-4"><p className="text-xs font-semibold text-slate-900">{document.title}</p><p className="mt-1 font-mono text-[8px] text-slate-400">{document.document_id}</p></td><td className="px-4 py-4 font-mono text-[10px] font-semibold text-slate-700">v{document.version_number}</td><td className="px-4 py-4"><span className="border border-blue-200 bg-blue-50 px-2 py-1 font-mono text-[7px] font-bold uppercase text-blue-700">{readable(document.extraction_status)}</span></td><td className="px-4 py-4"><select aria-label={`Reviewer for ${document.title}`} value={selection[document.document_id] ?? ""} onChange={(event) => setSelection((current) => ({ ...current, [document.document_id]: event.target.value }))} disabled={!overview.reviewers.length || busy} className="h-9 min-w-56 border border-slate-200 bg-white px-3 text-[10px] font-semibold text-slate-700 outline-none focus:border-violet-500"><option value="">Select HR Reviewer</option>{overview.reviewers.map((reviewer) => <option key={reviewer.user_id} value={reviewer.user_id}>{reviewer.email}</option>)}</select>{document.reviewer_email && <p className="mt-1.5 flex items-center gap-1 text-[8px] text-emerald-700"><CheckCircle2 className="size-3" />Current: {document.reviewer_email}</p>}</td><td className="px-5 py-4"><div className="flex justify-end gap-2">{document.reviewer_user_id && <Button variant="outline" size="sm" disabled={busy} onClick={() => void remove(document.document_id)} className="text-red-700 hover:bg-red-50"><UserMinus />Remove</Button>}<Button size="sm" disabled={busy || !selection[document.document_id]} onClick={() => void assign(document.document_id, document.version_id)} className="bg-violet-600 text-white hover:bg-violet-700">{busy ? <LoaderCircle className="animate-spin" /> : <FileCheck2 />}{document.reviewer_user_id ? "Update" : "Assign"}</Button></div></td></tr>
        })}</tbody></table>{!overview.documents.length && <div className="px-6 py-14 text-center"><CheckCircle2 className="mx-auto size-8 text-emerald-500" /><p className="mt-3 text-sm font-bold text-slate-800">No documents are awaiting review</p></div>}</div>}
      </section>
    </>}
  </section>
}
