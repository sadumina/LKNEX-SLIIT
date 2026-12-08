"""Typed API contracts for the document vault."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.schemas.auth import UserRole
from app.schemas.document_versions import SourceReference

AmendmentType = Literal["initial", "partial", "full_replacement"]
BusinessStatus = Literal[
    "STORAGE_PENDING", "PENDING_REVIEW", "APPROVED", "EFFECTIVE",
    "REJECTED", "SUPERSEDED", "FAILED",
]
BusinessDecision = Literal["approve", "reject"]
SectionDecisionValue = Literal["accepted", "rejected"]


class AmendmentSectionDecision(BaseModel):
    section_id: str = Field(min_length=1, max_length=200)
    decision: SectionDecisionValue
    comment: str | None = Field(default=None, max_length=4000)


class DocumentPermissionInput(BaseModel):
    principal_type: Literal["role", "user"]
    role: UserRole | None = None
    user_id: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def require_one_principal(self):
        if self.principal_type == "role":
            if self.role is None or self.user_id is not None:
                raise ValueError("role permissions require only a role")
        elif self.user_id is None or self.role is not None:
            raise ValueError("user permissions require only a user_id")
        return self


class PermissionUpdateRequest(BaseModel):
    permissions: list[DocumentPermissionInput] = Field(max_length=100)


class ReviewerGrantInput(BaseModel):
    user_id: int = Field(gt=0)
    version_id: str | None = Field(default=None, min_length=1, max_length=200)
    can_review_extraction: bool = False
    can_approve_business: bool = False

    @model_validator(mode="after")
    def require_capability(self):
        if not self.can_review_extraction and not self.can_approve_business:
            raise ValueError("at least one reviewer capability is required")
        return self


class ReviewerUpdateRequest(BaseModel):
    reviewers: list[ReviewerGrantInput] = Field(max_length=200)


class BusinessReviewRequest(BaseModel):
    decision: BusinessDecision
    revision: int = Field(ge=1)
    notes: str | None = Field(default=None, max_length=4000)
    section_decisions: list[AmendmentSectionDecision] = Field(default_factory=list, max_length=500)

    @model_validator(mode="after")
    def validate_review(self):
        if self.decision == "reject" and not (self.notes or "").strip():
            raise ValueError("notes are required when rejecting a version")
        section_ids = [item.section_id for item in self.section_decisions]
        if len(section_ids) != len(set(section_ids)):
            raise ValueError("section decisions must be unique")
        if self.decision == "reject" and self.section_decisions:
            raise ValueError("rejected versions cannot include section decisions")
        return self


class ActivationRequest(BaseModel):
    revision: int = Field(ge=1)


class VersionResponse(BaseModel):
    version_id: str
    document_id: str
    version_number: int
    base_version_id: str | None
    amendment_type: AmendmentType
    original_filename: str
    media_type: str
    size_bytes: int
    uploaded_by: int
    business_status: BusinessStatus
    extraction_status: str | None
    effective_date: date | None
    revision: int
    created_at: str
    updated_at: str


class DocumentResponse(BaseModel):
    document_id: str
    title: str
    owner_user_id: int
    created_at: str
    updated_at: str
    versions: list[VersionResponse] = Field(default_factory=list)


class DocumentListResponse(BaseModel):
    documents: list[DocumentResponse]


class UploadResponse(BaseModel):
    document_id: str
    version_id: str
    version_number: int
    business_status: BusinessStatus
    extraction_status: str | None
    revision: int


class PermissionResponse(BaseModel):
    principal_type: Literal["role", "user"]
    role: UserRole | None
    user_id: int | None
    granted_by: int
    granted_at: str


class ReviewerResponse(BaseModel):
    user_id: int
    version_id: str | None
    can_review_extraction: bool
    can_approve_business: bool
    granted_by: int
    granted_at: str


class ReviewQueueItem(VersionResponse):
    can_review_extraction: bool
    can_approve_business: bool


class ReviewQueueResponse(BaseModel):
    items: list[ReviewQueueItem]


class ReviewerCandidateResponse(BaseModel):
    user_id: int
    email: str
    role: Literal["hr_reviewer"] = "hr_reviewer"


class ReviewerAssignmentDocumentResponse(BaseModel):
    document_id: str
    title: str
    owner_user_id: int
    version_id: str
    version_number: int
    extraction_status: str | None
    reviewer_user_id: int | None = None
    reviewer_email: str | None = None


class ReviewerAssignmentOverviewResponse(BaseModel):
    reviewers: list[ReviewerCandidateResponse] = Field(default_factory=list)
    documents: list[ReviewerAssignmentDocumentResponse] = Field(default_factory=list)


class BulkReviewerAssignmentResponse(BaseModel):
    reviewer_user_id: int
    assigned_documents: int
    reassigned_documents: int = 0
    unchanged_documents: int = 0


class AmendmentChangeResponse(BaseModel):
    section_id: str
    change_type: Literal["added", "modified", "unchanged", "deleted"]
    original_text: str | None = None
    proposed_text: str | None = None
    original_source_references: list[SourceReference] = Field(default_factory=list)
    proposed_source_references: list[SourceReference] = Field(default_factory=list)
    required: bool


class ComparisonResponse(BaseModel):
    document_id: str
    version_id: str
    available: bool
    status: Literal[
        "INITIAL_VERSION_NO_COMPARISON_REQUIRED",
        "AMENDMENT_COMPARISON_READY",
        "COMPARISON_UNAVAILABLE",
    ]
    reason: str | None = None
    current_version_id: str | None = None
    revision: int | None = None
    changes: list[AmendmentChangeResponse] = Field(default_factory=list)


class AuditEventResponse(BaseModel):
    event_id: int
    document_id: str
    version_id: str | None
    actor_user_id: int | None
    event_type: str
    metadata: dict
    created_at: str
