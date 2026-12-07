"""Adapters connecting the vault to extraction review and evidence export."""

import sqlite3
from collections.abc import Callable

from app.api.routes.document_extractions import ReviewSource
from app.database import db
from app.document_extraction.models import ActiveVersion
from app.knowledge_base.retrieval import BM25Okapi, FINAL_K, tokenize
from app.schemas.auth import RegisteredUser
from app.schemas.verification import EvidenceChunk

from .service import DocumentVaultService, VaultForbidden, VaultNotFound
from .storage import DocumentStorage


class ManagedEvidenceUnavailable(RuntimeError):
    """An authorized active document failed validation during retrieval."""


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
            return service.managed_evidence(account, document_id, version_id)
        finally:
            connection.close()

    def search_many(
        self, account: RegisteredUser, queries: list[str]
    ) -> list[list[EvidenceChunk]]:
        """Search only active evidence whose document ACL permits this account."""
        connection = self.connection_factory()
        try:
            service = DocumentVaultService(connection, self.storage)
            service._account_role(account)
            rows = connection.execute(
                """SELECT document_id, version_id FROM document_versions
                   WHERE business_status = 'EFFECTIVE' ORDER BY updated_at DESC"""
            ).fetchall()
            chunks: list[EvidenceChunk] = []
            for row in rows:
                if not service._has_document_read(account, row["document_id"]):
                    continue
                document_chunks, warnings = service.managed_evidence(
                    account, row["document_id"], row["version_id"]
                )
                if warnings:
                    raise ManagedEvidenceUnavailable(
                        "authorized_vault_evidence_unavailable"
                    )
                chunks.extend(document_chunks)

            if not chunks:
                return [[] for _ in queries]
            corpus = [tokenize(chunk.text) for chunk in chunks]
            search = BM25Okapi(corpus)
            results: list[list[EvidenceChunk]] = []
            for query in queries:
                query_tokens = set(tokenize(query))
                scores = search.get_scores(list(query_tokens))
                overlaps = [
                    len(query_tokens.intersection(document_tokens))
                    for document_tokens in corpus
                ]
                ranked = sorted(
                    (
                        index
                        for index, overlap in enumerate(overlaps)
                        if overlap > 0
                    ),
                    key=lambda index: (scores[index], overlaps[index]),
                    reverse=True,
                )
                results.append(
                    [
                        chunks[index].model_copy(
                            update={"relevance_score": float(scores[index])}
                        )
                        for index in ranked[:FINAL_K]
                    ]
                )
            return results
        finally:
            connection.close()
