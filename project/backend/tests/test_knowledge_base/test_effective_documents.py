import os

from app.knowledge_base.ingestion import DocumentMeta
from app.knowledge_base.effective_documents import (
    intersect_permissions,
)
from app.schemas.document_versions import EffectiveSection, SourceReference
from app.knowledge_base.version_resolution import apply_amendment_with_provenance


def make_doc(roles, doc_id="test", version="1", source_sha256=None):
    return DocumentMeta(
        doc_id=doc_id,
        title="Test Policy",
        version=version,
        filename="test.pdf",
        allowed_roles=roles,
        source_sha256=source_sha256,
    )


def test_permission_intersection():
    original = make_doc(["user", "hr", "admin"])
    amendment = make_doc(["hr", "admin"])

    assert intersect_permissions(
        [original, amendment]
    ) == ["admin", "hr"]


def test_wildcard_permissions():
    assert intersect_permissions([
        make_doc(["*"]),
        make_doc(["admin"]),
    ]) == ["admin"]


def test_default_deny():
    assert intersect_permissions([
        make_doc(["admin"]),
        make_doc([]),
    ]) == []


def test_no_sources():
    assert intersect_permissions([]) == []


def test_disjoint_permissions():
    assert intersect_permissions([
        make_doc(["hr"]),
        make_doc(["user"]),
    ]) == []


def test_effective_chunks():
    from app.knowledge_base.effective_documents import (
        build_effective_chunks,
    )

    doc = make_doc(["admin"])

    sections = [
        {
            "section_id": "1",
            "text": "Returns allowed within 14 days.",
            "source_page": 1,
        },
        {
            "section_id": "2",
            "text": "Refunds processed within 5 days.",
            "source_page": 2,
        },
    ]

    chunks = build_effective_chunks(doc, sections)

    assert len(chunks) == 2
    assert chunks[0].section == "1"
    assert chunks[0].status == "current"
    assert "14 days" in chunks[0].text
    assert "5 days" in chunks[1].text
    assert chunks[1].page == 2


def test_missing_source_page():
    import pytest
    from app.knowledge_base.effective_documents import (
        build_effective_chunks,
    )

    with pytest.raises(ValueError, match="source page"):
        build_effective_chunks(
            make_doc(["admin"]),
            [{"section_id": "1", "text": "Policy"}],
        )


def test_typed_effective_chunks_keep_all_page_and_non_pdf_references():
    from app.knowledge_base.effective_documents import build_effective_chunks

    source = make_doc(["admin"], doc_id="source", version="v1", source_sha256="a" * 64)
    effective = make_doc(["admin"], doc_id="effective", version="v2")
    multi_page = EffectiveSection(
        section_id="1",
        text="Policy text from two pages.",
        source_references=[
            SourceReference(
                source_document_id="source",
                source_version_id="v1",
                source_sha256="a" * 64,
                block_id="page-2",
                source_unit_index=2,
                source_page=2,
            ),
            SourceReference(
                source_document_id="source",
                source_version_id="v1",
                source_sha256="a" * 64,
                block_id="page-3",
                source_unit_index=3,
                source_page=3,
            ),
        ],
    )
    worksheet = EffectiveSection(
        section_id="2",
        text="Workbook policy.",
        source_references=[
            SourceReference(
                source_document_id="source",
                source_version_id="v1",
                source_sha256="a" * 64,
                block_id="sheet-row",
                source_unit_index=5,
                worksheet="Policy",
                row_start=10,
                row_end=12,
            )
        ],
    )

    chunks = build_effective_chunks(
        effective,
        [multi_page, worksheet],
        source_documents=[source],
    )

    assert chunks[0].page is None
    assert [ref.source_page for ref in chunks[0].source_references] == [2, 3]
    assert chunks[1].page is None
    assert chunks[1].source_references[0].worksheet == "Policy"
    assert chunks[1].source_references[0].row_start == 10


