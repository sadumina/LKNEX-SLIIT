"""Typed contracts for extraction, review, and version publication."""

from typing import Literal

from pydantic import BaseModel, Field

Quality = Literal[
    "HIGH_QUALITY", "REVIEW_REQUIRED", "LOW_QUALITY",
    "PARTIALLY_EXTRACTED", "FAILED", "UNSUPPORTED",
]
Lifecycle = Literal[
    "UPLOADED", "EXTRACTING", "PENDING_EXTRACTION_REVIEW", "PARTIALLY_APPROVED",
    "EXTRACTION_APPROVED", "EXTRACTION_REJECTED", "EXTRACTION_FAILED",
]
ReviewStatus = Literal["PENDING", "CORRECTED", "APPROVED", "REJECTED"]


class SourceLocation(BaseModel):
    index: int = Field(ge=1)
    page: int | None = None
    worksheet: str | None = None
    slide: int | None = None
    row_start: int | None = None
    row_end: int | None = None


class SourceUnit(BaseModel):
    location: SourceLocation
    methods: list[str] = Field(default_factory=list)
    quality: Quality = "FAILED"
    warnings: list[str] = Field(default_factory=list)
    text_characters: int = 0
    source_width: float | None = None
    source_height: float | None = None
    invalid_character_ratio: float | None = None
    ocr_confidence: float | None = Field(default=None, ge=0, le=100)
    missing_content: bool = False


class BlockSource(BaseModel):
    block_id: str
    document_id: str
    version_id: str
    location: SourceLocation
    section: str | None = None
    content_type: str
    method: str
    ocr_confidence: float | None = Field(default=None, ge=0, le=100)
    bbox: tuple[float, float, float, float] | None = None
    coordinate_space: Literal["pdf_points", "ocr_pixels"] | None = None
    quality: Quality = "HIGH_QUALITY"
    warnings: list[str] = Field(default_factory=list)


class ExtractedBlock(BlockSource):
    extracted_text: str
    review_status: ReviewStatus = "PENDING"
    corrected_text: str | None = None
    reviewer_id: int | None = None
    reviewed_at: str | None = None
    comment: str | None = None

    @property
    def effective_text(self) -> str:
        return self.corrected_text if self.corrected_text is not None else self.extracted_text


class ExtractionResult(BaseModel):
    document_id: str
    version_id: str
    format: str | None = None
    status: Lifecycle = "UPLOADED"
    quality: Quality = "REVIEW_REQUIRED"
    blocks: list[ExtractedBlock] = Field(default_factory=list)
    units: list[SourceUnit] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    coverage_warnings: list[str] = Field(default_factory=list)
    source_sha256: str | None = None
    elapsed_ms: int = 0
    revision: int = 0
    finalized_at: str | None = None


class ReviewCommand(BaseModel):
    revision: int = Field(ge=0)
    comment: str | None = Field(default=None, max_length=4000)


class BlockReviewCommand(ReviewCommand):
    action: Literal["approve", "reject", "correct"]
    corrected_text: str | None = Field(default=None, max_length=16000)


class ReviewEvent(BaseModel):
    revision: int
    action: str
    reviewer_id: int
    timestamp: str
    block_ids: list[str]
    comment: str | None = None
    corrected_text: str | None = None


class ApprovedBlock(BlockSource):
    text: str
    review_status: Literal["APPROVED"] = "APPROVED"
    reviewer_id: int
    reviewed_at: str


class ApprovedContent(BaseModel):
    document_id: str
    version_id: str
    source_sha256: str
    coverage_warnings: list[str]
    blocks: list[ApprovedBlock]

    @property
    def text(self) -> str:
        return "\n\n".join(block.text for block in self.blocks)


class ActiveVersion(BaseModel):
    document_id: str
    version_id: str
    title: str
    source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    effective_date: str | None = None
