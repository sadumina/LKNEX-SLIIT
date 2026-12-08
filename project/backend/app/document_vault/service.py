"""Document vault authorization, lifecycle, persistence, and extraction integration."""

import json
import sqlite3
import time
import uuid
from datetime import date, datetime, timezone
from typing import BinaryIO

from app.database import db
from app.document_extraction.models import ActiveVersion, ApprovedContent, ExtractionResult
from app.document_extraction.service import ExtractionService, init_extraction_db
from app.knowledge_base.extraction_adapter import approved_content_to_sections
from app.schemas.document_versions import EffectiveSection
from app.schemas.auth import RegisteredUser
from app.schemas.verification import (
    EvidenceChunk,
    EvidenceExtractionProvenance,
    RiskLevel,
)
from app.agents.security_assessment import SecurityAssessmentAgent
from app.services.amendment_resolution import (
    AmendmentAccessPolicy,
    AmendmentActivationPolicy,
    AmendmentResolutionService,
    CurrentEffectiveDocument,
    CurrentEffectiveDocumentProvider,
    ExtractionServiceApprovedContentProvider,
    GovernedVersionMetadata,
)

from . import repository
from .models import (
    AuditEventResponse,
    AmendmentChangeResponse,
    BusinessReviewRequest,
    ComparisonResponse,
    DocumentPermissionInput,
    DocumentResponse,
    PermissionResponse,
    ReviewerGrantInput,
    ReviewerAssignmentDocumentResponse,
    ReviewerAssignmentOverviewResponse,
    BulkReviewerAssignmentResponse,
    ReviewerCandidateResponse,
    ReviewQueueItem,
    ReviewerResponse,
    UploadResponse,
    VersionResponse,
)
from .storage import (
    DocumentStorage,
    StagedUpload,
    UnsafeStorage,
    display_filename,
)


class VaultNotFound(Exception):
    pass


class VaultForbidden(Exception):
    pass


class VaultConflict(Exception):
    pass


class VaultUnprocessable(Exception):
    pass


class VaultIntegrityError(Exception):
    pass


class _VaultAmendmentAccessPolicy(AmendmentAccessPolicy):
    def __init__(self, vault: "DocumentVaultService"):
        self.vault = vault

    def is_authorized(
        self,
        connection: sqlite3.Connection,
        account: RegisteredUser,
        document_id: str,
        parent_version_id: str,
        amendment_version_id: str,
    ) -> bool:
        self.vault._require_reviewer(
            account, document_id, amendment_version_id, "can_approve_business"
        )
        return repository.VaultVersionAuthority().current_version_id(
            connection, document_id
        ) == parent_version_id


class _VaultCurrentEffectiveDocumentProvider(CurrentEffectiveDocumentProvider):
    def __init__(self, vault: "DocumentVaultService"):
        self.vault = vault

    def get_current_effective_document(
        self,
        connection: sqlite3.Connection,
        document_id: str,
        version_id: str,
    ) -> CurrentEffectiveDocument | None:
        if repository.VaultVersionAuthority().current_version_id(
            connection, document_id
        ) != version_id:
            return None
        sections = repository.load_effective_sections(connection, version_id)
        if sections is None:
            return None
        return CurrentEffectiveDocument(
            document_id=document_id, version_id=version_id, sections=sections
        )


class _VaultAmendmentActivationPolicy(AmendmentActivationPolicy):
    def __init__(self, vault: "DocumentVaultService"):
        self.vault = vault

    def may_prepare_activation(
        self,
        connection: sqlite3.Connection,
        account: RegisteredUser,
        document_id: str,
        parent_version_id: str,
        amendment_version_id: str,
        approved_sections: list[str],
        deleted_sections: list[str],
    ) -> bool:
        self.vault._require_reviewer(
            account, document_id, amendment_version_id, "can_approve_business"
        )
        row = self.vault._version_row(document_id, amendment_version_id)
        self.vault._validate_base_is_current(row)
        if row["base_version_id"] != parent_version_id:
            return False
        return True