def test_typed_effective_chunks_validate_authoritative_source_identity():
    import pytest
    from app.knowledge_base.effective_documents import build_effective_chunks

    section = EffectiveSection(
        section_id="1",
        text="Policy text.",
        source_references=[
            SourceReference(
                source_document_id="source",
                source_version_id="v1",
                source_sha256="a" * 64,
                block_id="block-1",
                source_unit_index=1,
            )
        ],
    )

    with pytest.raises(ValueError, match="fingerprint"):
        build_effective_chunks(
            make_doc(["admin"]),
            [section],
            source_documents=[
                make_doc(
                    ["admin"],
                    doc_id="source",
                    version="v1",
                    source_sha256="b" * 64,
                )
            ],
        )


def test_effective_document_retrieval(tmp_path):
    from app.knowledge_base.effective_documents import (
        build_effective_chunks,
    )
    from app.knowledge_base.retrieval import HybridRetriever
    from app.knowledge_base.vector_store import VectorStore

    class TestEmbedder:
        def embed_queries(self, texts):
            return [[1.0, 0.0] for _ in texts]

        def embed_passages(self, texts):
            return [[1.0, 0.0] for _ in texts]

    doc = make_doc(["admin"])

    sections = [
        {
            "section_id": "1",
            "text": "Returns allowed within 14 days.",
            "source_page": 1,
        },
        {
            "section_id": "2",
            "text": "Refunds processed within 5 days.",
            "source_page": 2,
        },
    ]

    chunks = build_effective_chunks(doc, sections)
    embedder = TestEmbedder()

    store = VectorStore(tmp_path / "vectors")
    store.add_chunks(
        chunks,
        embedder.embed_passages(
            [c.index_text for c in chunks]
        ),
    )

    retriever = HybridRetriever(
        chunks=chunks,
        manifest=[doc],
        store=store,
        embedder=embedder,
    )

    evidence = retriever.search("Return policy", "admin")

    assert evidence
    assert any("14 days" in e.text for e in evidence)
    assert all(e.status == "current" for e in evidence)
    assert all("30 days" not in e.text for e in evidence)

    assert retriever.search("Return policy", "user") == []
    assert retriever.search("Return policy", None) == []


def test_replace_effective_document(tmp_path):
    from app.knowledge_base.effective_documents import (
        build_effective_chunks,
        replace_effective_document,
    )
    from app.knowledge_base.retrieval import HybridRetriever
    from app.knowledge_base.vector_store import VectorStore

    class TestEmbedder:
        def embed_queries(self, texts):
            return [[1.0, 0.0] for _ in texts]

        def embed_passages(self, texts):
            return [[1.0, 0.0] for _ in texts]

    original = make_doc(["admin", "user"])

    old_sections = [
        {
            "section_id": "1",
            "text": "Returns allowed within 30 days.",
            "source_page": 1,
        },
        {
            "section_id": "2",
            "text": "Receipt required.",
            "source_page": 1,
        },
    ]

    chunks = build_effective_chunks(original, old_sections)
    embedder = TestEmbedder()
    store = VectorStore(tmp_path / "original")

    store.add_chunks(
        chunks,
        embedder.embed_passages(
            [c.index_text for c in chunks]
        ),
    )

    base = HybridRetriever(
        chunks=chunks,
        manifest=[original],
        store=store,
        embedder=embedder,
    )

    amendment = original.model_copy(
        update={
            "doc_id": "amendment-1",
            "allowed_roles": ["admin"],
        }
    )

    effective = original.model_copy(
        update={"version": "2"}
    )

    new_sections = [
        {
            "section_id": "1",
            "text": "Returns allowed within 14 days.",
            "source_page": 1,
        },
        old_sections[1],
    ]

    updated = replace_effective_document(
        base,
        effective,
        new_sections,
        [amendment],
        tmp_path / "updated",
    )

    evidence = updated.search("Return policy", "admin")

    assert any("14 days" in e.text for e in evidence)
    assert all("30 days" not in e.text for e in evidence)
    assert any("Receipt required" in e.text for e in evidence)
    assert updated.search("Return policy", "user") == []
    assert updated.search("Return policy", None) == []

    assert any(
        "30 days" in e.text
        for e in base.search("Return policy", "admin")
    )


