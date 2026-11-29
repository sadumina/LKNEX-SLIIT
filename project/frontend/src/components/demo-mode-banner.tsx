"use client"

import Link from "next/link"
import { Info } from "lucide-react"

export function DemoModeBanner() {
  return (
    <div role="status" className="mb-5 flex flex-col gap-3 border border-amber-300 bg-amber-50 px-4 py-4 sm:flex-row sm:items-start">
      <Info className="mt-0.5 size-4 shrink-0 text-amber-700" />
      <div className="flex-1">
        <p className="text-xs font-bold uppercase tracking-wider text-amber-900">DEMO MODE — SAMPLE DATA</p>
        <p className="mt-1 text-xs leading-5 text-amber-900">This overview displays illustrative sample data. It does not represent actual verification results, review activity, or system performance.</p>
        <p className="mt-2 text-xs leading-5 text-amber-900">To view actual overview data, submit your first verification request through the AI Chatbot. The dashboard switches to real data when actual activity becomes available for your role.</p>
      </div>
      <Link href="/workspace/chat" className="shrink-0 text-xs font-bold text-amber-900 underline underline-offset-4 hover:text-amber-700">Open AI Chatbot →</Link>
    </div>
  )
}
