# Purpose of this file is to define the models for policy decisions and the final verification result

"""Deterministic decision and workflow-control contracts."""

from enum import Enum
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, model_validator

from app.schemas.verification import Claim


class FinalAction(str, Enum):
    """Only actions that the deterministic Policy Engine may select."""

    APPROVE = "approve"
    CORRECT = "correct"
    BLOCK = "block"
    HUMAN_REVIEW = "human_review"


class AccessDecision(BaseModel):
    """Pre-retrieval authorization result containing metadata only."""

    allowed: bool = True
    reason_code: Literal["allowed", "access_denied"] = "allowed"
    resource_classification: Optional[str] = None
    required_roles: List[str] = Field(default_factory=list)
    restricted_records_retrieved: int = Field(default=0, ge=0)


class PolicyDecision(BaseModel):
    """Typed output produced by the deterministic Policy Decision Engine."""

    action: FinalAction
    reason: str = Field(..., min_length=1)
    reason_code: str = Field(default="policy_result", min_length=1)
    required_roles: List[str] = Field(default_factory=list)
    requires_human_review: bool = False


class WorkflowError(BaseModel):
    """Safe error information used by the Supervisor for retry routing."""

    node: str = Field(..., min_length=1)
    message: str = Field(..., min_length=1)
    retryable: bool = False
    attempts: int = Field(default=1, ge=1)


class CorrectionStatus(BaseModel):
    """Bounded correction-loop state."""

    attempts: int = Field(default=0, ge=0)
    max_attempts: int = Field(default=1, ge=1)

    @model_validator(mode="after")
    def attempts_must_not_exceed_limit(self):
        if self.attempts > self.max_attempts:
            raise ValueError("correction attempts cannot exceed max_attempts")
        return self

    @property
    def can_retry(self) -> bool:
        return self.attempts < self.max_attempts


class CorrectionResult(BaseModel):
    """Evidence-grounded replacement answer and its atomic claims."""

    corrected_answer: str = Field(..., min_length=1)
    corrected_claims: List[Claim] = Field(..., min_length=1)
    source_chunk_ids: List[str] = Field(default_factory=list)