def test_replace_typed_sections_removes_superseded_evidence(tmp_path):
    from app.knowledge_base.effective_documents import (
        build_effective_chunks,
        replace_effective_document,
    )
    from app.knowledge_base.retrieval import HybridRetriever
    from app.knowledge_base.vector_store import VectorStore

    class TestEmbedder:
        def embed_queries(self, texts):
            return [[1.0, 0.0] for _ in texts]

        def embed_passages(self, texts):
            return [[1.0, 0.0] for _ in texts]

    original = make_doc(
        ["admin", "user"],
        doc_id="test",
        version="1",
        source_sha256="a" * 64,
    )
    amendment = make_doc(
        ["admin"],
        doc_id="amendment-1",
        version="2",
        source_sha256="b" * 64,
    )
    original_chunks = build_effective_chunks(
        original,
        [
            {"section_id": "1", "text": "Old rule: 30 days.", "source_page": 1},
            {"section_id": "2", "text": "Deleted rule: secret amount.", "source_page": 2},
        ],
    )
    embedder = TestEmbedder()
    original_store = VectorStore(tmp_path / "original-typed")
    original_store.add_chunks(
        original_chunks,
        embedder.embed_passages([chunk.index_text for chunk in original_chunks]),
    )
    base = HybridRetriever(
        chunks=original_chunks,
        manifest=[original],
        store=original_store,
        embedder=embedder,
    )

    amendment_sections = [
        EffectiveSection(
            section_id="1",
            text="Updated rule: 14 days.",
            source_references=[
                SourceReference(
                    source_document_id="amendment-1",
                    source_version_id="2",
                    source_sha256="b" * 64,
                    block_id="amendment-block",
                    source_unit_index=3,
                    source_page=3,
                )
            ],
        ),
    ]
    current_sections = [
        EffectiveSection(
            section_id=section_id,
            text=text,
            source_references=[
                SourceReference(
                    source_document_id="test",
                    source_version_id="1",
                    source_sha256="a" * 64,
                    block_id=f"original-{section_id}",
                    source_unit_index=page,
                    source_page=page,
                )
            ],
        )
        for section_id, text, page in (
            ("1", "Old rule: 30 days.", 1),
            ("2", "Deleted rule: secret amount.", 2),
        )
    ]
    sections = apply_amendment_with_provenance(
        current_sections,
        amendment_sections,
        approved_sections={"1", "2"},
        deleted_sections={"2"},
    )
    updated = replace_effective_document(
        base,
        original.model_copy(update={"version": "3"}),
        sections,
        [amendment],
        tmp_path / "updated-typed",
    )

    evidence = updated.search("rule days", "admin")
    assert len(evidence) == 1
    assert "14 days" in evidence[0].text
    assert "30 days" not in evidence[0].text
    assert all("secret amount" not in chunk.text for chunk in updated.chunks)
    assert evidence[0].source_references[0].source_document_id == "amendment-1"
    assert updated.search("rule days", "user") == []


def test_live_retriever_activation(monkeypatch):
    from app.knowledge_base import retrieval

    original = object()
    updated = object()

    monkeypatch.setattr(
        retrieval, "_active_retriever", None
    )

    monkeypatch.setattr(
        retrieval, "_get_base_retriever",
        lambda: original
    )

    assert retrieval.get_retriever() is original

    retrieval.activate_retriever(updated)

    assert retrieval.get_retriever() is updated
    assert retrieval.get_retriever() is not original


def test_publish_effective_document(monkeypatch, tmp_path):
    from app.knowledge_base import snapshot_storage

    monkeypatch.setattr(
        snapshot_storage,
        "persist_snapshot",
        lambda *args, **kwargs: None,
    )

    from app.knowledge_base import retrieval
    from app.knowledge_base import effective_documents

    monkeypatch.setattr(
        effective_documents,
        "EFFECTIVE_STORE_ROOT",
        tmp_path,
    )
    original = object()
    updated = object()
    store_paths = []

    monkeypatch.setattr(
        retrieval, "_active_retriever", original
    )

    def fake_replace(base, doc, sections, sources, path):
        assert base in (original, updated)
        store_paths.append(path)
        assert path.parent == tmp_path
        assert path.is_dir() and not path.is_symlink()
        if os.name != "nt":
            assert path.stat().st_mode & 0o777 == 0o700
        return updated

    monkeypatch.setattr(
        effective_documents,
        "replace_effective_document",
        fake_replace,
    )

    result = effective_documents.publish_effective_document(
        make_doc(["admin"]),
        [],
        [make_doc(["admin"])],
    )

    assert result is updated
    assert retrieval.get_retriever() is updated
    effective_documents.publish_effective_document(
        make_doc(["admin"]),
        [],
        [make_doc(["admin"])],
    )
    assert len(set(store_paths)) == 2


