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