class DocumentVaultService:
    def __init__(
        self,
        connection: sqlite3.Connection,
        storage: DocumentStorage | None = None,
        connection_factory=None,
    ):
        self.connection = connection
        self.storage = storage or DocumentStorage()
        self.connection_factory = connection_factory or db.connect
        self.amendment_resolver = AmendmentResolutionService(
            access_policy=_VaultAmendmentAccessPolicy(self),
            current_document_provider=_VaultCurrentEffectiveDocumentProvider(self),
            approved_content_provider=ExtractionServiceApprovedContentProvider(),
            activation_policy=_VaultAmendmentActivationPolicy(self),
            version_authority=repository.VaultVersionAuthority(),
        )

    def _account_role(self, account: RegisteredUser) -> str:
        role = db.current_account_role(self.connection, account.id)
        if role is None or role != account.role:
            raise VaultForbidden("account_scope_unavailable")
        return role

    def _account_roles(self, account: RegisteredUser) -> tuple[str, ...]:
        role = self._account_role(account)
        return (role, "hr") if role == "hr_reviewer" else (role,)

    def _require_roles(self, account: RegisteredUser, *roles: str) -> None:
        role = self._account_role(account)
        if role not in roles and not (role == "hr_reviewer" and "hr" in roles):
            raise VaultForbidden("role_not_permitted")

    def _is_owner(self, account: RegisteredUser, document_id: str) -> bool:
        row = self.connection.execute(
            "SELECT 1 FROM documents WHERE document_id = ? AND owner_user_id = ?",
            (document_id, account.id),
        ).fetchone()
        return row is not None

    def _has_document_read(self, account: RegisteredUser, document_id: str) -> bool:
        roles = self._account_roles(account)
        if self._is_owner(account, document_id):
            return True
        role_placeholders = ", ".join("?" for _ in roles)
        return self.connection.execute(
            f"""SELECT 1 FROM document_permissions
               WHERE document_id = ? AND (
                   (principal_type = 'user' AND user_id = ?)
                   OR (principal_type = 'role' AND role IN ({role_placeholders}))
               ) LIMIT 1""",
            (document_id, account.id, *roles),
        ).fetchone() is not None

    def _has_reviewer_grant(
        self,
        account: RegisteredUser,
        document_id: str,
        version_id: str | None,
        capability: str,
    ) -> bool:
        if capability not in {"can_review_extraction", "can_approve_business"}:
            raise ValueError("invalid reviewer capability")
        return self.connection.execute(
            f"""SELECT 1 FROM document_reviewer_grants
                WHERE document_id = ? AND reviewer_user_id = ?
                  AND {capability} = 1
                  AND (version_id IS NULL OR version_id = ?)
                LIMIT 1""",
            (document_id, account.id, version_id),
        ).fetchone() is not None

    def _can_view_version(self, account: RegisteredUser, row: sqlite3.Row) -> bool:
        role = self._account_role(account)
        if self._is_owner(account, row["document_id"]):
            return True
        if self._has_reviewer_grant(account, row["document_id"], row["version_id"], "can_review_extraction"):
            return role in {"hr", "hr_reviewer"}
        if self._has_reviewer_grant(account, row["document_id"], row["version_id"], "can_approve_business"):
            return role in {"hr", "hr_reviewer", "admin"}
        if self._has_document_read(account, row["document_id"]):
            return row["business_status"] == "EFFECTIVE"
        return False

    @staticmethod
    def _audit(
        connection: sqlite3.Connection,
        document_id: str,
        version_id: str | None,
        actor_user_id: int | None,
        event_type: str,
        metadata: dict | None = None,
    ) -> None:
        connection.execute(
            """INSERT INTO document_audit_events
               (document_id, version_id, actor_user_id, event_type, metadata, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                document_id,
                version_id,
                actor_user_id,
                event_type,
                json.dumps(metadata or {}, ensure_ascii=False, separators=(",", ":")),
                db.utc_now(),
            ),
        )

    def _record_storage_failure(
        self, document_id: str, version_id: str, actor_user_id: int, reason: str
    ) -> None:
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            self.connection.execute(
                """UPDATE document_versions SET business_status = 'FAILED',
                   staging_key = NULL, revision = revision + 1, updated_at = ?
                   WHERE version_id = ? AND business_status = 'STORAGE_PENDING'""",
                (db.utc_now(), version_id),
            )
            self._audit(
                self.connection, document_id, version_id, actor_user_id,
                "storage_failed", {"reason": reason},
            )

    def _store_and_extract(
        self,
        *,
        staged: StagedUpload,
        display_name: str,
        document_id: str,
        version_id: str,
        version_number: int | None,
        title: str | None,
        uploaded_by: int,
        amendment_type: str,
        base_version_id: str | None,
        effective_date: date | None,
        create_document: bool,
    ) -> UploadResponse:
        now = db.utc_now()
        storage_key = uuid.uuid4().hex
        metadata_committed = False
        try:
            with self.connection:
                self.connection.execute("BEGIN IMMEDIATE")
                if create_document:
                    if version_number != 1 or title is None:
                        raise VaultUnprocessable("invalid_initial_version")
                    self.connection.execute(
                        """INSERT INTO documents
                           (document_id, title, owner_user_id, created_at, updated_at)
                           VALUES (?, ?, ?, ?, ?)""",
                        (document_id, title.strip(), uploaded_by, now, now),
                    )
                    self._audit(
                        self.connection, document_id, None, uploaded_by,
                        "document_created", {},
                    )
                else:
                    document = self.connection.execute(
                        "SELECT title, owner_user_id FROM documents WHERE document_id = ?",
                        (document_id,),
                    ).fetchone()
                    if document is None:
                        raise VaultNotFound
                    if document["owner_user_id"] != uploaded_by:
                        actor = self.connection.execute(
                            "SELECT account_role FROM users WHERE id = ?", (uploaded_by,)
                        ).fetchone()
                        if actor is None or actor["account_role"] != "admin":
                            raise VaultNotFound
                    current_base = self.connection.execute(
                        """SELECT 1 FROM document_versions
                           WHERE version_id = ? AND document_id = ?
                             AND business_status = 'EFFECTIVE'""",
                        (base_version_id, document_id),
                    ).fetchone()
                    if current_base is None:
                        raise VaultConflict("base_version_is_not_effective")
                    version_number = self.connection.execute(
                        """SELECT COALESCE(MAX(version_number), 0) + 1
                           FROM document_versions WHERE document_id = ?""",
                        (document_id,),
                    ).fetchone()[0]
                    title = document["title"]
                if version_number is None:
                    raise VaultUnprocessable("version_number_unavailable")
                self.connection.execute(
                    """INSERT INTO document_versions
                       (version_id, document_id, version_number, base_version_id,
                        amendment_type, original_filename, storage_key, staging_key,
                        media_type, size_bytes, source_sha256, uploaded_by,
                        business_status, effective_date, revision, created_at, updated_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                               'STORAGE_PENDING', ?, 1, ?, ?)""",
                    (
                        version_id, document_id, version_number, base_version_id,
                        amendment_type, display_name, storage_key, staged.staging_key,
                        staged.media_type, staged.size_bytes, staged.source_sha256,
                        uploaded_by, effective_date.isoformat() if effective_date else None,
                        now, now,
                    ),
                )
                self._audit(
                    self.connection, document_id, version_id, uploaded_by,
                    "version_uploaded",
                    {"version_number": version_number, "amendment_type": amendment_type},
                )
            metadata_committed = True
        except sqlite3.IntegrityError as exc:
            raise VaultConflict("document_version_conflict") from exc
        finally:
            if not metadata_committed:
                self.storage.remove_staged(staged.staging_key)

        try:
            self.storage.verify_staged(staged.staging_key, staged.source_sha256)
            self.storage.publish(staged.staging_key, storage_key)
        except (OSError, UnsafeStorage) as exc:
            self._record_storage_failure(document_id, version_id, uploaded_by, "private_storage_publish_failed")
            self.storage.remove_staged(staged.staging_key)
            raise VaultIntegrityError("private_storage_publish_failed") from exc

        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            changed = self.connection.execute(
                """UPDATE document_versions SET business_status = 'PENDING_REVIEW',
                   staging_key = NULL, revision = revision + 1, updated_at = ?
                   WHERE version_id = ? AND business_status = 'STORAGE_PENDING'""",
                (db.utc_now(), version_id),
            ).rowcount
            if changed != 1:
                raise VaultConflict("storage_state_changed")
            self._audit(
                self.connection, document_id, version_id, uploaded_by,
                "original_stored", {"size_bytes": staged.size_bytes},
            )
            if create_document is False:
                self._audit(
                    self.connection, document_id, version_id, uploaded_by,
                    "amendment_uploaded", {"amendment_type": amendment_type},
                )
        self.storage.remove_staged(staged.staging_key)

        extraction_connection = self.connection_factory()
        try:
            init_extraction_db(extraction_connection)
            result = ExtractionService(extraction_connection).extract_document(
                self.storage.object_path(storage_key),
                document_id,
                version_id,
                mime_type=staged.media_type,
                filename=display_name,
            )
        except (OSError, ValueError, sqlite3.Error) as exc:
            self._record_extraction_failure(document_id, version_id, uploaded_by)
            raise VaultConflict("extraction_processing_failed") from exc
        finally:
            extraction_connection.close()

        if result.source_sha256 != staged.source_sha256:
            self._record_integrity_failure(
                document_id, version_id, uploaded_by, "extraction_source_fingerprint_mismatch"
            )
            raise VaultIntegrityError("extraction_source_fingerprint_mismatch")
        return self.get_upload_response(document_id, version_id)

    def _record_extraction_failure(self, document_id: str, version_id: str, actor_user_id: int) -> None:
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            self._audit(
                self.connection, document_id, version_id, actor_user_id,
                "extraction_processing_failed", {},
            )

    def _record_integrity_failure(
        self, document_id: str, version_id: str, actor_user_id: int, reason: str
    ) -> None:
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            self.connection.execute(
                """UPDATE document_versions SET business_status = 'FAILED',
                   revision = revision + 1, updated_at = ? WHERE version_id = ?""",
                (db.utc_now(), version_id),
            )
            self._audit(
                self.connection, document_id, version_id, actor_user_id,
                "integrity_failure", {"reason": reason},
            )

    def upload_initial(
        self,
        account: RegisteredUser,
        title: str,
        source: BinaryIO,
        filename: str | None,
        mime_type: str | None,
        effective_date: date | None,
    ) -> UploadResponse:
        self._require_roles(account, "hr", "admin")
        if not title.strip() or len(title.strip()) > 200:
            raise VaultUnprocessable("invalid_document_title")
        staged, safe_name = self.storage.stage(source, filename, mime_type)
        document_id = uuid.uuid4().hex
        version_id = uuid.uuid4().hex
        return self._store_and_extract(
            staged=staged,
            display_name=safe_name,
            document_id=document_id,
            version_id=version_id,
            version_number=1,
            title=title,
            uploaded_by=account.id,
            amendment_type="initial",
            base_version_id=None,
            effective_date=effective_date or datetime.now(timezone.utc).date(),
            create_document=True,
        )

    def upload_amendment(
        self,
        account: RegisteredUser,
        document_id: str,
        source: BinaryIO,
        filename: str | None,
        mime_type: str | None,
        base_version_id: str,
        amendment_type: str,
        effective_date: date | None,
    ) -> UploadResponse:
        self._require_roles(account, "hr", "admin")
        if amendment_type not in {"partial", "full_replacement"}:
            raise VaultUnprocessable("invalid_amendment_type")
        if not self._is_owner(account, document_id) and account.role != "admin":
            raise VaultNotFound
        base = self.connection.execute(
            """SELECT version_id FROM document_versions
               WHERE version_id = ? AND document_id = ? AND business_status = 'EFFECTIVE'""",
            (base_version_id, document_id),
        ).fetchone()
        if base is None:
            raise VaultConflict("base_version_is_not_effective")
        staged, safe_name = self.storage.stage(source, filename, mime_type)
        return self._store_and_extract(
            staged=staged,
            display_name=safe_name,
            document_id=document_id,
            version_id=uuid.uuid4().hex,
            version_number=None,
            title=None,
            uploaded_by=account.id,
            amendment_type=amendment_type,
            base_version_id=base_version_id,
            effective_date=effective_date or datetime.now(timezone.utc).date(),
            create_document=False,
        )

    def get_upload_response(self, document_id: str, version_id: str) -> UploadResponse:
        row = self.connection.execute(
            """SELECT v.version_id, v.document_id, v.version_number, v.business_status,
                      v.revision, e.status AS extraction_status
               FROM document_versions v
               LEFT JOIN document_extractions e ON e.version_id = v.version_id
               WHERE v.document_id = ? AND v.version_id = ?""",
            (document_id, version_id),
        ).fetchone()
        if row is None:
            raise VaultNotFound
        return UploadResponse(**dict(row))

    def _document_row(self, document_id: str) -> sqlite3.Row:
        row = self.connection.execute(
            "SELECT * FROM documents WHERE document_id = ?", (document_id,)
        ).fetchone()
        if row is None:
            raise VaultNotFound
        return row

    def _version_row(self, document_id: str, version_id: str) -> sqlite3.Row:
        row = self.connection.execute(
            """SELECT v.*, e.status AS extraction_status FROM document_versions v
               LEFT JOIN document_extractions e ON e.version_id = v.version_id
               WHERE v.document_id = ? AND v.version_id = ?""",
            (document_id, version_id),
        ).fetchone()
        if row is None:
            raise VaultNotFound
        return row

    @staticmethod
    def _version_response(row: sqlite3.Row) -> VersionResponse:
        values = dict(row)
        for private_field in ("storage_key", "staging_key", "source_sha256"):
            values.pop(private_field, None)
        return VersionResponse(**values)

    def _visible_versions(self, account: RegisteredUser, document_id: str) -> list[VersionResponse]:
        rows = self.connection.execute(
            """SELECT v.*, e.status AS extraction_status FROM document_versions v
               LEFT JOIN document_extractions e ON e.version_id = v.version_id
               WHERE v.document_id = ? ORDER BY v.version_number DESC""",
            (document_id,),
        ).fetchall()
        return [self._version_response(row) for row in rows if self._can_view_version(account, row)]

    def list_documents(self, account: RegisteredUser, limit: int = 100) -> list[DocumentResponse]:
        roles = self._account_roles(account)
        role_placeholders = ", ".join("?" for _ in roles)
        rows = self.connection.execute(
            f"""SELECT d.* FROM documents d WHERE d.owner_user_id = ? OR EXISTS (
                   SELECT 1 FROM document_permissions p WHERE p.document_id = d.document_id
                     AND ((p.principal_type = 'user' AND p.user_id = ?)
                       OR (p.principal_type = 'role' AND p.role IN ({role_placeholders})))
               ) ORDER BY d.updated_at DESC LIMIT ?""",
            (account.id, account.id, *roles, limit),
        ).fetchall()
        return [
            DocumentResponse(
                document_id=row["document_id"], title=row["title"],
                owner_user_id=row["owner_user_id"], created_at=row["created_at"],
                updated_at=row["updated_at"],
                versions=self._visible_versions(account, row["document_id"]),
            )
            for row in rows
        ]

    def get_document(self, account: RegisteredUser, document_id: str) -> DocumentResponse:
        self._account_role(account)
        row = self._document_row(document_id)
        if not self._has_document_read(account, document_id):
            grant = self.connection.execute(
                """SELECT 1 FROM document_reviewer_grants
                   WHERE document_id = ? AND reviewer_user_id = ?
                     AND (version_id IS NULL OR version_id IN (
                         SELECT version_id FROM document_versions WHERE document_id = ?
                     ))
                     AND ((? IN ('hr', 'hr_reviewer') AND can_review_extraction = 1)
                       OR (? IN ('hr', 'hr_reviewer', 'admin') AND can_approve_business = 1))
                   LIMIT 1""",
                (document_id, account.id, document_id, account.role, account.role),
            ).fetchone()
            if not grant:
                raise VaultNotFound
        return DocumentResponse(
            document_id=row["document_id"], title=row["title"],
            owner_user_id=row["owner_user_id"], created_at=row["created_at"],
            updated_at=row["updated_at"],
            versions=self._visible_versions(account, document_id),
        )

    def get_version(self, account: RegisteredUser, document_id: str, version_id: str) -> VersionResponse:
        self._account_role(account)
        row = self._version_row(document_id, version_id)
        if not self._can_view_version(account, row):
            raise VaultNotFound
        return self._version_response(row)

    def list_versions(self, account: RegisteredUser, document_id: str) -> list[VersionResponse]:
        self.get_document(account, document_id)
        return self._visible_versions(account, document_id)

    def read_original(self, account: RegisteredUser, document_id: str, version_id: str) -> tuple[bytes, str, str]:
        self._account_role(account)
        row = self._version_row(document_id, version_id)
        if not self._can_view_version(account, row):
            raise VaultNotFound
        try:
            content = self.storage.read_verified(row["storage_key"], row["source_sha256"])
        except UnsafeStorage as exc:
            self._record_integrity_failure(
                document_id, version_id, account.id, "source_fingerprint_mismatch"
            )
            raise VaultIntegrityError("document_integrity_check_failed") from exc
        return content, row["original_filename"], row["media_type"]

    def _require_reviewer(
        self,
        account: RegisteredUser,
        document_id: str,
        version_id: str | None,
        capability: str,
    ) -> None:
        role = self._account_role(account)
        allowed_roles = (
            {"hr", "hr_reviewer"}
            if capability == "can_review_extraction"
            else {"hr", "hr_reviewer", "admin"}
        )
        if role not in allowed_roles:
            raise VaultForbidden("review_role_required")
        if not self._has_reviewer_grant(account, document_id, version_id, capability):
            raise VaultNotFound

    def review_source(self, account: RegisteredUser, document_id: str, version_id: str):
        """Return a review source only for a currently assigned HR reviewer."""
        self._require_reviewer(account, document_id, version_id, "can_review_extraction")
        row = self.connection.execute(
            """SELECT v.storage_key, v.source_sha256, v.original_filename, v.business_status
               FROM document_versions v
               JOIN document_extractions e ON e.version_id = v.version_id
               WHERE v.document_id = ? AND v.version_id = ?""",
            (document_id, version_id),
        ).fetchone()
        if row is None or row["business_status"] != "PENDING_REVIEW":
            return None
        try:
            path = self.storage.verify(row["storage_key"], row["source_sha256"])
        except (OSError, UnsafeStorage):
            return None
        from app.api.routes.document_extractions import ReviewSource

        return ReviewSource(path=path, filename=row["original_filename"])

    def active_version(
        self, account: RegisteredUser, document_id: str, version_id: str
    ) -> ActiveVersion | None:
        """Resolve an exact active and readable version from authoritative vault state."""
        try:
            self._account_role(account)
        except VaultForbidden:
            return None
        row = self.connection.execute(
            """SELECT d.title, v.business_status, v.effective_date, v.storage_key,
                      v.source_sha256, v.amendment_type
               FROM document_versions v JOIN documents d ON d.document_id = v.document_id
               WHERE v.document_id = ? AND v.version_id = ?""",
            (document_id, version_id),
        ).fetchone()
        if row is None or row["business_status"] != "EFFECTIVE":
            return None
        try:
            if row["effective_date"] and date.fromisoformat(row["effective_date"]) > datetime.now(timezone.utc).date():
                return None
        except ValueError:
            return None
        if not self._has_document_read(account, document_id):
            return None
        try:
            self.storage.verify(row["storage_key"], row["source_sha256"])
            version_row = self._version_row(document_id, version_id)
            self._validate_effective_sections(version_row)
        except (OSError, UnsafeStorage, VaultConflict, VaultIntegrityError):
            return None
        return ActiveVersion(
            document_id=document_id,
            version_id=version_id,
            title=row["title"],
            source_sha256=row["source_sha256"],
            effective_date=row["effective_date"],
        )

    def managed_evidence(
        self, account: RegisteredUser, document_id: str, version_id: str
    ) -> tuple[list[EvidenceChunk], list[str]]:
        """Provide per-version managed evidence after authoritative access checks."""
        self._account_role(account)
        activation = self.active_version(account, document_id, version_id)
        if activation is None:
            row = self.connection.execute(
                """SELECT business_status FROM document_versions
                   WHERE document_id = ? AND version_id = ?""",
                (document_id, version_id),
            ).fetchone()
            if (
                row is not None
                and row["business_status"] == "EFFECTIVE"
                and self._has_document_read(account, document_id)
            ):
                return [], ["effective_document_validation_failed"]
            return [], []

        row = self._version_row(document_id, version_id)
        sections = self._validate_effective_sections(row)
        chunks: list[EvidenceChunk] = []
        for section in sections:
            references = section.source_references
            pages = {reference.source_page for reference in references}
            page = (
                next(iter(pages))
                if len(pages) == 1 and None not in pages
                else None
            )
            source_versions = {
                reference.source_version_id for reference in references
            }
            extraction = None
            if len(references) == 1:
                reference = references[0]
                extraction = EvidenceExtractionProvenance(
                    source_sha256=reference.source_sha256,
                    source_unit=reference.source_unit_index,
                    worksheet=reference.worksheet,
                    slide=reference.slide,
                    row_start=reference.row_start,
                    row_end=reference.row_end,
                    method=reference.method or "unknown",
                    quality=reference.quality or "UNKNOWN",
                    ocr_confidence=reference.ocr_confidence,
                    bbox=reference.bbox,
                    coordinate_space=reference.coordinate_space,
                    review_status=reference.review_status or "APPROVED",
                    reviewed_at=reference.reviewed_at,
                )
            chunks.append(
                EvidenceChunk(
                    chunk_id=f"{version_id}:{section.section_id}",
                    document_id=document_id,
                    doc_title=activation.title,
                    section_id=section.section_id,
                    page=page,
                    document_version=version_id,
                    document_status="ACTIVE",
                    effective_date=activation.effective_date,
                    text=section.text,
                    source_document_id=document_id,
                    source_version=(
                        next(iter(source_versions))
                        if len(source_versions) == 1
                        else None
                    ),
                    source_page=page,
                    source_references=references,
                    extraction=extraction,
                )
            )
        scan_targets = [
            chunk.model_copy(
                update={
                    "text": "\n".join(
                        value
                        for value in (
                            chunk.document_id,
                            chunk.doc_title,
                            chunk.section_id,
                            chunk.text,
                        )
                        if value
                    )
                }
            )
            for chunk in chunks
        ]
        assessment = SecurityAssessmentAgent().assess("", scan_targets)
        if assessment.overall_risk != RiskLevel.LOW:
            return [], ["document_security_review_required"]
        return chunks, []

    def list_permissions(self, account: RegisteredUser, document_id: str) -> list[PermissionResponse]:
        self._require_roles(account, "admin")
        self._document_row(document_id)
        rows = self.connection.execute(
            """SELECT principal_type, role, user_id, granted_by, granted_at
               FROM document_permissions WHERE document_id = ? ORDER BY permission_id""",
            (document_id,),
        ).fetchall()
        return [PermissionResponse(**dict(row)) for row in rows]

    def replace_permissions(
        self,
        account: RegisteredUser,
        document_id: str,
        permissions: list[DocumentPermissionInput],
    ) -> list[PermissionResponse]:
        self._require_roles(account, "admin")
        self._document_row(document_id)
        role_grants = [(item.role, item.user_id) for item in permissions]
        if len(set(role_grants)) != len(role_grants):
            raise VaultUnprocessable("duplicate_document_permission")
        for item in permissions:
            if item.user_id is not None and self.connection.execute(
                "SELECT 1 FROM users WHERE id = ?", (item.user_id,)
            ).fetchone() is None:
                raise VaultUnprocessable("permission_user_not_found")
        now = db.utc_now()
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            self.connection.execute(
                "DELETE FROM document_permissions WHERE document_id = ?", (document_id,)
            )
            for item in permissions:
                self.connection.execute(
                    """INSERT INTO document_permissions
                       (document_id, principal_type, role, user_id, granted_by, granted_at)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (document_id, item.principal_type, item.role, item.user_id, account.id, now),
                )
            self._audit(
                self.connection, document_id, None, account.id, "permissions_changed",
                {"grant_count": len(permissions)},
            )
        return self.list_permissions(account, document_id)

    def list_reviewers(self, account: RegisteredUser, document_id: str) -> list[ReviewerResponse]:
        self._require_roles(account, "admin")
        self._document_row(document_id)
        rows = self.connection.execute(
            """SELECT reviewer_user_id AS user_id, version_id, can_review_extraction,
                      can_approve_business, granted_by, granted_at
               FROM document_reviewer_grants WHERE document_id = ? ORDER BY grant_id""",
            (document_id,),
        ).fetchall()
        return [ReviewerResponse(**dict(row)) for row in rows]

    def reviewer_assignment_overview(
        self, account: RegisteredUser
    ) -> ReviewerAssignmentOverviewResponse:
        """Return the admin-only, single-reviewer assignment control data."""
        self._require_roles(account, "admin")
        reviewers = self.connection.execute(
            """SELECT u.id AS user_id, u.email
               FROM users u
               JOIN hr_reviewer_assignments h ON h.user_id = u.id AND h.active = 1
               WHERE u.account_role = 'hr'
               ORDER BY u.email"""
        ).fetchall()
        documents = self.connection.execute(
            """SELECT d.document_id, d.title, d.owner_user_id,
                      v.version_id, v.version_number, e.status AS extraction_status,
                      (SELECT g.reviewer_user_id
                         FROM document_reviewer_grants g
                        WHERE g.document_id = d.document_id
                          AND (g.version_id IS NULL OR g.version_id = v.version_id)
                          AND g.can_review_extraction = 1
                          AND g.can_approve_business = 1
                        ORDER BY g.grant_id LIMIT 1) AS reviewer_user_id,
                      (SELECT u.email
                         FROM document_reviewer_grants g
                         JOIN users u ON u.id = g.reviewer_user_id
                        WHERE g.document_id = d.document_id
                          AND (g.version_id IS NULL OR g.version_id = v.version_id)
                          AND g.can_review_extraction = 1
                          AND g.can_approve_business = 1
                        ORDER BY g.grant_id LIMIT 1) AS reviewer_email
               FROM documents d
               JOIN document_versions v ON v.document_id = d.document_id
               LEFT JOIN document_extractions e ON e.version_id = v.version_id
               WHERE v.business_status = 'PENDING_REVIEW'
               ORDER BY v.updated_at DESC"""
        ).fetchall()
        return ReviewerAssignmentOverviewResponse(
            reviewers=[ReviewerCandidateResponse(**dict(row)) for row in reviewers],
            documents=[
                ReviewerAssignmentDocumentResponse(**dict(row)) for row in documents
            ],
        )

    def assign_pending_documents(
        self, account: RegisteredUser, reviewer_user_id: int
    ) -> BulkReviewerAssignmentResponse:
        """Assign every pending version to one active reviewer.

        Existing assignments to another reviewer are replaced deliberately so the
        administrator's selected reviewer becomes the authoritative queue owner.
        """
        self._require_roles(account, "admin")
        if db.current_account_role(self.connection, reviewer_user_id) != "hr_reviewer":
            raise VaultUnprocessable("active_hr_reviewer_required")

        now = db.utc_now()
        assigned_documents = 0
        reassigned_documents = 0
        unchanged_documents = 0
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            pending = self.connection.execute(
                """SELECT d.document_id, v.version_id
                   FROM documents d
                   JOIN document_versions v ON v.document_id = d.document_id
                   WHERE v.business_status = 'PENDING_REVIEW'
                   ORDER BY v.updated_at"""
            ).fetchall()
            for row in pending:
                current = self.connection.execute(
                    """SELECT reviewer_user_id, can_review_extraction,
                              can_approve_business
                         FROM document_reviewer_grants
                        WHERE document_id = ?
                          AND (version_id IS NULL OR version_id = ?)
                        ORDER BY grant_id""",
                    (row["document_id"], row["version_id"]),
                ).fetchall()
                already_assigned = (
                    len(current) == 1
                    and current[0]["reviewer_user_id"] == reviewer_user_id
                    and current[0]["can_review_extraction"] == 1
                    and current[0]["can_approve_business"] == 1
                )
                if already_assigned:
                    unchanged_documents += 1
                    continue

                previous_reviewer_ids = sorted(
                    {grant["reviewer_user_id"] for grant in current}
                )
                self.connection.execute(
                    """DELETE FROM document_reviewer_grants
                        WHERE document_id = ?
                          AND (version_id IS NULL OR version_id = ?)""",
                    (row["document_id"], row["version_id"]),
                )
                self.connection.execute(
                    """INSERT INTO document_reviewer_grants
                       (document_id, version_id, reviewer_user_id,
                        can_review_extraction, can_approve_business,
                        granted_by, granted_at)
                       VALUES (?, ?, ?, 1, 1, ?, ?)""",
                    (
                        row["document_id"], row["version_id"], reviewer_user_id,
                        account.id, now,
                    ),
                )
                event_type = "reviewer_reassigned" if current else "reviewer_assigned"
                if current:
                    reassigned_documents += 1
                else:
                    assigned_documents += 1
                self._audit(
                    self.connection,
                    row["document_id"],
                    row["version_id"],
                    account.id,
                    event_type,
                    {
                        "reviewer_user_id": reviewer_user_id,
                        "previous_reviewer_user_ids": previous_reviewer_ids,
                        "scope": "pending_bulk",
                    },
                )
        return BulkReviewerAssignmentResponse(
            reviewer_user_id=reviewer_user_id,
            assigned_documents=assigned_documents,
            reassigned_documents=reassigned_documents,
            unchanged_documents=unchanged_documents,
        )

    def replace_reviewers(
        self,
        account: RegisteredUser,
        document_id: str,
        reviewers: list[ReviewerGrantInput],
    ) -> list[ReviewerResponse]:
        self._require_roles(account, "admin")
        self._document_row(document_id)
        keys = [(item.user_id, item.version_id) for item in reviewers]
        if len(set(keys)) != len(keys):
            raise VaultUnprocessable("duplicate_reviewer_grant")
        for item in reviewers:
            row = self.connection.execute(
                "SELECT account_role FROM users WHERE id = ?", (item.user_id,)
            ).fetchone()
            if row is None:
                raise VaultUnprocessable("reviewer_not_found")
            if item.can_review_extraction and row["account_role"] != "hr":
                raise VaultUnprocessable("extraction_reviewer_must_be_hr")
            if item.can_approve_business and row["account_role"] not in {"hr", "admin"}:
                raise VaultUnprocessable("business_reviewer_must_be_hr_or_admin")
            if item.version_id and self.connection.execute(
                "SELECT 1 FROM document_versions WHERE document_id = ? AND version_id = ?",
                (document_id, item.version_id),
            ).fetchone() is None:
                raise VaultUnprocessable("reviewer_version_not_found")
        now = db.utc_now()
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            self.connection.execute(
                "DELETE FROM document_reviewer_grants WHERE document_id = ?", (document_id,)
            )
            for item in reviewers:
                self.connection.execute(
                    """INSERT INTO document_reviewer_grants
                       (document_id, version_id, reviewer_user_id, can_review_extraction,
                        can_approve_business, granted_by, granted_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (
                        document_id, item.version_id, item.user_id,
                        int(item.can_review_extraction), int(item.can_approve_business),
                        account.id, now,
                    ),
                )
            self._audit(
                self.connection, document_id, None, account.id, "reviewers_changed",
                {"grant_count": len(reviewers)},
            )
        return self.list_reviewers(account, document_id)

    def review_queue(self, account: RegisteredUser, limit: int = 100) -> list[ReviewQueueItem]:
        role = self._account_role(account)
        if role not in {"hr", "hr_reviewer", "admin"}:
            raise VaultForbidden("role_not_permitted")
        rows = self.connection.execute(
            """SELECT v.*, e.status AS extraction_status,
                      MAX(g.can_review_extraction) AS can_review_extraction,
                      MAX(g.can_approve_business) AS can_approve_business
               FROM document_versions v
               JOIN document_reviewer_grants g ON g.document_id = v.document_id
                 AND g.reviewer_user_id = ? AND (g.version_id IS NULL OR g.version_id = v.version_id)
               LEFT JOIN document_extractions e ON e.version_id = v.version_id
               WHERE v.business_status = 'PENDING_REVIEW'
                 AND ((? IN ('hr', 'hr_reviewer') AND g.can_review_extraction = 1)
                   OR g.can_approve_business = 1)
               GROUP BY v.version_id
               ORDER BY v.updated_at LIMIT ?""",
            (account.id, account.role, limit),
        ).fetchall()
        return [ReviewQueueItem(**dict(row)) for row in rows]

    def comparison(self, account: RegisteredUser, document_id: str, version_id: str) -> ComparisonResponse:
        row = self._version_row(document_id, version_id)
        self._require_reviewer(
            account, document_id, version_id, "can_approve_business"
        )
        if row["amendment_type"] == "initial":
            return ComparisonResponse(
                document_id=document_id, version_id=version_id, available=False,
                status="INITIAL_VERSION_NO_COMPARISON_REQUIRED",
                revision=row["revision"],
            )
        review, _content, _deleted = self._amendment_review(row, account)
        return ComparisonResponse(
            document_id=document_id,
            version_id=version_id,
            available=True,
            status="AMENDMENT_COMPARISON_READY",
            current_version_id=row["base_version_id"],
            revision=row["revision"],
            changes=[
                AmendmentChangeResponse(
                    section_id=change.section_id,
                    change_type=change.change_type,
                    original_text=change.original_text,
                    proposed_text=change.proposed_text,
                    original_source_references=change.original_source_references,
                    proposed_source_references=change.proposed_source_references,
                    required=change.required,
                )
                for change in review.changes
            ],
        )

    def review_version(
        self,
        account: RegisteredUser,
        document_id: str,
        version_id: str,
        request: BusinessReviewRequest,
    ) -> VersionResponse:
        self._require_reviewer(account, document_id, version_id, "can_approve_business")
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            row = self._version_row(document_id, version_id)
            if row["revision"] != request.revision:
                raise VaultConflict("version_revision_changed")
            if row["business_status"] != "PENDING_REVIEW":
                raise VaultConflict("version_not_pending_review")
            if request.decision == "reject":
                self.connection.execute(
                    """UPDATE document_versions SET business_status = 'REJECTED',
                       revision = revision + 1, updated_at = ? WHERE version_id = ?""",
                    (db.utc_now(), version_id),
                )
                self.connection.execute(
                    """INSERT INTO document_reviews
                       (version_id, reviewer_user_id, decision, notes, created_at)
                       VALUES (?, ?, 'reject', ?, ?)""",
                    (version_id, account.id, request.notes.strip(), db.utc_now()),
                )
                self._audit(
                    self.connection, document_id, version_id, account.id,
                    "business_rejected", {"notes": request.notes.strip()},
                )
                return self._version_response(self._version_row(document_id, version_id))

            self._validate_approval(row)
            self._validate_base_is_current(row)
            if row["amendment_type"] == "initial":
                if request.section_decisions:
                    raise VaultUnprocessable(
                        "initial_versions_do_not_accept_section_decisions"
                    )
                content = ExtractionService(self.connection).get_approved_content(
                    version_id
                )
                if content is None:
                    raise VaultConflict("extraction_not_fully_approved")
                try:
                    sections = approved_content_to_sections(content)
                except ValueError as exc:
                    raise VaultConflict("approved_content_cannot_be_resolved") from exc
                self._validate_effective_sections(row, sections)
                repository.persist_effective_sections(
                    self.connection, document_id, version_id, sections, db.utc_now()
                )
            else:
                review, content, deleted = self._amendment_review(row, account)
                decisions = {
                    item.section_id: item.decision
                    for item in request.section_decisions
                }
                try:
                    resolution = self.amendment_resolver.resolve_approved(
                        self.connection,
                        account,
                        original_metadata=repository.VaultVersionAuthority().get_version(
                            self.connection, row["base_version_id"]
                        ),
                        amendment_metadata=repository.VaultVersionAuthority().get_version(
                            self.connection, version_id
                        ),
                        expected_parent_version_id=row["base_version_id"],
                        amendment_content=content,
                        deleted_sections=deleted,
                        decision_overrides=decisions,
                    )
                except PermissionError as exc:
                    raise VaultForbidden("amendment_activation_not_authorized") from exc
                except ValueError as exc:
                    raise VaultConflict("amendment_resolution_validation_failed") from exc
                sections = resolution.effective_sections
                self._validate_effective_sections(row, sections)
                decision_records = {
                    item.section_id: (item.decision, item.comment)
                    for item in request.section_decisions
                }
                repository.persist_amendment_review(
                    self.connection,
                    document_id,
                    version_id,
                    [
                        change.model_dump(mode="json")
                        for change in resolution.review.changes
                    ],
                    decision_records,
                    account.id,
                    db.utc_now(),
                )
                repository.persist_effective_sections(
                    self.connection, document_id, version_id, sections, db.utc_now()
                )
                self._audit(
                    self.connection,
                    document_id,
                    version_id,
                    account.id,
                    "amendment_resolved",
                    {
                        "parent_version_id": row["base_version_id"],
                        "approved_sections": resolution.approved_sections,
                        "rejected_sections": resolution.rejected_sections,
                        "deleted_sections": sorted(deleted),
                    },
                )
            future_date = bool(
                row["effective_date"]
                and date.fromisoformat(row["effective_date"]) > datetime.now(timezone.utc).date()
            )
            self.connection.execute(
                """UPDATE document_versions SET business_status = ?,
                   revision = revision + 1, updated_at = ? WHERE version_id = ?""",
                ("APPROVED", db.utc_now(), version_id),
            )
            self.connection.execute(
                """INSERT INTO document_reviews
                   (version_id, reviewer_user_id, decision, notes, created_at)
                   VALUES (?, ?, 'approve', ?, ?)""",
                (version_id, account.id, request.notes, db.utc_now()),
            )
            self._audit(
                self.connection, document_id, version_id, account.id,
                "business_approved", {"effective_date": row["effective_date"]},
            )
            if not future_date:
                self._activate_in_transaction(row, account.id)
            return self._version_response(self._version_row(document_id, version_id))

    def _validate_approval(self, row: sqlite3.Row) -> ExtractionResult:
        extraction = ExtractionService(self.connection)
        result = extraction.get_extraction_result(row["version_id"])
        approved = extraction.get_approved_content(row["version_id"])
        if (
            result is None
            or result.status != "EXTRACTION_APPROVED"
            or not result.finalized_at
            or result.coverage_warnings
            or approved is None
            or approved.coverage_warnings
            or approved.source_sha256 != row["source_sha256"]
        ):
            raise VaultConflict("extraction_not_fully_approved")
        try:
            self.storage.verify(row["storage_key"], row["source_sha256"])
        except (OSError, UnsafeStorage) as exc:
            raise VaultIntegrityError("document_integrity_check_failed") from exc
        return result

    def _validate_base_is_current(self, row: sqlite3.Row) -> None:
        effective = self.connection.execute(
            """SELECT version_id FROM document_versions
               WHERE document_id = ? AND business_status = 'EFFECTIVE'""",
            (row["document_id"],),
        ).fetchone()
        current_id = effective["version_id"] if effective else None
        if row["base_version_id"] != current_id:
            raise VaultConflict("stale_base_version")

    def _amendment_review(self, row: sqlite3.Row, account: RegisteredUser):
        self._validate_approval(row)
        self._validate_base_is_current(row)
        base_version_id = row["base_version_id"]
        if not base_version_id:
            raise VaultConflict("amendment_parent_missing")
        base_sections = repository.load_effective_sections(
            self.connection, base_version_id
        )
        if base_sections is None:
            raise VaultConflict("effective_parent_content_unavailable")
        content = ExtractionService(self.connection).get_approved_content(
            row["version_id"]
        )
        if content is None:
            raise VaultConflict("extraction_not_fully_approved")
        try:
            proposed_sections = approved_content_to_sections(content)
        except ValueError as exc:
            raise VaultConflict("approved_content_cannot_be_resolved") from exc
        deleted = (
            {section.section_id for section in base_sections}
            - {section.section_id for section in proposed_sections}
            if row["amendment_type"] == "full_replacement"
            else set()
        )
        authority = repository.VaultVersionAuthority()
        original_metadata = authority.get_version(self.connection, base_version_id)
        amendment_metadata = authority.get_version(
            self.connection, row["version_id"]
        )
        if original_metadata is None or amendment_metadata is None:
            raise VaultConflict("version_metadata_unavailable")
        try:
            review = self.amendment_resolver.build_review(
                self.connection,
                account,
                original_metadata=original_metadata,
                amendment_metadata=amendment_metadata,
                expected_parent_version_id=base_version_id,
                amendment_content=content,
                deleted_sections=deleted,
            )
        except PermissionError as exc:
            raise VaultForbidden("amendment_access_denied") from exc
        except ValueError as exc:
            raise VaultConflict("amendment_resolution_validation_failed") from exc
        return review, content, deleted

    def _validate_effective_sections(
        self, row: sqlite3.Row, sections: list[EffectiveSection] | None = None
    ) -> list[EffectiveSection]:
        sections = sections or repository.load_effective_sections(
            self.connection, row["version_id"]
        )
        if not sections:
            raise VaultConflict("effective_content_unavailable")
        references = [
            reference for section in sections for reference in section.source_references
        ]
        try:
            repository.validate_source_lineage(
                self.connection, row["document_id"], row["version_id"], references
            )
        except ValueError as exc:
            raise VaultIntegrityError("effective_source_lineage_invalid") from exc
        for source_version_id in {
            reference.source_version_id for reference in references
        }:
            source_row = self.connection.execute(
                """SELECT storage_key, source_sha256 FROM document_versions
                   WHERE document_id = ? AND version_id = ?""",
                (row["document_id"], source_version_id),
            ).fetchone()
            if source_row is None:
                raise VaultIntegrityError("effective_source_version_missing")
            try:
                self.storage.verify(
                    source_row["storage_key"], source_row["source_sha256"]
                )
            except (OSError, UnsafeStorage) as exc:
                raise VaultIntegrityError("effective_source_fingerprint_invalid") from exc
        return sections

    def _activate_in_transaction(self, row: sqlite3.Row, actor_user_id: int) -> None:
        try:
            if row["effective_date"] and date.fromisoformat(row["effective_date"]) > datetime.now(timezone.utc).date():
                raise VaultConflict("effective_date_not_reached")
        except ValueError:
            raise VaultConflict("invalid_effective_date") from None
        self._validate_approval(row)
        self._validate_base_is_current(row)
        self._validate_effective_sections(row)
        old = self.connection.execute(
            """SELECT version_id FROM document_versions
               WHERE document_id = ? AND business_status = 'EFFECTIVE'""",
            (row["document_id"],),
        ).fetchone()
        if old:
            self.connection.execute(
                """UPDATE document_versions SET business_status = 'SUPERSEDED',
                   revision = revision + 1, updated_at = ? WHERE version_id = ?""",
                (db.utc_now(), old["version_id"]),
            )
            self._audit(
                self.connection, row["document_id"], old["version_id"],
                actor_user_id, "version_superseded", {"replaced_by": row["version_id"]},
            )
        self.connection.execute(
            """UPDATE document_versions SET business_status = 'EFFECTIVE',
               revision = revision + 1, updated_at = ? WHERE version_id = ?""",
            (db.utc_now(), row["version_id"]),
        )
        self.connection.execute(
            "UPDATE documents SET updated_at = ? WHERE document_id = ?",
            (db.utc_now(), row["document_id"]),
        )
        self._audit(
            self.connection, row["document_id"], row["version_id"],
            actor_user_id, "version_activated", {},
        )

    def activate_version(
        self, account: RegisteredUser, document_id: str, version_id: str, revision: int
    ) -> VersionResponse:
        self._require_reviewer(account, document_id, version_id, "can_approve_business")
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            row = self._version_row(document_id, version_id)
            if row["revision"] != revision:
                raise VaultConflict("version_revision_changed")
            review = self.connection.execute(
                "SELECT decision FROM document_reviews WHERE version_id = ?", (version_id,)
            ).fetchone()
            if row["business_status"] != "APPROVED" or not review or review["decision"] != "approve":
                raise VaultConflict("version_not_approved_for_activation")
            self._activate_in_transaction(row, account.id)
            return self._version_response(self._version_row(document_id, version_id))

    def audit_events(
        self, account: RegisteredUser, document_id: str, limit: int = 200
    ) -> list[AuditEventResponse]:
        self._account_role(account)
        self._document_row(document_id)
        owner = self._is_owner(account, document_id)
        reviewer = self.connection.execute(
            """SELECT 1 FROM document_reviewer_grants
               WHERE document_id = ? AND reviewer_user_id = ?
                 AND ((? IN ('hr', 'hr_reviewer') AND can_review_extraction = 1)
                   OR (? IN ('hr', 'hr_reviewer', 'admin') AND can_approve_business = 1))
               LIMIT 1""",
            (document_id, account.id, account.role, account.role),
        ).fetchone()
        if not owner and not reviewer and not self._has_document_read(account, document_id):
            raise VaultNotFound
        version_scope = ""
        parameters: list = [document_id]
        if not owner and not reviewer:
            version_scope = """AND version_id IN (
                SELECT version_id FROM document_versions
                WHERE document_id = ? AND business_status = 'EFFECTIVE'
            )"""
            parameters.append(document_id)
        parameters.append(limit)
        rows = self.connection.execute(
            """SELECT event_id, document_id, version_id, actor_user_id,
                      event_type, metadata, created_at
               FROM document_audit_events WHERE document_id = ? """
            + version_scope + " ORDER BY event_id DESC LIMIT ?",
            parameters,
        ).fetchall()
        return [
            AuditEventResponse(
                event_id=row["event_id"], document_id=row["document_id"],
                version_id=row["version_id"], actor_user_id=row["actor_user_id"],
                event_type=row["event_type"], metadata=json.loads(row["metadata"]),
                created_at=row["created_at"],
            )
            for row in rows
        ]

    def retry_extraction(
        self, account: RegisteredUser, document_id: str, version_id: str
    ) -> UploadResponse:
        self._require_roles(account, "hr", "admin")
        self._require_reviewer(account, document_id, version_id, "can_review_extraction")
        row = self._version_row(document_id, version_id)
        if row["business_status"] != "PENDING_REVIEW":
            raise VaultConflict("version_not_pending_review")
        if row["extraction_status"] not in {"EXTRACTION_FAILED", "EXTRACTING"}:
            raise VaultConflict("extraction_retry_not_available")
        try:
            path = self.storage.verify(row["storage_key"], row["source_sha256"])
        except (OSError, UnsafeStorage) as exc:
            self._record_integrity_failure(document_id, version_id, account.id, "source_fingerprint_mismatch")
            raise VaultIntegrityError("document_integrity_check_failed") from exc
        connection = self.connection_factory()
        try:
            init_extraction_db(connection)
            result = ExtractionService(connection).extract_document(
                path, document_id, version_id,
                mime_type=row["media_type"], filename=row["original_filename"],
            )
        finally:
            connection.close()
        if result.source_sha256 != row["source_sha256"]:
            self._record_integrity_failure(document_id, version_id, account.id, "source_fingerprint_mismatch")
            raise VaultIntegrityError("extraction_source_fingerprint_mismatch")
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            self._audit(
                self.connection, document_id, version_id, account.id,
                "extraction_retry_requested", {},
            )
        return self.get_upload_response(document_id, version_id)

    def recover_pending_storage(self) -> None:
        """Complete or fail interrupted two-phase publications without deleting referenced data."""
        rows = self.connection.execute(
            """SELECT version_id, document_id, storage_key, staging_key,
                      source_sha256, uploaded_by
               FROM document_versions WHERE business_status = 'STORAGE_PENDING'"""
        ).fetchall()
        for row in rows:
            staging_key = row["staging_key"]
            recovered = False
            if staging_key:
                recovered = self.storage.recover_staged(
                    staging_key, row["storage_key"], row["source_sha256"]
                )
            with self.connection:
                self.connection.execute("BEGIN IMMEDIATE")
                if recovered:
                    self.connection.execute(
                        """UPDATE document_versions SET business_status = 'PENDING_REVIEW',
                           staging_key = NULL, revision = revision + 1, updated_at = ?
                           WHERE version_id = ? AND business_status = 'STORAGE_PENDING'""",
                        (db.utc_now(), row["version_id"]),
                    )
                    self._audit(
                        self.connection, row["document_id"], row["version_id"],
                        None, "storage_recovered", {"actor": "system"},
                    )
                else:
                    self.connection.execute(
                        """UPDATE document_versions SET business_status = 'FAILED',
                           staging_key = NULL, revision = revision + 1, updated_at = ?
                           WHERE version_id = ? AND business_status = 'STORAGE_PENDING'""",
                        (db.utc_now(), row["version_id"]),
                    )
                    self._audit(
                        self.connection, row["document_id"], row["version_id"],
                        None, "storage_recovery_failed", {"actor": "system"},
                    )
            if staging_key and recovered:
                self.storage.remove_staged(staging_key)

        referenced = {
            row["staging_key"] for row in self.connection.execute(
                "SELECT staging_key FROM document_versions WHERE staging_key IS NOT NULL"
            )
        }
        self.storage.remove_unreferenced_staging(referenced, time.time() - 24 * 60 * 60)
