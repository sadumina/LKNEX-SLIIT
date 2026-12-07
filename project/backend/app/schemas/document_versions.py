"""Typed models for effective document sections and their source locations."""

from pydantic import BaseModel, ConfigDict, Field, model_validator


class SourceReference(BaseModel):
    """A reference to the immutable block that supplied section content."""

    model_config = ConfigDict(extra="forbid")

    source_document_id: str = Field(min_length=1)
    source_version_id: str = Field(min_length=1)
    source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    block_id: str = Field(min_length=1)
    source_unit_index: int = Field(ge=1)
    source_page: int | None = Field(default=None, ge=1)
    worksheet: str | None = None
    slide: int | None = Field(default=None, ge=1)
    row_start: int | None = Field(default=None, ge=1)
    row_end: int | None = Field(default=None, ge=1)
    bbox: tuple[float, float, float, float] | None = None
    coordinate_space: str | None = None
    method: str | None = None
    quality: str | None = None
    ocr_confidence: float | None = None
    review_status: str | None = None
    reviewer_id: int | None = Field(default=None, ge=1)
    reviewed_at: str | None = None

    @model_validator(mode="after")
    def validate_row_range(self) -> "SourceReference":
        if (self.row_start is None) != (self.row_end is None):
            raise ValueError("row_start and row_end must be supplied together")
        if (
            self.row_start is not None
            and self.row_end is not None
            and self.row_end < self.row_start
        ):
            raise ValueError("row_end must not precede row_start")
        return self


class EffectiveSection(BaseModel):
    """Resolved section text with all source blocks that contributed to it."""

    model_config = ConfigDict(extra="forbid")

    section_id: str = Field(min_length=1)
    text: str = Field(min_length=1)
    source_references: list[SourceReference] = Field(min_length=1)
