export type DocumentStatus = "active" | "pending_review" | "superseded" | "processing"
export type DocumentType = "Policy" | "Procedure" | "Handbook" | "Standard"
export type AccessLevel = "All employees" | "HR only" | "Managers and HR"
export type ChangeType = "added" | "modified" | "removed" | "unchanged"
export type ReviewDecision = "accepted" | "rejected" | null

export type DocumentVersion = {
  id: string
  version: string
  status: "effective" | "proposed" | "superseded"
  uploadedAt: string
  effectiveDate: string
  reviewer?: string
  assignedReviewer?: string | null
  uploadedBy?: string
  extractionQuality: number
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
  extractionQuality: number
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
}

export type DocumentComparison = {
  documentId: string
  proposedVersionId: string
  currentVersion: string
  proposedVersion: string
  currentEffectiveDate: string
  proposedEffectiveDate: string
  partialAmendment: boolean
  qualityWarnings: string[]
  uploadedBy: string
  assignedReviewer: string | null
  changes: DocumentChange[]
}

export type DocumentReviewQueueItem = {
  documentId: string
  versionId: string
  title: string
  version: string
  uploadedBy: string
  assignedReviewer: string | null
  uploadedAt: string
  effectiveDate: string
  status: string
}

export type DocumentUploadInput = {
  file: File
  title: string
  type: DocumentType
  uploadKind: "original" | "amendment"
  parentDocumentId?: string
  effectiveDate: string
  access: AccessLevel
}
