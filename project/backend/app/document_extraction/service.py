"""Durable extraction state, HR review transitions, and managed evidence export."""

import sqlite3
import time
from collections.abc import Callable
from pathlib import Path

from app.agents.security_assessment import SecurityAssessmentAgent
from app.database import db
from app.database.db import utc_now
from app.schemas.auth import RegisteredUser
from app.schemas.verification import EvidenceChunk, EvidenceExtractionProvenance, RiskLevel

from .extractor import WORKER_TIMEOUT, extract_document
from .models import (
    ActiveVersion,
    ApprovedBlock,
    ApprovedContent,
    BlockReviewCommand,
    ExtractionResult,
    ReviewCommand,
    ReviewEvent,
)

_FINAL = {"PARTIALLY_APPROVED", "EXTRACTION_APPROVED", "EXTRACTION_REJECTED"}
_APPROVED = {"PARTIALLY_APPROVED", "EXTRACTION_APPROVED"}
_SCHEMA = """
CREATE TABLE IF NOT EXISTS document_extractions (
    version_id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL,
    status TEXT NOT NULL,
    revision INTEGER NOT NULL,
    lease_until INTEGER,
    payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS document_extraction_events (
    version_id TEXT NOT NULL REFERENCES document_extractions(version_id),
    revision INTEGER NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (version_id, revision)
);
"""


class ReviewConflict(Exception):
    pass


class ReviewNotFound(Exception):
    pass


class InvalidReview(Exception):
    pass


def init_extraction_db(connection: sqlite3.Connection) -> None:
    connection.executescript(_SCHEMA)


