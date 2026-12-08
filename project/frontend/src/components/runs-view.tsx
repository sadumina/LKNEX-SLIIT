"use client"

import Link from "next/link"
import { useEffect, useState } from "react"

import { useAuth } from "@/components/auth-provider"
import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { api, Run } from "@/lib/api"

function decisionTone(run: Run) {
  if (run.action === "block") return "border-red-200 bg-red-50 text-red-700"
  if (run.action === "approve") return "border-emerald-200 bg-emerald-50 text-emerald-700"
  return "border-violet-200 bg-violet-50 text-violet-700"
}

export function RunsView({ title = "Verification activity", limit = 50, previewRuns }: { title?: string; limit?: number; previewRuns?: Run[] }) {
  const { account } = useAuth()
  const [liveRuns, setLiveRuns] = useState<Run[]>([])
  const [error, setError] = useState("")
  const canInspect = account?.role === "admin" || account?.role === "systems_engineer"

  useEffect(() => {
    if (previewRuns) return
    api<Run[]>(`/api/runs?limit=${limit}`).then(setLiveRuns).catch((requestError: Error) => setError(requestError.message))
  }, [limit, previewRuns])

  const runs = previewRuns ?? liveRuns

  return <Card className="overflow-hidden border-slate-200">
    <CardHeader className="border-b border-slate-200 px-4 py-4 sm:px-6">
      <div className="flex flex-wrap items-center gap-2"><CardTitle>{title}</CardTitle>{previewRuns && <span className="bg-violet-50 px-2 py-1 text-[9px] font-bold uppercase tracking-wider text-violet-700">Demo data</span>}</div>
      <p className="text-sm leading-6 text-slate-500">{previewRuns ? "Illustrative examples showing how future activity will appear." : "Every response is persisted from intake to policy decision."}</p>
    </CardHeader>
    <CardContent className="p-0">
      {error ? <p className="m-4 border-l-2 border-red-500 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p> : <>
        <div className="hidden md:block">
          <Table><TableHeader><TableRow><TableHead>Question</TableHead><TableHead>Stage</TableHead><TableHead>Decision</TableHead><TableHead>Risk</TableHead><TableHead>Latency</TableHead></TableRow></TableHeader><TableBody>{runs.map((run) => <TableRow key={run.run_id}><TableCell className="max-w-md font-medium">{canInspect ? <Link href={`/systems/runs/${encodeURIComponent(run.run_id)}`} className="hover:text-violet-700 hover:underline">{run.question ?? "Untitled request"}</Link> : run.question ?? "Untitled request"}<div className="font-mono text-[10px] text-slate-400">{run.run_id.slice(0, 10)}</div></TableCell><TableCell>{run.current_stage ?? run.status}</TableCell><TableCell><Badge variant="outline" className={decisionTone(run)}>{run.action ?? run.status}</Badge></TableCell><TableCell>{run.risk_level ?? "—"}</TableCell><TableCell>{run.latency_ms ? `${run.latency_ms} ms` : "—"}</TableCell></TableRow>)}{!runs.length && <TableRow><TableCell colSpan={5} className="py-10 text-center text-slate-500">No verification runs yet.</TableCell></TableRow>}</TableBody></Table>
        </div>
        <div className="divide-y divide-slate-200 md:hidden">
          {runs.map((run) => <article key={run.run_id} className="p-4"><div className="flex items-start justify-between gap-3"><div className="min-w-0"><p className="text-sm font-semibold leading-5 text-slate-900">{canInspect ? <Link href={`/systems/runs/${encodeURIComponent(run.run_id)}`} className="hover:text-violet-700">{run.question ?? "Untitled request"}</Link> : run.question ?? "Untitled request"}</p><p className="mt-1 font-mono text-[9px] text-slate-400">{run.run_id.slice(0, 14)}</p></div><Badge variant="outline" className={decisionTone(run)}>{run.action ?? run.status}</Badge></div><dl className="mt-4 grid grid-cols-3 gap-3 text-xs"><div><dt className="font-mono text-[9px] font-bold uppercase text-slate-400">Stage</dt><dd className="mt-1 truncate text-slate-700">{run.current_stage ?? run.status}</dd></div><div><dt className="font-mono text-[9px] font-bold uppercase text-slate-400">Risk</dt><dd className="mt-1 text-slate-700">{run.risk_level ?? "—"}</dd></div><div><dt className="font-mono text-[9px] font-bold uppercase text-slate-400">Latency</dt><dd className="mt-1 text-slate-700">{run.latency_ms ? `${run.latency_ms} ms` : "—"}</dd></div></dl></article>)}
          {!runs.length && <div className="px-5 py-12 text-center text-sm text-slate-500">No verification runs yet.</div>}
        </div>
      </>}
    </CardContent>
  </Card>
}
