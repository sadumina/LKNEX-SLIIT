"""Bridge approved effective documents into the knowledge base."""

from collections.abc import Mapping, Sequence
from pathlib import Path
import tempfile
from threading import Lock

from app.knowledge_base.ingestion import DocumentMeta
from app.schemas.document_versions import EffectiveSection, SourceReference

EFFECTIVE_STORE_ROOT = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "processed"
    / "effective_stores"
)


def intersect_permissions(
    documents: list[DocumentMeta],
) -> list[str]:
    """Return roles permitted to access every source document."""

    if not documents:
        return []

    allowed = {"*"}

    for document in documents:
        roles = set(document.allowed_roles)

        if "*" in allowed:
            allowed = roles
        elif "*" not in roles:
            allowed = allowed & roles

    return sorted(allowed)


def _typed_section(section: object) -> EffectiveSection | None:
    if isinstance(section, EffectiveSection):
        return section
    if isinstance(section, Mapping) and "source_references" in section:
        fields = {
            field: section[field]
            for field in ("section_id", "text", "source_references")
            if field in section
        }
        return EffectiveSection.model_validate(fields)
    return None


def _validate_source_references(
    sections: Sequence[EffectiveSection],
    source_documents: Sequence[DocumentMeta] | None,
) -> None:
    if source_documents is None:
        raise ValueError("Authoritative source documents are required")

    metadata_by_identity: dict[tuple[str, str], str | None] = {}
    for document in source_documents:
        identity = (document.doc_id, document.version)
        fingerprint = document.source_sha256
        if identity in metadata_by_identity:
            existing_fingerprint = metadata_by_identity[identity]
            if (
                existing_fingerprint is not None
                and fingerprint is not None
                and existing_fingerprint != fingerprint
            ):
                raise ValueError("Conflicting source document metadata")
            if existing_fingerprint is None and fingerprint is not None:
                metadata_by_identity[identity] = fingerprint
        else:
            metadata_by_identity[identity] = fingerprint

    for section in sections:
        for source in section.source_references:
            identity = (source.source_document_id, source.source_version_id)
            if identity not in metadata_by_identity:
                raise ValueError("Source reference does not match supplied documents")
            if metadata_by_identity[identity] is None:
                raise ValueError("Source document fingerprint is required")
            if metadata_by_identity[identity] != source.source_sha256:
                raise ValueError("Source reference fingerprint does not match metadata")


def _common_source_value(
    references: list[SourceReference],
    attribute: str,
) -> str | None:
    values = {getattr(reference, attribute) for reference in references}
    if len(values) != 1:
        return None
    value = values.pop()
    return value if isinstance(value, str) else None


def build_effective_chunks(
    effective_doc: DocumentMeta,
    sections: Sequence[EffectiveSection | Mapping[str, object]],
    source_documents: Sequence[DocumentMeta] | None = None,
):
    """Convert effective sections into searchable chunks.

    Typed sections retain every source location. Legacy dictionaries continue
    to use the singular ``source_page`` fields and require an explicit page.
    """
    from app.knowledge_base.preprocessing import Chunk

    if effective_doc.status != "current":
        raise ValueError("Effective document must be current")

    normalized: list[EffectiveSection | Mapping[str, object]] = []
    typed_sections: list[EffectiveSection] = []
    for section in sections:
        typed = _typed_section(section)
        normalized.append(typed if typed is not None else section)
        if typed is not None:
            typed_sections.append(typed)

    if typed_sections:
        _validate_source_references(typed_sections, source_documents)

    chunks = []
    for index, section in enumerate(normalized, start=1):
        typed = _typed_section(section)
        if typed is not None:
            references = typed.source_references
            physical_pages = {reference.source_page for reference in references}
            page = (
                next(iter(physical_pages))
                if len(physical_pages) == 1 and None not in physical_pages
                else None
            )
            chunks.append(
                Chunk(
                    chunk_id=f"{effective_doc.doc_id}:v{effective_doc.version}:{index}",
                    source_references=references,
                    doc_id=effective_doc.doc_id,
                    doc_title=effective_doc.title,
                    version=effective_doc.version,
                    effective_date=effective_doc.effective_date,
                    status="current",
                    page=page,
                    section=typed.section_id,
                    text=typed.text,
                    source_document_id=_common_source_value(
                        references, "source_document_id"
                    ),
                    source_version=_common_source_value(
                        references, "source_version_id"
                    ),
                    source_page=page,
                )
            )
            continue

        page = section.get("source_page")
        if type(page) is not int or page < 1:
            raise ValueError("Valid source page required")

        chunks.append(
            Chunk(
                chunk_id=f"{effective_doc.doc_id}:v{effective_doc.version}:{index}",
                doc_id=effective_doc.doc_id,
                doc_title=effective_doc.title,
                version=effective_doc.version,
                effective_date=effective_doc.effective_date,
                status="current",
                page=page,
                section=section["section_id"],
                text=section["text"],
                source_document_id=section.get("source_document_id"),
                source_version=section.get("source_version"),
                source_page=page,
            )
        )

    return chunks


