from app.knowledge_base.ingestion import DocumentMeta
from app.knowledge_base.effective_documents import (
    intersect_permissions,
)


def make_doc(roles):
    return DocumentMeta(
        doc_id="test",
        title="Test Policy",
        version="1",
        filename="test.pdf",
        allowed_roles=roles,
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

    original = object()
    updated = object()

    monkeypatch.setattr(
        retrieval, "_active_retriever", original
    )

    def fake_replace(base, doc, sections, sources, path):
        assert base is original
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
        tmp_path / "published",
    )

    assert result is updated
    assert retrieval.get_retriever() is updated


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
            tmp_path / "failed",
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

    doc = make_doc(["admin"])
    sections = [
        {
            "section_id": "1",
            "text": "Returns allowed within 14 days.",
            "source_page": 1,
        }
    ]

    chunks = build_effective_chunks(doc, sections)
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
