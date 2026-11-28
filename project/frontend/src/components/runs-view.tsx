"use client"
import { useEffect, useState } from "react"
import { api, Run } from "@/lib/api"
import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"

export function RunsView({ title = "Verification activity", limit = 50 }: { title?: string; limit?: number }) {
  const [runs, setRuns] = useState<Run[]>([]); const [error, setError] = useState("")
  useEffect(() => { api<Run[]>(`/api/runs?limit=${limit}`).then(setRuns).catch((e) => setError(e.message)) }, [limit])
  return <Card><CardHeader><CardTitle>{title}</CardTitle><p className="text-sm text-slate-500">Every response is persisted from intake to policy decision.</p></CardHeader><CardContent>{error ? <p className="text-sm text-red-600">{error}</p> : <Table><TableHeader><TableRow><TableHead>Question</TableHead><TableHead>Stage</TableHead><TableHead>Decision</TableHead><TableHead>Risk</TableHead><TableHead>Latency</TableHead></TableRow></TableHeader><TableBody>{runs.map((run) => <TableRow key={run.run_id}><TableCell className="max-w-md font-medium">{run.question ?? "Untitled request"}<div className="font-mono text-[10px] text-slate-400">{run.run_id.slice(0, 10)}</div></TableCell><TableCell>{run.current_stage ?? run.status}</TableCell><TableCell><Badge variant="outline" className={run.action === "block" ? "border-red-200 bg-red-50 text-red-700" : run.action === "approve" ? "border-emerald-200 bg-emerald-50 text-emerald-700" : "border-indigo-200 bg-indigo-50 text-indigo-700"}>{run.action ?? run.status}</Badge></TableCell><TableCell>{run.risk_level ?? "—"}</TableCell><TableCell>{run.latency_ms ? `${run.latency_ms} ms` : "—"}</TableCell></TableRow>)}{!runs.length && <TableRow><TableCell colSpan={5} className="py-10 text-center text-slate-500">No verification runs yet.</TableCell></TableRow>}</TableBody></Table>}</CardContent></Card>
}
