import { AppShell } from "@/components/app-shell"
import { RunsView } from "@/components/runs-view"
export default function ReviewsPage() { return <AppShell><div className="mb-8"><h1 className="text-3xl font-bold">Human review</h1><p className="mt-2 text-slate-500">Cases safely held because evidence, security, or policy requires an authorized reviewer.</p></div><RunsView title="Review and compliance activity" /></AppShell> }