def test_failed_publication_preserves_snapshot(
    monkeypatch, tmp_path
):
    import pytest
    from app.knowledge_base import retrieval
    from app.knowledge_base import effective_documents

    original = object()

    monkeypatch.setattr(
        retrieval, "_active_retriever", original
    )
    monkeypatch.setattr(
        effective_documents,
        "EFFECTIVE_STORE_ROOT",
        tmp_path,
    )

    def failed_replace(*args):
        raise ValueError("Index construction failed")

    monkeypatch.setattr(
        effective_documents,
        "replace_effective_document",
        failed_replace,
    )

    with pytest.raises(ValueError):
        effective_documents.publish_effective_document(
            make_doc(["admin"]),
            [],
            [make_doc(["admin"])],
        )

    assert retrieval.get_retriever() is original


def test_persistent_snapshot_recovery(monkeypatch, tmp_path):
    from app.knowledge_base import retrieval
    from app.knowledge_base import snapshot_storage
    from app.knowledge_base.effective_documents import (
        build_effective_chunks,
    )
    from app.knowledge_base.vector_store import VectorStore

    class TestEmbedder:
        def embed_queries(self, texts):
            return [[1.0, 0.0] for _ in texts]

        def embed_passages(self, texts):
            return [[1.0, 0.0] for _ in texts]

    doc = make_doc(["admin"], source_sha256="e" * 64)
    sections = [
        EffectiveSection(
            section_id="1",
            text="Returns allowed within 14 days.",
            source_references=[
                SourceReference(
                    source_document_id=doc.doc_id,
                    source_version_id=doc.version,
                    source_sha256=doc.source_sha256,
                    block_id="approved-block",
                    source_unit_index=2,
                    source_page=2,
                )
            ],
        )
    ]

    chunks = build_effective_chunks(doc, sections, source_documents=[doc])
    embedder = TestEmbedder()

    store_path = tmp_path / "vectors"
    store = VectorStore(store_path)

    store.add_chunks(
        chunks,
        embedder.embed_passages(
            [c.index_text for c in chunks]
        ),
    )

    original = retrieval.HybridRetriever(
        chunks=chunks,
        manifest=[doc],
        store=store,
        embedder=embedder,
    )

    monkeypatch.setattr(
        snapshot_storage,
        "SNAPSHOT_ROOT",
        tmp_path / "snapshots",
    )

    monkeypatch.setattr(
        retrieval,
        "get_embedder",
        lambda: embedder,
    )

    snapshot_storage.persist_snapshot(
        original, store_path
    )

    # Simulate loss of the in-memory retriever.
    monkeypatch.setattr(
        retrieval, "_active_retriever", None
    )

    restored = retrieval.get_retriever()

    assert restored is not original

    evidence = restored.search(
        "Return policy", "admin"
    )

    assert any("14 days" in e.text for e in evidence)
    assert evidence[0].source_references[0].block_id == "approved-block"
    assert restored.search("Return policy", "user") == []
    assert restored.search("Return policy", None) == []


