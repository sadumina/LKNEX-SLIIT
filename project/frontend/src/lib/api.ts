export type Role = "user" | "systems_engineer" | "hr" | "hr_reviewer" | "admin"
export type Account = { id: number; email: string; role: Role }
export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000"

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = typeof window !== "undefined" ? sessionStorage.getItem("aegis_token") : null
  const response = await fetch(`${API_URL}${path}`, {
    ...options, cache: "no-store",
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}), ...options.headers },
  })
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new Error(body?.detail ?? `Request failed (${response.status})`)
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

export type Run = { run_id: string; user_id?: number | null; question?: string; final_answer?: string | null; action?: "approve" | "correct" | "block" | "human_review" | null; risk_level?: "low" | "medium" | "high" | null; status: "running" | "completed" | "failed"; current_stage?: string; progress?: number; latency_ms?: number | null; created_at: string }
export type Citation = { chunk_id: string; document_id: string; document_title?: string | null; section_id?: string | null; page: number; document_version: string; document_status: string; effective_date?: string | null; excerpt: string }
export type RunDetail = { run: Run; claims: Array<{ claim_id: string; claim_text: string; verdict: string; evidence_chunk_ids: string[]; citations?: Citation[] }>; events: Array<{ id: number; agent: string; event: string; details: Record<string, unknown> | null; created_at: string }> }
