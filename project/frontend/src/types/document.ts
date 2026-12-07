export type DocumentStatus = "active" | "pending_review" | "superseded" | "rejected" | "processing"
export type DocumentType = "Document" | "Policy" | "Procedure" | "Handbook" | "Standard"
export type AccessLevel = "Owner/reviewer or explicitly granted readers"
export type ChangeType = "added" | "modified" | "removed" | "unchanged"
export type ReviewDecision = "accepted" | "rejected" | null

export type DocumentVersion = {
  id: string
  version: string
  status: "effective" | "proposed" | "superseded" | "rejected"
  uploadedAt: string
  effectiveDate: string | null
  reviewer?: string
  extractionQuality: number | null
  extractionStatus: string | null
}

export type GovernanceDocument = {
  id: string
  title: string
  type: DocumentType
  owner: string
  currentVersion: string
  updatedAt: string
  status: DocumentStatus
  access: AccessLevel
  extractionQuality: number | null
  canReview: boolean
  extractionAvailable: boolean
  description: string
  versions: DocumentVersion[]
}

export type DocumentChange = {
  id: string
  section: string
  type: ChangeType
  oldContent: string | null
  proposedContent: string | null
  summary: string
  required: boolean
  decision?: Exclude<ReviewDecision, null> | null
  comment?: string | null
  originalSourceReferences?: Array<Record<string, unknown>>
  proposedSourceReferences?: Array<Record<string, unknown>>
}

export type DocumentComparison = {
  documentId: string
  proposedVersionId: string
  currentVersion: string
  proposedVersion: string
  currentEffectiveDate: string | null
  proposedEffectiveDate: string | null
  partialAmendment: boolean
  qualityWarnings: string[]
  changes: DocumentChange[]
  revision: number
  initialVersion: boolean
  ready: boolean
  extraction: {
    version_id: string
    status: string
    revision: number
    finalized_at: string | null
    coverage_warnings: string[]
    blocks: Array<{
      block_id: string
      extracted_text: string
      corrected_text?: string | null
      review_status: string
      quality: string
      section?: string | null
    }>
    units: Array<{ location: { index: number }; quality: string }>
  } | null
}

export type DocumentUploadInput = {
  file: File
  title: string
  type: DocumentType
  uploadKind: "original" | "amendment"
  parentDocumentId?: string
  effectiveDate?: string
}
