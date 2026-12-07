"""Typed contracts for HR document governance APIs."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


def to_camel(value: str) -> str:
    first, *rest = value.split("_")
    return first + "".join(part.capitalize() for part in rest)


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


DocumentType = Literal["Policy", "Procedure", "Handbook", "Standard"]
AccessLevel = Literal["All employees", "HR only", "Managers and HR"]
UploadKind = Literal["original", "amendment"]
ChangeDecision = Literal["accepted", "rejected"]


class DocumentUploadRequest(CamelModel):
    filename: str = Field(min_length=1, max_length=255)
    content_base64: str = Field(min_length=1)
    title: str = Field(min_length=1, max_length=240)
    type: DocumentType
    upload_kind: UploadKind
    parent_document_id: str | None = None
    effective_date: date
    access: AccessLevel

    @field_validator("filename")
    @classmethod
    def safe_filename(cls, value: str) -> str:
        if value != value.replace("\\", "").replace("/", "") or value in (".", ".."):
            raise ValueError("filename must not contain a path")
        return value


class ChangeDecisionRequest(CamelModel):
    decision: ChangeDecision
    comment: str | None = Field(default=None, max_length=2000)


class VersionDecisionRequest(CamelModel):
    notes: str | None = Field(default=None, max_length=2000)
