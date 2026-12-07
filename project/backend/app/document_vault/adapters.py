"""Adapters connecting the vault to extraction review and evidence export."""

import sqlite3
from collections.abc import Callable

from app.api.routes.document_extractions import ReviewSource
from app.database import db
from app.document_extraction.models import ActiveVersion
from app.document_extraction.service import ExtractionService
from app.schemas.auth import RegisteredUser
from app.schemas.verification import EvidenceChunk

from .service import DocumentVaultService, VaultForbidden, VaultNotFound
from .storage import DocumentStorage


class DocumentExtractionVaultAdapter:
    """Read-only implementation of Member 2's version-scoped ReviewVault protocol."""

    def __init__(
        self,
        connection_factory: Callable[[], sqlite3.Connection] = db.connect,
        storage: DocumentStorage | None = None,
    ):
        self.connection_factory = connection_factory
        self.storage = storage or DocumentStorage()

    def review_source(
        self, account: RegisteredUser, document_id: str, version_id: str
    ) -> ReviewSource | None:
        connection = self.connection_factory()
        try:
            service = DocumentVaultService(connection, self.storage)
            try:
                return service.review_source(account, document_id, version_id)
            except (VaultForbidden, VaultNotFound):
                return None
        finally:
            connection.close()


class ManagedEvidenceProvider:
    """Resolve evidence through the exact active/readable vault version at query time."""

    def __init__(
        self,
        connection_factory: Callable[[], sqlite3.Connection] = db.connect,
        storage: DocumentStorage | None = None,
    ):
        self.connection_factory = connection_factory
        self.storage = storage or DocumentStorage()

    def active_version(
        self, account: RegisteredUser, document_id: str, version_id: str
    ) -> ActiveVersion | None:
        connection = self.connection_factory()
        try:
            return DocumentVaultService(connection, self.storage).active_version(
                account, document_id, version_id
            )
        finally:
            connection.close()

    def get_evidence(
        self, account: RegisteredUser, document_id: str, version_id: str
    ) -> tuple[list[EvidenceChunk], list[str]]:
        connection = self.connection_factory()
        try:
            service = DocumentVaultService(connection, self.storage)
            extraction = ExtractionService(connection)
            return extraction.get_evidence(
                version_id,
                account,
                lambda caller, requested_document, requested_version: (
                    service.active_version(caller, requested_document, requested_version)
                    if (requested_document, requested_version) == (document_id, version_id)
                    else None
                ),
            )
        finally:
            connection.close()
