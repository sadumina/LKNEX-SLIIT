import { API_URL, api } from "@/lib/api"
import type {
  DocumentComparison,
  DocumentStatus,
  DocumentUploadInput,
  GovernanceDocument,
  ReviewDecision,
} from "@/types/document"

type VaultVersion = {
  version_id: string
  document_id: string
  version_number: number
  amendment_type: "initial" | "partial" | "full_replacement"
  business_status: string
  extraction_status: string | null
  effective_date: string | null
  revision: number
  created_at: string
  updated_at: string
  can_review_extraction?: boolean
  can_approve_business?: boolean
}

type VaultDocument = {
  document_id: string
  title: string
  owner_user_id: number
  created_at: string
  updated_at: string
  versions: VaultVersion[]
}

type VaultComparison = {
  available: boolean
  status: string
  current_version_id: string | null
  revision: number | null
  changes: Array<{
    section_id: string
    change_type: "added" | "modified" | "unchanged" | "deleted"
    original_text: string | null
    proposed_text: string | null
    original_source_references: Array<Record<string, unknown>>
    proposed_source_references: Array<Record<string, unknown>>
    required: boolean
  }>
}

type ExtractionReview = NonNullable<DocumentComparison["extraction"]>

export type ReviewerCandidate = {
  user_id: number
  email: string
  role: "hr_reviewer"
}

export type ReviewerAssignmentDocument = {
  document_id: string
  title: string
  owner_user_id: number
  version_id: string
  version_number: number
  extraction_status: string | null
  reviewer_user_id: number | null
  reviewer_email: string | null
}

export type ReviewerAssignmentOverview = {
  reviewers: ReviewerCandidate[]
  documents: ReviewerAssignmentDocument[]
}

export type HrReviewerAccount = {
  id: number
  email: string
  role: "hr" | "hr_reviewer"
  reviewer_active: boolean
  assigned_by: string | null
  assigned_at: string | null
}

const encode = (value: string) => encodeURIComponent(value)
const downloadUrl = (documentId: string, versionId: string) =>
  `${API_URL}/api/documents/${encode(documentId)}/versions/${encode(versionId)}/download`

function mapStatus(status: string): DocumentStatus {
  if (status === "PENDING_REVIEW") return "pending_review"
  if (status === "EFFECTIVE") return "active"
  if (status === "SUPERSEDED") return "superseded"
  if (status === "REJECTED") return "rejected"
  return "processing"
}

function mapDocument(document: VaultDocument): GovernanceDocument {
  const active = document.versions.find((version) => version.business_status === "EFFECTIVE")
  const latest = document.versions[0]
  const status = active
    ? "active"
    : document.versions.some((version) => version.business_status === "PENDING_REVIEW")
      ? "pending_review"
      : latest
        ? mapStatus(latest.business_status)
        : "processing"
  return {
    id: document.document_id,
    title: document.title,
    type: "Document",
    owner: `User ${document.owner_user_id}`,
    currentVersion: String(active?.version_number ?? latest?.version_number ?? "—"),
    updatedAt: document.updated_at,
    status,
    access: "Owner/reviewer or explicitly granted readers",
    extractionQuality: null,
    canReview: false,
    extractionAvailable: document.versions.some((version) => Boolean(version.extraction_status)),
    description: "Stored in the authenticated document vault.",
    versions: document.versions.map((version) => ({
      id: version.version_id,
      version: String(version.version_number),
      status:
        version.business_status === "EFFECTIVE"
          ? "effective"
          : version.business_status === "PENDING_REVIEW" ||
              version.business_status === "APPROVED"
            ? "proposed"
            : version.business_status === "REJECTED"
              ? "rejected"
              : "superseded",
      uploadedAt: version.created_at,
      effectiveDate: version.effective_date,
      extractionQuality: null,
      extractionStatus: version.extraction_status,
    })),
  }
}

async function getVaultDocument(id: string): Promise<VaultDocument> {
  return api<VaultDocument>(`/api/documents/${encode(id)}`)
}

async function getExtraction(versionId: string): Promise<ExtractionReview> {
  return api<ExtractionReview>(`/api/document-extractions/${encode(versionId)}`)
}

