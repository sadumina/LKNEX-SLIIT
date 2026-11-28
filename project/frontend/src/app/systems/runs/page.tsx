import { AppShell } from "@/components/app-shell"
import { RunsView } from "@/components/runs-view"
export default function RunsPage() { return <AppShell><div className="mb-8"><h1 className="text-3xl font-bold">Verification runs</h1><p className="mt-2 text-slate-500">Technical execution, policy outcomes, and traceable evidence.</p></div><RunsView title="All authorized runs" /></AppShell> }