def replace_effective_document(
    base_retriever,
    effective_doc: DocumentMeta,
    sections: Sequence[EffectiveSection | Mapping[str, object]],
    source_documents: Sequence[DocumentMeta],
    store_path: Path | str,
):
    """Build a replacement retrieval snapshot."""
    from app.knowledge_base.retrieval import HybridRetriever
    from app.knowledge_base.vector_store import VectorStore

    if not source_documents:
        raise ValueError("Source documents are required")

    original = base_retriever.docs.get(effective_doc.doc_id)
    if original is None:
        raise ValueError("Original document not found")

    source_documents_for_validation = [original, *source_documents]
    permissions = intersect_permissions(
        [original, effective_doc, *source_documents]
    )
    effective_doc = effective_doc.model_copy(
        update={"allowed_roles": permissions}
    )

    replaced_ids = {
        effective_doc.doc_id,
        *(document.doc_id for document in source_documents),
    }
    chunks = [
        chunk for chunk in base_retriever.chunks
        if chunk.doc_id not in replaced_ids
    ]
    chunks.extend(
        build_effective_chunks(
            effective_doc,
            sections,
            source_documents=source_documents_for_validation,
        )
    )

    manifest = [
        document
        for document in base_retriever.docs.values()
        if document.doc_id not in replaced_ids
    ]
    manifest.append(effective_doc)

    store = VectorStore(store_path)
    if store.count() != 0:
        raise ValueError("Replacement store must be empty")

    embeddings = base_retriever.embedder.embed_passages(
        [chunk.index_text for chunk in chunks]
    )
    store.add_chunks(chunks, embeddings)

    return HybridRetriever(
        chunks=chunks,
        manifest=manifest,
        store=store,
        embedder=base_retriever.embedder,
    )


_publish_lock = Lock()


def _new_private_store_path() -> Path:
    EFFECTIVE_STORE_ROOT.mkdir(parents=True, exist_ok=True, mode=0o700)
    return Path(
        tempfile.mkdtemp(prefix="effective-", dir=EFFECTIVE_STORE_ROOT)
    )


def publish_effective_document(
    effective_doc: DocumentMeta,
    sections: Sequence[EffectiveSection | Mapping[str, object]],
    source_documents: Sequence[DocumentMeta],
):
    """Build and activate an effective document in a unique private store."""
    from app.knowledge_base.retrieval import (
        activate_retriever,
        get_retriever,
    )

    with _publish_lock:
        base = get_retriever()
        store_path = _new_private_store_path()
        updated = replace_effective_document(
            base,
            effective_doc,
            sections,
            source_documents,
            store_path,
        )

        from app.knowledge_base.snapshot_storage import persist_snapshot

        persist_snapshot(updated, store_path)
        activate_retriever(updated)
        return updated