function comparisonResult(
  document: VaultDocument,
  version: VaultVersion,
  extraction: ExtractionReview,
  comparison: VaultComparison | null,
): DocumentComparison {
  const active = document.versions.find((item) => item.version_id === version.version_id)
    ?.business_status === "EFFECTIVE"
    ? version
    : document.versions.find((item) => item.business_status === "EFFECTIVE")
  const initialVersion = version.amendment_type === "initial"
  const ready = extraction.status === "EXTRACTION_APPROVED" &&
    (initialVersion || comparison?.available === true)
  return {
    documentId: document.document_id,
    proposedVersionId: version.version_id,
    currentVersion: active ? String(active.version_number) : "No active version",
    proposedVersion: String(version.version_number),
    currentEffectiveDate: active?.effective_date ?? null,
    proposedEffectiveDate: version.effective_date,
    partialAmendment: version.amendment_type === "partial",
    qualityWarnings: extraction.coverage_warnings,
    changes: (comparison?.changes ?? []).map((change) => ({
      id: change.section_id,
      section: `Section ${change.section_id}`,
      type: change.change_type === "deleted" ? "removed" : change.change_type,
      oldContent: change.original_text,
      proposedContent: change.proposed_text,
      summary: `${change.change_type} section ${change.section_id}`,
      required: change.required,
      originalSourceReferences: change.original_source_references,
      proposedSourceReferences: change.proposed_source_references,
    })),
    revision: comparison?.revision ?? version.revision,
    initialVersion,
    ready,
    extraction,
  }
}

