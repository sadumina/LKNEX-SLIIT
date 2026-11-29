"use client"

import Link from "next/link"
import { useEffect, useState } from "react"
import { useAuth } from "@/components/auth-provider"
import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { api, Run } from "@/lib/api"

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
  return <Card><CardHeader><div className="flex items-center gap-2"><CardTitle>{title}</CardTitle>{previewRuns && <span className="rounded-md bg-violet-50 px-2 py-1 text-[9px] font-bold uppercase tracking-wider text-violet-700">Demo data</span>}</div><p className="text-sm text-slate-500">{previewRuns ? "Illustrative examples showing how future activity will appear." : "Every response is persisted from intake to policy decision."}</p></CardHeader><CardContent>{error ? <p className="text-sm text-red-600">{error}</p> : <Table><TableHeader><TableRow><TableHead>Question</TableHead><TableHead>Stage</TableHead><TableHead>Decision</TableHead><TableHead>Risk</TableHead><TableHead>Latency</TableHead></TableRow></TableHeader><TableBody>{runs.map((run) => <TableRow key={run.run_id}><TableCell className="max-w-md font-medium">{canInspect ? <Link href={`/systems/runs/${encodeURIComponent(run.run_id)}`} className="hover:text-violet-700 hover:underline">{run.question ?? "Untitled request"}</Link> : run.question ?? "Untitled request"}<div className="font-mono text-[10px] text-slate-400">{run.run_id.slice(0, 10)}</div></TableCell><TableCell>{run.current_stage ?? run.status}</TableCell><TableCell><Badge variant="outline" className={run.action === "block" ? "border-red-200 bg-red-50 text-red-700" : run.action === "approve" ? "border-emerald-200 bg-emerald-50 text-emerald-700" : "border-violet-200 bg-violet-50 text-violet-700"}>{run.action ?? run.status}</Badge></TableCell><TableCell>{run.risk_level ?? "—"}</TableCell><TableCell>{run.latency_ms ? `${run.latency_ms} ms` : "—"}</TableCell></TableRow>)}{!runs.length && <TableRow><TableCell colSpan={5} className="py-10 text-center text-slate-500">No verification runs yet.</TableCell></TableRow>}</TableBody></Table>}</CardContent></Card>
}
