export type Role = "user" | "systems_engineer" | "hr" | "hr_reviewer" | "admin"
export type Account = { id: number; email: string; role: Role }
export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000").replace(/\/+$/, "")

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = typeof window !== "undefined" ? sessionStorage.getItem("aegis_token") : null
  const headers = new Headers(options.headers)
  if (!(typeof FormData !== "undefined" && options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json")
  }
  if (token) headers.set("Authorization", `Bearer ${token}`)
  const response = await fetch(`${API_URL}${path}`, {
    ...options, cache: "no-store",
    headers,
  })
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    if (response.status === 401 && token && typeof window !== "undefined") {
      sessionStorage.removeItem("aegis_token")
      window.dispatchEvent(new Event("aegis:unauthorized"))
    }
    const missingEndpoint = response.status === 404 && !body?.detail
    throw new Error(
      body?.detail ?? (missingEndpoint
        ? `Backend endpoint not found: ${path}. Verify NEXT_PUBLIC_API_URL and redeploy the current backend.`
        : `Request failed (${response.status})`),
    )
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

export type Run = { run_id: string; user_id?: number | null; question?: string; final_answer?: string | null; action?: "approve" | "correct" | "block" | "human_review" | null; risk_level?: "low" | "medium" | "high" | null; status: "running" | "completed" | "failed"; current_stage?: string; progress?: number; latency_ms?: number | null; created_at: string }
export type SourceReference = {
  source_document_id: string
  source_version_id: string
  source_sha256: string
  block_id: string
  source_unit_index: number
  source_page?: number | null
  worksheet?: string | null
  slide?: number | null
  row_start?: number | null
  row_end?: number | null
  bbox?: [number, number, number, number] | null
  coordinate_space?: string | null
  method?: string | null
  quality?: string | null
  ocr_confidence?: number | null
  review_status?: string | null
  reviewer_id?: number | null
  reviewed_at?: string | null
}
export type Citation = { chunk_id: string; document_id: string; document_title?: string | null; section_id?: string | null; page: number | null; document_version: string; source_document_id?: string | null; source_version?: string | null; source_page?: number | null; source_references?: SourceReference[]; document_status: string; effective_date?: string | null; excerpt: string; extraction?: Record<string, unknown> | null }
export type RunDetail = { run: Run; claims: Array<{ claim_id: string; claim_text: string; verdict: string; evidence_chunk_ids: string[]; citations?: Citation[] }>; events: Array<{ id: number; agent: string; event: string; details: Record<string, unknown> | null; created_at: string }> }
