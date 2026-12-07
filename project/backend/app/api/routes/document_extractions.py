"""Scoped HR review API for immutable vault document versions."""

import hashlib
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Protocol
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Path as PathParam, Request, Response

from app.api.dependencies import require_account
from app.database import db
from app.document_extraction.extractor import preview_page, read_original
from app.document_extraction.formats import ExtractionError
from app.document_extraction.models import (
    BlockReviewCommand,
    ExtractionResult,
    ReviewCommand,
    ReviewEvent,
)
from app.document_extraction.service import (
    ExtractionService,
    InvalidReview,
    ReviewConflict,
    ReviewNotFound,
)
from app.schemas.auth import RegisteredUser

router = APIRouter(prefix="/api/document-extractions", tags=["document-extraction"])
_PRIVATE = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}


@dataclass(frozen=True)
class ReviewSource:
    path: Path
    filename: str


class ReviewVault(Protocol):
    def review_source(self, account: RegisteredUser, document_id: str, version_id: str) -> ReviewSource | None:
        """Return an immutable original only if current review scope permits it."""


@dataclass
class ScopedReview:
    service: ExtractionService
    version_id: str
    account: RegisteredUser
    vault: ReviewVault
    source: ReviewSource

    def apply(self, command: ReviewCommand, action: str, block_id: str | None = None) -> ExtractionResult:
        try:
            return self.service.review(
                self.version_id, self.account, command, action, block_id,
                authorize=lambda account, document_id, version_id: (
                    self.vault.review_source(account, document_id, version_id) == self.source
                ),
            )
        except ReviewNotFound:
            raise HTTPException(404, "document_extraction_unavailable") from None
        except (ReviewConflict, InvalidReview) as exc:
            raise HTTPException(409 if isinstance(exc, ReviewConflict) else 422, str(exc)) from None

    def original(self) -> tuple[bytes, ExtractionResult]:
        result = self.service.get_reviewable_content(self.version_id)
        try:
            data = read_original(self.source.path)
        except (ExtractionError, OSError):
            raise HTTPException(404, "original_unavailable") from None
        if result.source_sha256 != hashlib.sha256(data).hexdigest():
            raise HTTPException(409, "original_fingerprint_unconfirmed")
        return data, result


def scoped_review(
    version_id: Annotated[str, PathParam(min_length=1, max_length=200)],
    request: Request,
    response: Response,
    account: Annotated[RegisteredUser, Depends(require_account)],
    connection: Annotated[sqlite3.Connection, Depends(db.get_db)],
) -> ScopedReview:
    current_role = db.current_account_role(connection, account.id)
    if current_role != account.role or current_role not in {"hr", "hr_reviewer"}:
        raise HTTPException(403, "hr_role_required")
    service = ExtractionService(connection)
    vault: ReviewVault | None = getattr(request.app.state, "document_extraction_vault", None)
    document_id = service.document_id_for(version_id) if vault else None
    source = vault.review_source(account, document_id, version_id) if vault and document_id else None
    if source is None or vault is None:
        raise HTTPException(404, "document_extraction_unavailable", headers=_PRIVATE)
    response.headers.update(_PRIVATE)
    return ScopedReview(service, version_id, account, vault, source)


Scope = Annotated[ScopedReview, Depends(scoped_review)]


@router.get("/{version_id}")
def get_extraction(scope: Scope) -> ExtractionResult:
    return scope.service.get_reviewable_content(scope.version_id)


@router.get("/{version_id}/events")
def get_events(scope: Scope) -> list[ReviewEvent]:
    return scope.service.get_review_events(scope.version_id)


@router.get("/{version_id}/original", response_class=Response, responses={
    200: {"content": {"application/octet-stream": {"schema": {"type": "string", "format": "binary"}}}},
})
def get_original(scope: Scope) -> Response:
    data, _ = scope.original()
    filename = quote(scope.source.filename[:255], safe="")
    return Response(data, media_type="application/octet-stream", headers={
        **_PRIVATE, "Content-Disposition": f"attachment; filename*=UTF-8''{filename}",
        "Content-Security-Policy": "sandbox",
    })


@router.get("/{version_id}/pages/{page}", response_class=Response, responses={
    200: {"content": {"image/png": {"schema": {"type": "string", "format": "binary"}}}},
})
def get_page_preview(scope: Scope, page: Annotated[int, PathParam(ge=1, le=120)]) -> Response:
    data, result = scope.original()
    if result.format not in {"pdf", "png", "jpeg", "tiff", "bmp", "webp"}:
        raise HTTPException(404, "page_preview_unavailable")
    try:
        preview = preview_page(data, result.format, page)
    except (ExtractionError, OSError):
        raise HTTPException(404, "page_preview_unavailable") from None
    return Response(preview, media_type="image/png", headers=_PRIVATE)


@router.patch("/{version_id}/blocks/{block_id}")
def review_block(scope: Scope, block_id: Annotated[str, PathParam(max_length=32)],
                 command: BlockReviewCommand) -> ExtractionResult:
    return scope.apply(command, command.action, block_id)


@router.post("/{version_id}/approve-remaining")
def approve_remaining(scope: Scope, command: ReviewCommand) -> ExtractionResult:
    return scope.apply(command, "approve_remaining")


@router.post("/{version_id}/reject")
def reject_extraction(scope: Scope, command: ReviewCommand) -> ExtractionResult:
    return scope.apply(command, "reject_extraction")


@router.post("/{version_id}/finalize")
def finalize(scope: Scope, command: ReviewCommand) -> ExtractionResult:
    return scope.apply(command, "finalize")
