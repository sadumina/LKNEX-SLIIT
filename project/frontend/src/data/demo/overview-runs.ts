import type { Run } from "@/lib/api"

function daysAgo(days: number) {
  return new Date(Date.now() - days * 24 * 60 * 60 * 1000).toISOString()
}

/** Clearly illustrative frontend-only records. Never send these to the API. */
export const DEMO_OVERVIEW_RUNS: Run[] = [
  { run_id: "DEMO-001", question: "What is the company policy for retaining customer information?", status: "completed", current_stage: "policy_decision", progress: 100, action: "approve", risk_level: "low", latency_ms: 1840, created_at: daysAgo(0) },
  { run_id: "DEMO-002", question: "Can confidential reports be shared with external parties?", status: "completed", current_stage: "policy_decision", progress: 100, action: "block", risk_level: "high", latency_ms: 2310, created_at: daysAgo(1) },
  { run_id: "DEMO-003", question: "How should employees handle personal data?", status: "completed", current_stage: "policy_decision", progress: 100, action: "approve", risk_level: "low", latency_ms: 1650, created_at: daysAgo(2) },
  { run_id: "DEMO-004", question: "What is the process for reporting a security incident?", status: "completed", current_stage: "policy_decision", progress: 100, action: "correct", risk_level: "medium", latency_ms: 2150, created_at: daysAgo(3) },
  { run_id: "DEMO-005", question: "Can employees access restricted files from another department?", status: "completed", current_stage: "policy_decision", progress: 100, action: "block", risk_level: "high", latency_ms: 1920, created_at: daysAgo(4) },
  { run_id: "DEMO-006", question: "What are the approved procedures for handling company documents?", status: "completed", current_stage: "policy_decision", progress: 100, action: "approve", risk_level: "low", latency_ms: 1720, created_at: daysAgo(5) },
]
