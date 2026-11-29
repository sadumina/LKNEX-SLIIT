import { AuditTraceView } from "@/components/audit-trace-view"

export const instant = false

export default async function AuditTracePage({ params }: { params: Promise<{ runId: string }> }) {
  const { runId } = await params
  return <AuditTraceView runId={decodeURIComponent(runId)} />
}
