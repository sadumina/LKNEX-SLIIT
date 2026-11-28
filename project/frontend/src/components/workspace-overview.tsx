"use client"
import Link from "next/link"
import { useEffect, useMemo, useState } from "react"
import { ArrowRight, CheckCircle2, FileSearch, ShieldCheck, Timer } from "lucide-react"
import { api, Run } from "@/lib/api"
import { useAuth } from "@/components/auth-provider"
import { AppShell } from "@/components/app-shell"
import { RunsView } from "@/components/runs-view"
import { buttonVariants } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"

export function WorkspaceOverview() {
  const { account } = useAuth(); const [runs, setRuns] = useState<Run[]>([])
  useEffect(() => { api<Run[]>("/api/runs?limit=100").then(setRuns).catch(() => {}) }, [])
  const stats = useMemo(() => ({ total: runs.length, approved: runs.filter((r) => r.action === "approve").length, protected: runs.filter((r) => r.action === "block").length, avg: runs.filter((r) => r.latency_ms).reduce((sum, r) => sum + (r.latency_ms ?? 0), 0) / (runs.filter((r) => r.latency_ms).length || 1) }), [runs])
  const cards: Array<[string, string | number, typeof FileSearch]> = [["Responses verified", stats.total, FileSearch], ["Approved", stats.approved, CheckCircle2], ["Threats blocked", stats.protected, ShieldCheck], ["Average latency", `${Math.round(stats.avg)} ms`, Timer]]
  return <AppShell><div className="mb-8"><p className="text-sm font-semibold text-indigo-600">{account?.role.replace("_", " ").toUpperCase()} WORKSPACE</p><h1 className="mt-2 text-3xl font-bold">Verification overview</h1><p className="mt-2 text-slate-500">Ask confidently. Every answer respects your access scope and is checked against trusted evidence.</p></div><section className="mb-6 rounded-2xl bg-indigo-50 p-7"><div className="flex flex-col justify-between gap-5 md:flex-row md:items-center"><div><h2 className="text-2xl font-bold">Welcome to AEGIS AI.</h2><p className="mt-2 text-slate-600">Generate an answer, verify every factual claim, and keep the full decision trace.</p></div><Link className={buttonVariants({ className: "bg-indigo-600" })} href="/workspace/chat">Open verified chatbot <ArrowRight className="ml-2 size-4" /></Link></div></section><div className="mb-6 grid gap-4 md:grid-cols-4">{cards.map(([label, value, Icon]) => <Card key={label}><CardContent className="flex items-center justify-between p-5"><div><p className="text-sm text-slate-500">{label}</p><p className="mt-2 text-2xl font-bold">{value}</p></div><Icon className="size-7 text-indigo-500" /></CardContent></Card>)}</div><RunsView limit={8} title="Recent verification activity" /></AppShell>
}
