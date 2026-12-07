"""Persistent storage for active retrieval snapshots."""

import json
import os
import tempfile
from pathlib import Path

from app.knowledge_base.preprocessing import save_chunks


SNAPSHOT_ROOT = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "processed"
    / "snapshots"
)


def persist_snapshot(retriever, store_path, root=None):
    """Persist snapshot metadata and atomically update its pointer."""

    root = Path(root or SNAPSHOT_ROOT)
    root.mkdir(parents=True, exist_ok=True, mode=0o700)

    snapshot = Path(
        tempfile.mkdtemp(prefix="snapshot-", dir=root)
    )

    manifest_path = snapshot / "manifest.json"
    chunks_path = snapshot / "chunks.json"

    manifest_path.write_text(
        json.dumps(
            {
                "documents": [
                    doc.model_dump(mode="json")
                    for doc in retriever.docs.values()
                ]
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    save_chunks(retriever.chunks, chunks_path)

    metadata = {
        "manifest_path": str(manifest_path.resolve()),
        "chunks_path": str(chunks_path.resolve()),
        "store_path": str(Path(store_path).resolve()),
    }

    fd, temporary_path = tempfile.mkstemp(
        prefix="active-", dir=root
    )

    with os.fdopen(fd, "w", encoding="utf-8") as file:
        json.dump(metadata, file, indent=2)
        file.flush()
        os.fsync(file.fileno())

    os.replace(temporary_path, root / "active.json")

    return metadata


def load_active_snapshot(root=None):
    """Load the last published retrieval snapshot."""

    root = Path(root or SNAPSHOT_ROOT)
    pointer = root / "active.json"

    if not pointer.exists():
        return None

    metadata = json.loads(
        pointer.read_text(encoding="utf-8")
    )

    from app.knowledge_base.retrieval import load_retriever

    retriever = load_retriever(
        manifest_path=metadata["manifest_path"],
        chunks_path=metadata["chunks_path"],
        store_path=metadata["store_path"],
    )

    if retriever.store.count() != len(retriever.chunks):
        raise RuntimeError("Invalid active retrieval snapshot")

    return retriever
