import { API_URL, api } from "@/lib/api"
import type { DocumentComparison, DocumentReviewQueueItem, DocumentUploadInput, GovernanceDocument, ReviewDecision } from "@/types/document"

type UploadResult = {
  document: GovernanceDocument
  versionId: string
  version: string
  processingStatus: string
  persisted: true
}

async function fileToBase64(file: File): Promise<string> {
  const buffer = await file.arrayBuffer()
  let binary = ""
  const bytes = new Uint8Array(buffer)
  const batchSize = 0x8000
  for (let start = 0; start < bytes.length; start += batchSize) {
    binary += String.fromCharCode(...bytes.subarray(start, start + batchSize))
  }
  return window.btoa(binary)
}

export const documentService = {
  mode: "api" as const,
  backendApprovalAvailable: true,

  listDocuments() {
    return api<GovernanceDocument[]>("/api/documents")
  },

  getDocument(id: string) {
    return api<GovernanceDocument>(`/api/documents/${encodeURIComponent(id)}`)
  },

  listReviews() {
    return api<DocumentReviewQueueItem[]>("/api/documents/reviews")
  },

  claimReview(versionId: string) {
    return api<{ versionId: string; assignedReviewer: string }>(`/api/documents/versions/${encodeURIComponent(versionId)}/claim`, { method: "POST" })
  },

  async compareVersions(documentId: string) {
    try {
      return await api<DocumentComparison>(`/api/documents/${encodeURIComponent(documentId)}/comparison`)
    } catch (error) {
      if (error instanceof Error && error.message.includes("No proposed version")) return null
      throw error
    }
  },

  async upload(input: DocumentUploadInput, onProgress: (progress: number) => void): Promise<UploadResult> {
    onProgress(10)
    const contentBase64 = await fileToBase64(input.file)
    onProgress(35)
    const result = await api<UploadResult>("/api/documents", {
      method: "POST",
      body: JSON.stringify({
        filename: input.file.name,
        contentBase64,
        title: input.title,
        type: input.type,
        uploadKind: input.uploadKind,
        parentDocumentId: input.parentDocumentId,
        effectiveDate: input.effectiveDate,
        access: input.access,
      }),
    })
    onProgress(100)
    return result
  },

  decideChange(changeId: string, decision: Exclude<ReviewDecision, null>, comment?: string) {
    return api<{ changeId: string; decision: string }>(`/api/documents/changes/${encodeURIComponent(changeId)}/decision`, {
      method: "POST",
      body: JSON.stringify({ decision, comment: comment?.trim() || null }),
    })
  },

  approveVersion(versionId: string, notes?: string) {
    return api<{ documentId: string; versionId: string; status: string; indexedChunkCount: number }>(`/api/documents/versions/${encodeURIComponent(versionId)}/approve`, {
      method: "POST",
      body: JSON.stringify({ notes: notes?.trim() || null }),
    })
  },

  rejectVersion(versionId: string, notes?: string) {
    return api<{ documentId: string; versionId: string; status: string }>(`/api/documents/versions/${encodeURIComponent(versionId)}/reject`, {
      method: "POST",
      body: JSON.stringify({ notes: notes?.trim() || null }),
    })
  },

  downloadUrl(documentId: string) {
    return `${API_URL}/api/documents/${encodeURIComponent(documentId)}/download`
  },
}