export const documentService = {
  mode: "api" as const,
  backendApprovalAvailable: true,

  getReviewerAssignmentOverview() {
    return api<ReviewerAssignmentOverview>(
      "/api/documents/reviewer-assignment-overview",
    )
  },

  listHrReviewerAccounts() {
    return api<HrReviewerAccount[]>("/api/admin/hr-reviewers")
  },

  setHrReviewerAccess(userId: number, active: boolean) {
    return api<HrReviewerAccount>(
      `/api/admin/hr-reviewers/${userId}`,
      { method: "PATCH", body: JSON.stringify({ active }) },
    )
  },

  assignAllPendingDocuments(reviewerUserId: number) {
    return api<{
      reviewer_user_id: number
      assigned_documents: number
      reassigned_documents: number
      unchanged_documents: number
    }>(
      `/api/documents/reviewer-assignments/${reviewerUserId}/pending`,
      { method: "POST" },
    )
  },

  assignReviewer(
    documentId: string,
    versionId: string,
    reviewerUserId: number,
  ) {
    return api(
      `/api/documents/${encode(documentId)}/reviewers`,
      {
        method: "PATCH",
        body: JSON.stringify({
          reviewers: [{
            user_id: reviewerUserId,
            version_id: versionId,
            can_review_extraction: true,
            can_approve_business: true,
          }],
        }),
      },
    )
  },

  removeReviewer(documentId: string) {
    return api(
      `/api/documents/${encode(documentId)}/reviewers`,
      { method: "PATCH", body: JSON.stringify({ reviewers: [] }) },
    )
  },

  async listAccessibleDocuments(): Promise<GovernanceDocument[]> {
    const result = await api<{ documents: VaultDocument[] }>("/api/documents")
    return result.documents
      .map(mapDocument)
      .filter((document) => document.versions.some((version) => version.status === "effective"))
  },

  async listDocuments(): Promise<GovernanceDocument[]> {
    const [result, queue] = await Promise.all([
      api<{ documents: VaultDocument[] }>("/api/documents"),
      api<{ items: VaultVersion[] }>("/api/documents/review-queue"),
    ])
    const documents = new Map(
      result.documents.map((document) => [document.document_id, document]),
    )
    const assignedIds = [...new Set(queue.items.map((version) => version.document_id))]
    await Promise.all(
      assignedIds
        .filter((documentId) => !documents.has(documentId))
        .map(async (documentId) => {
          documents.set(documentId, await getVaultDocument(documentId))
        }),
    )
    const queueByVersion = new Map(
      queue.items.map((version) => [version.version_id, version]),
    )
    return [...documents.values()].map((document) => {
      const mapped = mapDocument(document)
      const assigned = document.versions
        .filter((version) => version.business_status === "PENDING_REVIEW")
        .map((version) => queueByVersion.get(version.version_id))
        .find((version) => version !== undefined)
      return {
        ...mapped,
        canReview: assigned?.can_review_extraction === true,
        extractionAvailable: Boolean(assigned?.extraction_status),
      }
    })
  },

  async getDocument(id: string): Promise<GovernanceDocument> {
    return mapDocument(await getVaultDocument(id))
  },

  async compareVersions(documentId: string): Promise<DocumentComparison | null> {
    const document = await getVaultDocument(documentId)
    const proposed = document.versions.find(
      (version) => version.business_status === "PENDING_REVIEW",
    )
    if (!proposed) return null

    const extraction = await getExtraction(proposed.version_id)
    const comparison =
      extraction.status === "EXTRACTION_APPROVED"
        ? await api<VaultComparison>(
            `/api/documents/${encode(documentId)}/versions/${encode(proposed.version_id)}/comparison`,
          )
        : null
    return comparisonResult(document, proposed, extraction, comparison)
  },

  async upload(
    input: DocumentUploadInput,
    onProgress: (progress: number) => void,
  ): Promise<{ document: GovernanceDocument; versionId: string; version: string; processingStatus: string; persisted: true }> {
    onProgress(10)
    const form = new FormData()
    form.append("file", input.file)
    let result: { document_id: string; version_id: string; version_number: number; business_status: string }
    if (input.uploadKind === "original") {
      form.append("title", input.title)
      result = await api("/api/documents", { method: "POST", body: form })
    } else {
      if (!input.parentDocumentId) throw new Error("Select the active parent document.")
      const parent = await getVaultDocument(input.parentDocumentId)
      const active = parent.versions.find((version) => version.business_status === "EFFECTIVE")
      if (!active) throw new Error("The selected document has no active version.")
      form.append("base_version_id", active.version_id)
      form.append("amendment_type", "partial")
      if (input.effectiveDate) form.append("effective_date", input.effectiveDate)
      result = await api(`/api/documents/${encode(input.parentDocumentId)}/versions`, {
        method: "POST",
        body: form,
      })
    }
    onProgress(100)
    const document = await getVaultDocument(result.document_id)
    return {
      document: mapDocument(document),
      versionId: result.version_id,
      version: String(result.version_number),
      processingStatus: result.business_status,
      persisted: true,
    }
  },

  async approveExtractionBlock(versionId: string, blockId: string, revision: number) {
    return api<ExtractionReview>(
      `/api/document-extractions/${encode(versionId)}/blocks/${encode(blockId)}`,
      {
        method: "PATCH",
        body: JSON.stringify({ action: "approve", revision }),
      },
    )
  },

  async approveRemaining(versionId: string, revision: number) {
    return api<ExtractionReview>(
      `/api/document-extractions/${encode(versionId)}/approve-remaining`,
      { method: "POST", body: JSON.stringify({ revision }) },
    )
  },

  async finalizeExtraction(versionId: string, revision: number) {
    return api<ExtractionReview>(
      `/api/document-extractions/${encode(versionId)}/finalize`,
      { method: "POST", body: JSON.stringify({ revision }) },
    )
  },

  reviewVersion(
    documentId: string,
    versionId: string,
    revision: number,
    decisions: Record<string, ReviewDecision>,
    comments: Record<string, string>,
    notes: string,
    decision: "approve" | "reject",
  ) {
    return api<VaultVersion>(
      `/api/documents/${encode(documentId)}/versions/${encode(versionId)}/review`,
      {
        method: "POST",
        body: JSON.stringify({
          decision,
          revision,
          notes: notes.trim() || null,
          section_decisions:
            decision === "approve"
              ? Object.entries(decisions)
                  .filter((entry): entry is [string, Exclude<ReviewDecision, null>] => entry[1] !== null)
                  .map(([section_id, sectionDecision]) => ({
                    section_id,
                    decision: sectionDecision,
                    comment: comments[section_id]?.trim() || null,
                  }))
              : [],
        }),
      },
    )
  },

  downloadUrl,

  async downloadOriginal(documentId: string, versionId: string) {
    const token = sessionStorage.getItem("aegis_token")
    const response = await fetch(downloadUrl(documentId, versionId), {
      cache: "no-store",
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    })
    if (!response.ok) {
      const body = await response.json().catch(() => null)
      throw new Error(body?.detail ?? `Download failed (${response.status})`)
    }
    const blob = await response.blob()
    const objectUrl = URL.createObjectURL(blob)
    const anchor = window.document.createElement("a")
    anchor.href = objectUrl
    anchor.download = ""
    anchor.click()
    URL.revokeObjectURL(objectUrl)
  },
}
