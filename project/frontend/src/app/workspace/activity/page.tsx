import { AppShell } from "@/components/app-shell"
import { RunsView } from "@/components/runs-view"
export default function ActivityPage() { return <AppShell><div className="mb-8"><h1 className="text-3xl font-bold">My activity</h1><p className="mt-2 text-slate-500">Your verified questions and policy decisions.</p></div><RunsView /></AppShell> }