class ExtractionService:
    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection

    def document_id_for(self, version_id: str) -> str | None:
        row = self.connection.execute(
            "SELECT document_id FROM document_extractions WHERE version_id = ?", (version_id,)
        ).fetchone()
        return row[0] if row else None

    def get_extraction_result(self, version_id: str) -> ExtractionResult | None:
        """Read one version for trusted internal callers that already checked scope."""
        row = self.connection.execute(
            "SELECT payload FROM document_extractions WHERE version_id = ?", (version_id,)
        ).fetchone()
        return ExtractionResult.model_validate_json(row[0]) if row else None

    def get_reviewable_content(self, version_id: str) -> ExtractionResult:
        result = self.get_extraction_result(version_id)
        if result is None:
            raise ReviewNotFound
        return result

    def get_review_events(self, version_id: str) -> list[ReviewEvent]:
        return [
            ReviewEvent.model_validate_json(row[0]) for row in self.connection.execute(
                "SELECT payload FROM document_extraction_events WHERE version_id = ? ORDER BY revision",
                (version_id,),
            )
        ]

    def _save(self, result: ExtractionResult, lease_until: int | None = None) -> None:
        self.connection.execute(
            """INSERT INTO document_extractions(version_id, document_id, status, revision, lease_until, payload)
               VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT(version_id) DO UPDATE SET status = excluded.status,
                   revision = excluded.revision, lease_until = excluded.lease_until, payload = excluded.payload""",
            (result.version_id, result.document_id, result.status, result.revision,
             lease_until, result.model_dump_json()),
        )

    def extract_document(self, file_path: Path | str, document_id: str, version_id: str, *,
                         mime_type: str | None = None, filename: str | None = None) -> ExtractionResult:
        """Claim a version for parsing. Only failed or expired runs can be retried."""
        if any(not key.strip() or len(key) > 200 or "\x00" in key for key in (document_id, version_id)):
            raise ValueError("Invalid document or version identifier")
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            existing = self.get_extraction_result(version_id)
            now = int(time.time())
            if existing:
                if existing.document_id != document_id:
                    raise ReviewConflict("version_belongs_to_another_document")
                lease = self.connection.execute(
                    "SELECT lease_until FROM document_extractions WHERE version_id = ?", (version_id,)
                ).fetchone()[0]
                if existing.status != "EXTRACTION_FAILED" and not (lease is not None and lease <= now):
                    return existing
            revision = existing.revision + 1 if existing else 1
            processing = ExtractionResult(
                document_id=document_id, version_id=version_id, status="EXTRACTING", revision=revision,
                source_sha256=existing.source_sha256 if existing else None,
            )
            self._save(processing, now + WORKER_TIMEOUT + 20)

        result = extract_document(file_path, document_id, version_id, mime_type=mime_type, filename=filename)
        if processing.source_sha256 and result.source_sha256 != processing.source_sha256:
            result = processing.model_copy(update={
                "status": "EXTRACTION_FAILED", "quality": "FAILED",
                "warnings": ["immutable_source_unavailable_or_changed"],
                "coverage_warnings": ["immutable_source_unavailable_or_changed"],
                "elapsed_ms": result.elapsed_ms,
            })
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            current = self.get_reviewable_content(version_id)
            if current.revision != revision:
                return current
            result.revision = revision + 1
            self._save(result)
            return result

    def review(self, version_id: str, reviewer: RegisteredUser, command: ReviewCommand,
               action: str, block_id: str | None = None, *,
               authorize: Callable[[RegisteredUser, str, str], bool]) -> ExtractionResult:
        # Trusted callers must supply the same record-level policy as the review API.
        current_role = db.current_account_role(self.connection, reviewer.id)
        if current_role != reviewer.role or current_role not in {"hr", "hr_reviewer"}:
            raise PermissionError("hr_role_required")
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            document_id = self.document_id_for(version_id)
            if document_id is None or not authorize(reviewer, document_id, version_id):
                raise ReviewNotFound
            result = self.get_reviewable_content(version_id)
            if (result.finalized_at or result.revision != command.revision
                or result.status not in {"PENDING_EXTRACTION_REVIEW", "PARTIALLY_APPROVED", "EXTRACTION_FAILED"}):
                raise ReviewConflict("review_closed_or_revision_changed")
            if result.status == "EXTRACTION_FAILED" and action != "reject_extraction":
                raise ReviewConflict("failed_extraction_requires_rejection_or_retry")
            comment = command.comment.strip() if command.comment else None
            proposal = None
            now = utc_now()
            if action in {"reject", "reject_extraction"} and not comment:
                raise InvalidReview("rejection_comment_required")

            affected = []
            if action in {"approve", "reject", "correct"} and isinstance(command, BlockReviewCommand):
                if action != command.action or (action != "correct" and command.corrected_text is not None):
                    raise InvalidReview("use_correct_action_to_submit_text")
                block = next((item for item in result.blocks if item.block_id == block_id), None)
                if block is None:
                    raise ReviewNotFound
                affected = [block]
                if action == "correct":
                    proposal = (command.corrected_text or "").strip()
                    if not proposal or "\x00" in proposal:
                        raise InvalidReview("corrected_text_required")
                    block.corrected_text = proposal
            elif action == "approve_remaining":
                eligible = {unit.location.index for unit in result.units if unit.quality == "HIGH_QUALITY"}
                affected = [
                    block for block in result.blocks
                    if block.review_status == "PENDING" and block.quality == "HIGH_QUALITY"
                    and block.location.index in eligible
                ]
                if not affected:
                    raise ReviewConflict("no_high_quality_pending_blocks")
            elif action == "reject_extraction":
                affected = result.blocks
            elif action == "finalize":
                if any(block.review_status in {"PENDING", "CORRECTED"} for block in result.blocks):
                    raise ReviewConflict("unresolved_blocks")
            else:
                raise InvalidReview("invalid_review_action")

            if affected:
                new_status = {
                    "approve": "APPROVED", "reject": "REJECTED", "correct": "CORRECTED",
                    "approve_remaining": "APPROVED", "reject_extraction": "REJECTED",
                }[action]
                for block in affected:
                    block.review_status = new_status
                    block.reviewer_id = reviewer.id
                    block.reviewed_at = now
                    block.comment = comment

            approved = sum(block.review_status == "APPROVED" for block in result.blocks)
            rejected = sum(block.review_status == "REJECTED" for block in result.blocks)
            result.coverage_warnings = [
                warning for warning in result.coverage_warnings if not warning.startswith("rejected_blocks:")
            ]
            if rejected:
                result.coverage_warnings.append(f"rejected_blocks:{rejected}")
            if action in {"finalize", "reject_extraction"}:
                result.finalized_at = now
                if not approved:
                    result.status = "EXTRACTION_REJECTED"
                elif result.coverage_warnings:
                    result.status = "PARTIALLY_APPROVED"
                else:
                    result.status = "EXTRACTION_APPROVED"
            else:
                result.status = "PARTIALLY_APPROVED" if approved else "PENDING_EXTRACTION_REVIEW"

            result.revision += 1
            event = ReviewEvent(
                revision=result.revision, action=action, reviewer_id=reviewer.id, timestamp=now,
                block_ids=[block.block_id for block in affected], comment=comment, corrected_text=proposal,
            )
            self._save(result)
            self.connection.execute(
                "INSERT INTO document_extraction_events(version_id, revision, payload) VALUES (?, ?, ?)",
                (version_id, event.revision, event.model_dump_json()),
            )
            return result

    def get_approved_content(self, version_id: str) -> ApprovedContent | None:
        """Extraction-only handoff to version management after finalization."""
        result = self.get_extraction_result(version_id)
        if result is None or not result.finalized_at or result.status not in _APPROVED or not result.source_sha256:
            return None
        return ApprovedContent(
            document_id=result.document_id, version_id=result.version_id,
            source_sha256=result.source_sha256, coverage_warnings=result.coverage_warnings,
            blocks=[
                ApprovedBlock(
                    **block.model_dump(include=ApprovedBlock.model_fields.keys() - {"text"}),
                    text=block.effective_text,
                )
                for block in result.blocks if block.review_status == "APPROVED"
            ],
        )

    def get_evidence(self, version_id: str, account: RegisteredUser, active_version: Callable[
        [RegisteredUser, str, str], ActiveVersion | None
    ]) -> tuple[list[EvidenceChunk], list[str]]:
        """Export only authorized, currently active, complete and validated content."""
        document_id = self.document_id_for(version_id)
        if not document_id:
            return [], []
        activation = active_version(account, document_id, version_id)
        if not activation or (activation.document_id, activation.version_id) != (document_id, version_id):
            return [], []
        result = self.get_extraction_result(version_id)
        if result is None or not result.finalized_at:
            return [], ["extraction_not_validated"]
        if result.coverage_warnings:
            return [], result.coverage_warnings
        content = self.get_approved_content(version_id)
        if content is None:
            return [], ["extraction_not_approved"]
        if activation.source_sha256 != content.source_sha256:
            return [], ["active_source_fingerprint_mismatch"]
        chunks = [
            EvidenceChunk(
                chunk_id=block.block_id, document_id=content.document_id, doc_title=activation.title,
                document_version=content.version_id, document_status="ACTIVE",
                effective_date=activation.effective_date, text=block.text,
                page=block.location.page or block.location.index,
                section_id=block.section or block.location.worksheet,
                extraction=EvidenceExtractionProvenance(
                    source_sha256=content.source_sha256, source_unit=block.location.index,
                    worksheet=block.location.worksheet, slide=block.location.slide,
                    row_start=block.location.row_start, row_end=block.location.row_end,
                    method=block.method, quality=block.quality, ocr_confidence=block.ocr_confidence,
                    bbox=block.bbox, coordinate_space=block.coordinate_space,
                    review_status=block.review_status, reviewed_at=block.reviewed_at,
                ),
            ) for block in content.blocks
        ]
        scan_targets = [
            chunk.model_copy(update={"text": "\n".join(
                value for value in (chunk.document_id, chunk.doc_title, chunk.section_id, chunk.text) if value
            )}) for chunk in chunks
        ]
        assessment = SecurityAssessmentAgent().assess("", scan_targets)
        if assessment.overall_risk != RiskLevel.LOW:
            return [], ["document_security_review_required"]
        return chunks, []
