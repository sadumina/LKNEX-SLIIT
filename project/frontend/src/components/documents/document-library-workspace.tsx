"use client"

import Link from "next/link"
import { useEffect, useMemo, useState } from "react"
import {
  ArrowRight, BookOpenCheck, CheckCircle2, Download, FileCheck2, FileSearch,
  FileText, History, LibraryBig, LoaderCircle, LockKeyhole, Search, ShieldCheck,
  Sparkles, X,
} from "lucide-react"
import { toast } from "sonner"
import { Button, buttonVariants } from "@/components/ui/button"
import { documentService } from "@/lib/document-service"
import { cn } from "@/lib/utils"
import type { GovernanceDocument } from "@/types/document"

const formatDate = (value: string | null) => value
  ? new Intl.DateTimeFormat("en", { dateStyle: "medium" }).format(new Date(value))
  : "Not specified"

export function DocumentLibraryWorkspace() {
  const [documents, setDocuments] = useState<GovernanceDocument[]>([])
  const [selected, setSelected] = useState<GovernanceDocument | null>(null)
  const [query, setQuery] = useState("")
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState("")

  useEffect(() => {
    let active = true
    documentService.listAccessibleDocuments()
      .then((items) => { if (active) setDocuments(items) })
      .catch((caught) => { if (active) setError(caught instanceof Error ? caught.message : "Unable to load your document library") })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [])

  const filtered = useMemo(() => documents.filter((document) =>
    `${document.title} ${document.type}`.toLowerCase().includes(query.toLowerCase()),
  ), [documents, query])

  const download = async (document: GovernanceDocument) => {
    const effective = document.versions.find((version) => version.status === "effective")
    if (!effective) return
    try {
      await documentService.downloadOriginal(document.id, effective.id)
      toast.success("Secure download started", { description: `${document.title} ${effective.version} was authorized by the backend.` })
    } catch (caught) {
      toast.error("Download was not authorized", { description: caught instanceof Error ? caught.message : "The document could not be downloaded." })
    }
  }

  if (loading) return <div className="grid min-h-[620px] place-items-center"><div className="text-center"><LoaderCircle className="mx-auto size-7 animate-spin text-violet-600" /><p className="mt-3 text-xs font-semibold text-slate-600">Checking your document permissions…</p></div></div>

  return <div className="mx-auto max-w-[1500px] space-y-5">
    <header className="overflow-hidden border border-slate-800 bg-[#07101f] text-white">
      <div className="grid gap-6 px-6 py-7 lg:grid-cols-[minmax(0,1fr)_440px] lg:items-end lg:px-8">
        <div><div className="flex items-center gap-2 font-mono text-[9px] font-bold uppercase tracking-[0.2em] text-cyan-300"><LockKeyhole className="size-3.5" />Authorized knowledge library</div><h1 className="mt-3 text-3xl font-bold tracking-[-0.04em]">Documents you are permitted to use</h1><p className="mt-2 max-w-2xl text-sm leading-6 text-slate-400">Only approved, effective versions granted to your account are shown. Pending amendments and restricted records never enter this view.</p></div>
        <div className="grid grid-cols-3 gap-px bg-white/10"><FlowStep number="01" icon={LibraryBig} title="Store" detail="Private vault" /><FlowStep number="02" icon={History} title="Version" detail="Reviewed changes" /><FlowStep number="03" icon={ShieldCheck} title="Access" detail="Permission checked" active /></div>
      </div>
      <div className="flex flex-wrap items-center gap-x-5 gap-y-2 border-t border-white/10 px-6 py-3 font-mono text-[8px] uppercase tracking-wider text-slate-400 lg:px-8"><span className="flex items-center gap-2 text-emerald-400"><span className="size-1.5 rounded-full bg-emerald-400" />Identity verified</span><span>Effective versions only</span><span>Downloads audited</span><span className="text-cyan-300">Default deny</span></div>
    </header>

    {error && <div role="alert" className="flex items-start gap-3 border-l-2 border-red-500 bg-red-50 p-4 text-xs text-red-800"><LockKeyhole className="mt-0.5 size-4 shrink-0" /><div><p className="font-bold">The secure library could not be loaded</p><p className="mt-1">{error}</p></div></div>}

    <section className="border border-slate-200 bg-white">
      <header className="flex flex-col gap-4 border-b border-slate-200 p-5 sm:flex-row sm:items-center sm:justify-between"><div><h2 className="text-sm font-bold text-slate-950">Available documents</h2><p className="mt-1 text-[10px] text-slate-500">{documents.length} approved {documents.length === 1 ? "document" : "documents"} available to your identity</p></div><label className="relative"><Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-slate-400" /><span className="sr-only">Search available documents</span><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search your library" className="h-10 w-full border border-slate-200 bg-slate-50 pl-10 pr-3 text-xs outline-none focus:border-violet-500 sm:w-72" /></label></header>
      {filtered.length ? <div className="grid gap-px bg-slate-200 sm:grid-cols-2 xl:grid-cols-3">{filtered.map((document) => {
        const effective = document.versions.find((version) => version.status === "effective")
        return <article key={document.id} className="group bg-white p-5 transition hover:bg-slate-50"><div className="flex items-start justify-between"><span className="grid size-10 place-items-center border border-violet-200 bg-violet-50 text-violet-700"><FileText className="size-5" /></span><span className="inline-flex items-center gap-1.5 border border-emerald-200 bg-emerald-50 px-2 py-1 font-mono text-[7px] font-bold uppercase text-emerald-700"><CheckCircle2 className="size-3" />Effective</span></div><h3 className="mt-4 text-sm font-bold text-slate-950">{document.title}</h3><p className="mt-2 text-[10px] leading-5 text-slate-500">Approved organizational knowledge available under your current access scope.</p><dl className="mt-4 grid grid-cols-2 gap-3 border-y border-slate-100 py-3"><Meta label="Version" value={effective?.version ?? "—"} /><Meta label="Effective" value={formatDate(effective?.effectiveDate ?? null)} /></dl><div className="mt-4 flex gap-2"><Button size="sm" variant="outline" onClick={() => setSelected(document)} className="flex-1"><BookOpenCheck />Details</Button><Button size="sm" onClick={() => void download(document)} className="flex-1 bg-slate-950 text-white hover:bg-violet-700"><Download />Download</Button></div></article>
      })}</div> : <EmptyLibrary hasQuery={Boolean(query)} />}
    </section>

    <section className="grid gap-4 border border-violet-200 bg-violet-50 p-5 sm:grid-cols-[auto_1fr_auto] sm:items-center"><span className="grid size-11 place-items-center bg-violet-600 text-white"><Sparkles className="size-5" /></span><div><h2 className="text-sm font-bold text-violet-950">Ask AEGIS using authorized documents</h2><p className="mt-1 text-[10px] leading-5 text-violet-800">The chatbot applies the same permission boundary before retrieving evidence and includes approved citations in its response.</p></div><Link href="/workspace/chat" className={cn(buttonVariants(), "bg-violet-600 text-white hover:bg-violet-700")}>Open verified chatbot<ArrowRight /></Link></section>

    {selected && <DocumentDetails document={selected} onClose={() => setSelected(null)} onDownload={() => void download(selected)} />}
  </div>
}

function FlowStep({ number, icon: Icon, title, detail, active }: { number: string; icon: typeof ShieldCheck; title: string; detail: string; active?: boolean }) {
  return <div className={cn("bg-[#0b1628] p-3", active && "bg-violet-600/20")}><div className="flex items-center justify-between"><span className="font-mono text-[7px] text-slate-500">{number}</span><Icon className={cn("size-3.5 text-slate-500", active && "text-cyan-300")} /></div><p className="mt-3 text-[10px] font-bold text-white">{title}</p><p className="mt-1 text-[8px] text-slate-500">{detail}</p></div>
}

function Meta({ label, value }: { label: string; value: string }) { return <div><dt className="font-mono text-[7px] uppercase tracking-wider text-slate-400">{label}</dt><dd className="mt-1 text-[10px] font-semibold text-slate-700">{value}</dd></div> }

function EmptyLibrary({ hasQuery }: { hasQuery: boolean }) { return <div className="px-6 py-20 text-center"><FileSearch className="mx-auto size-9 text-slate-300" /><h3 className="mt-4 text-sm font-bold text-slate-800">{hasQuery ? "No documents match your search" : "No documents have been shared with you"}</h3><p className="mx-auto mt-2 max-w-md text-xs leading-6 text-slate-500">{hasQuery ? "Try a different title or keyword." : "This is a secure empty state. An administrator must explicitly grant your role or account access to an approved document."}</p></div> }

function DocumentDetails({ document, onClose, onDownload }: { document: GovernanceDocument; onClose: () => void; onDownload: () => void }) {
  const effective = document.versions.find((version) => version.status === "effective")
  return <div className="fixed inset-0 z-50 grid place-items-center bg-slate-950/70 p-4 backdrop-blur-sm" role="dialog" aria-modal="true" aria-label={`${document.title} details`}><section className="w-full max-w-xl border border-slate-200 bg-white shadow-2xl"><header className="flex items-start justify-between border-b border-slate-200 p-5"><div><p className="font-mono text-[8px] font-bold uppercase tracking-wider text-violet-700">Authorized document</p><h2 className="mt-2 text-lg font-bold text-slate-950">{document.title}</h2></div><Button size="icon-sm" variant="ghost" onClick={onClose} aria-label="Close details"><X /></Button></header><div className="p-5"><div className="grid gap-px bg-slate-200 sm:grid-cols-2"><Detail label="Current version" value={effective?.version ?? "—"} icon={History} /><Detail label="Effective date" value={formatDate(effective?.effectiveDate ?? null)} icon={FileCheck2} /><Detail label="Access result" value="Permitted" icon={ShieldCheck} /><Detail label="Content state" value="Approved and effective" icon={CheckCircle2} /></div><div className="mt-5 flex gap-3 border border-emerald-200 bg-emerald-50 p-4 text-[10px] leading-5 text-emerald-900"><LockKeyhole className="mt-0.5 size-4 shrink-0" />The backend re-checks your identity and exact document permission before returning the original file.</div></div><footer className="flex justify-end gap-2 border-t border-slate-200 p-4"><Button variant="outline" onClick={onClose}>Close</Button><Button onClick={onDownload} className="bg-slate-950 text-white"><Download />Secure download</Button></footer></section></div>
}

function Detail({ label, value, icon: Icon }: { label: string; value: string; icon: typeof ShieldCheck }) { return <div className="flex gap-3 bg-white p-4"><Icon className="mt-0.5 size-4 shrink-0 text-violet-600" /><div><p className="font-mono text-[7px] uppercase tracking-wider text-slate-400">{label}</p><p className="mt-1 text-[10px] font-semibold text-slate-800">{value}</p></div></div> }
