"""Request and response models for the AEGIS AI API."""

from typing import List, Literal, Optional

from pydantic import BaseModel, Field, model_validator

from app.schemas.decision import FinalAction
from app.schemas.document_versions import SourceReference
from app.schemas.verification import (
    EvidenceExtractionProvenance,
    RiskLevel,
    SecurityFinding,
    Verdict,
)


class VerifyRequest(BaseModel):
    question: str = Field(min_length=1)
    draft_answer: str = Field(min_length=1)
    mode: Literal["multi_agent", "single_agent", "passthrough"] = "multi_agent"


class VerifyResponse(BaseModel):
    status: str
    message: str
    run_id: str | None = None


class CitationResponse(BaseModel):
    chunk_id: str
    document_id: str
    section_id: Optional[str] = None
    page: Optional[int] = None
    document_version: str
    document_title: Optional[str] = None
    document_status: str
    effective_date: Optional[str] = None
    excerpt: str
    source_document_id: Optional[str] = None
    source_version: Optional[str] = None
    source_page: Optional[int] = None
    source_references: List[SourceReference] = Field(default_factory=list)
    extraction: EvidenceExtractionProvenance | None = None


class ClaimDecisionResponse(BaseModel):
    claim_id: str
    verdict: Verdict
    explanation: str
    citations: List[CitationResponse] = Field(default_factory=list)


class VerificationSummaryResponse(BaseModel):
    overall_status: str
    total_claims: int
    supported_count: int
    contradicted_count: int
    insufficient_count: int
    claims: List[ClaimDecisionResponse] = Field(default_factory=list)


class SecuritySummaryResponse(BaseModel):
    overall_risk: RiskLevel
    recommended_action: str
    findings: List[SecurityFinding] = Field(default_factory=list)


class WorkflowResultResponse(BaseModel):
    """Frontend-safe result returned by the verification service."""

    run_id: str
    action: FinalAction
    decision_reason: str
    final_answer: Optional[str] = None
    verification: VerificationSummaryResponse
    security: SecuritySummaryResponse
    latency_ms: int
    llm_calls: int


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)


class ChatAcceptedResponse(BaseModel):
    run_id: str
    status: Literal["running"] = "running"


class ReviewResolutionRequest(BaseModel):
    decision: Literal["approve", "correct", "block"]
    notes: Optional[str] = Field(default=None, max_length=2000)
    corrected_answer: Optional[str] = Field(default=None, max_length=8000)

    @model_validator(mode="after")
    def correction_requires_answer(self):
        if self.decision == "correct" and not (self.corrected_answer or "").strip():
            raise ValueError("corrected_answer is required when decision is correct")
        return self