def test_retrieval_source_provenance(tmp_path):
    from app.knowledge_base.effective_documents import (
        build_effective_chunks,
    )
    from app.knowledge_base.retrieval import HybridRetriever
    from app.knowledge_base.vector_store import VectorStore

    class TestEmbedder:
        def embed_queries(self, texts):
            return [[1.0, 0.0] for _ in texts]

        def embed_passages(self, texts):
            return [[1.0, 0.0] for _ in texts]

    doc = make_doc(["admin"])

    sections = [
        {
            "section_id": "1",
            "text": "Returns allowed within 14 days.",
            "source_document_id": "amendment-1",
            "source_version": "2",
            "source_page": 3,
        }
    ]

    chunks = build_effective_chunks(doc, sections)
    embedder = TestEmbedder()
    store = VectorStore(tmp_path / "vectors")

    store.add_chunks(
        chunks,
        embedder.embed_passages(
            [c.index_text for c in chunks]
        ),
    )

    retriever = HybridRetriever(
        chunks=chunks,
        manifest=[doc],
        store=store,
        embedder=embedder,
    )

    evidence = retriever.search("Return policy", "admin")[0]

    assert evidence.source_document_id == "amendment-1"
    assert evidence.source_version == "2"
    assert evidence.source_page == 3
    assert evidence.doc_id == doc.doc_id
    assert evidence.version == doc.version


def test_typed_provenance_is_not_returned_to_unauthorized_role(tmp_path):
    from app.knowledge_base.effective_documents import build_effective_chunks
    from app.knowledge_base.retrieval import HybridRetriever
    from app.knowledge_base.vector_store import VectorStore

    class TestEmbedder:
        def embed_queries(self, texts):
            return [[1.0, 0.0] for _ in texts]

        def embed_passages(self, texts):
            return [[1.0, 0.0] for _ in texts]

    source = make_doc(
        ["admin"],
        doc_id="restricted-source",
        version="source-v1",
        source_sha256="c" * 64,
    )
    effective = make_doc(["admin"], doc_id="effective", version="v2")
    section = EffectiveSection(
        section_id="1",
        text="Confidential policy evidence.",
        source_references=[
            SourceReference(
                source_document_id="restricted-source",
                source_version_id="source-v1",
                source_sha256="c" * 64,
                block_id="private-block",
                source_unit_index=1,
                worksheet="HR",
            )
        ],
    )
    chunks = build_effective_chunks(
        effective,
        [section],
        source_documents=[source],
    )
    embedder = TestEmbedder()
    store = VectorStore(tmp_path / "typed-vectors")
    store.add_chunks(chunks, embedder.embed_passages([chunk.index_text for chunk in chunks]))
    retriever = HybridRetriever(
        chunks=chunks,
        manifest=[effective],
        store=store,
        embedder=embedder,
    )

    assert retriever.search("Confidential policy", "user") == []
    assert retriever.search("Confidential policy", None) == []
    assert retriever.search("Confidential policy", "admin")[0].source_references == (
        section.source_references
    )


def test_sequential_amendments_keep_source_refs_in_effective_chunks():
    from app.knowledge_base.effective_documents import build_effective_chunks

    def sourced_section(section_id, version_id, text, page):
        return EffectiveSection(
            section_id=section_id,
            text=text,
            source_references=[
                SourceReference(
                    source_document_id=f"source-{version_id}",
                    source_version_id=version_id,
                    source_sha256=version_id[-1] * 64,
                    block_id=f"{version_id}-{section_id}",
                    source_unit_index=page,
                    source_page=page,
                )
            ],
        )

    current = [sourced_section("1", "v1", "Original.", 1)]
    source_docs = [
        make_doc(
            ["admin"],
            doc_id=f"source-{version_id}",
            version=version_id,
            source_sha256=version_id[-1] * 64,
        )
        for version_id in ("v1", "v2", "v3", "v4")
    ]

    for version_id, text, page in (
        ("v2", "Second version.", 2),
        ("v3", "Third version.", 3),
        ("v4", "Fourth version.", 4),
    ):
        current = apply_amendment_with_provenance(
            current,
            [sourced_section("1", version_id, text, page)],
            approved_sections={"1"},
        )

    chunks = build_effective_chunks(
        make_doc(["admin"], doc_id="effective", version="v4"),
        current,
        source_documents=source_docs,
    )

    assert "Fourth version." in chunks[0].text
    assert chunks[0].source_references[0].source_version_id == "v4"
    assert chunks[0].source_references[0].source_page == 4
