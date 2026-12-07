"""Bridge approved effective documents into the knowledge base."""

from app.knowledge_base.ingestion import DocumentMeta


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


def build_effective_chunks(
    effective_doc: DocumentMeta,
    sections: list[dict],
):
    """Convert approved sections into searchable evidence."""
    from app.knowledge_base.preprocessing import Chunk

    if effective_doc.status != "current":
        raise ValueError("Effective document must be current")

    chunks = []

    for index, section in enumerate(sections, start=1):
        page = section.get("source_page")

        if not isinstance(page, int) or page < 1:
            raise ValueError("Valid source page required")

        chunks.append(
            Chunk(
                chunk_id=(
                    f"{effective_doc.doc_id}:"
                    f"v{effective_doc.version}:{index}"
                ),
                doc_id=effective_doc.doc_id,
                doc_title=effective_doc.title,
                version=effective_doc.version,
                effective_date=effective_doc.effective_date,
                status="current",
                page=page,
                section=section["section_id"],
                text=section["text"],
            )
        )

    return chunks


def build_effective_chunks(
    effective_doc: DocumentMeta,
    sections: list[dict],
):
    """Convert approved sections into searchable evidence."""
    from app.knowledge_base.preprocessing import Chunk

    if effective_doc.status != "current":
        raise ValueError("Effective document must be current")

    chunks = []

    for index, section in enumerate(sections, start=1):
        page = section.get("source_page")

        if not isinstance(page, int) or page < 1:
            raise ValueError("Valid source page required")

        chunks.append(
            Chunk(
                chunk_id=(
                    f"{effective_doc.doc_id}:"
                    f"v{effective_doc.version}:{index}"
                ),
                doc_id=effective_doc.doc_id,
                doc_title=effective_doc.title,
                version=effective_doc.version,
                effective_date=effective_doc.effective_date,
                status="current",
                page=page,
                section=section["section_id"],
                text=section["text"],
            )
        )

    return chunks


def replace_effective_document(
    base_retriever,
    effective_doc,
    sections,
    source_documents,
    store_path,
):
    """Build a replacement retrieval snapshot."""
    from app.knowledge_base.retrieval import HybridRetriever
    from app.knowledge_base.vector_store import VectorStore

    if not source_documents:
        raise ValueError("Source documents are required")

    original = base_retriever.docs.get(effective_doc.doc_id)

    if original is None:
        raise ValueError("Original document not found")

    permissions = intersect_permissions(
        [original, effective_doc, *source_documents]
    )

    effective_doc = effective_doc.model_copy(
        update={"allowed_roles": permissions}
    )

    replaced_ids = {
        effective_doc.doc_id,
        *(doc.doc_id for doc in source_documents),
    }

    chunks = [
        chunk for chunk in base_retriever.chunks
        if chunk.doc_id not in replaced_ids
    ]

    chunks.extend(
        build_effective_chunks(effective_doc, sections)
    )

    manifest = [
        doc for doc in base_retriever.docs.values()
        if doc.doc_id not in replaced_ids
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


from threading import Lock

_publish_lock = Lock()


def publish_effective_document(
    effective_doc,
    sections,
    source_documents,
    store_path,
):
    """Publish an approved effective document to live retrieval."""
    from app.knowledge_base.retrieval import (
        get_retriever,
        activate_retriever,
    )

    with _publish_lock:
        base = get_retriever()

        updated = replace_effective_document(
            base,
            effective_doc,
            sections,
            source_documents,
            store_path,
        )

        from app.knowledge_base.snapshot_storage import (
            persist_snapshot,
        )

        persist_snapshot(updated, store_path)

        activate_retriever(updated)

        return updated
