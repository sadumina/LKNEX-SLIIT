"""SQLite source of truth for governed documents, versions, changes, and audits."""

import json
import sqlite3
import uuid
from typing import Any

from app.database.db import utc_now


_SCHEMA = """
CREATE TABLE IF NOT EXISTS governed_documents (
    document_id        TEXT PRIMARY KEY,
    title              TEXT NOT NULL,
    category           TEXT NOT NULL CHECK (category IN ('Policy','Procedure','Handbook','Standard')),
    owner_id           INTEGER NOT NULL REFERENCES users(id),
    owner_email        TEXT NOT NULL,
    access_level       TEXT NOT NULL CHECK (access_level IN ('All employees','HR only','Managers and HR')),
    status             TEXT NOT NULL DEFAULT 'pending_review' CHECK (status IN ('active','pending_review','superseded','processing')),
    current_version_id TEXT,
    description        TEXT NOT NULL DEFAULT '',
    created_at         TEXT NOT NULL,
    updated_at         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS governed_document_versions (
    version_id          TEXT PRIMARY KEY,
    document_id         TEXT NOT NULL REFERENCES governed_documents(document_id) ON DELETE CASCADE,
    parent_version_id   TEXT REFERENCES governed_document_versions(version_id),
    version_number      TEXT NOT NULL,
    upload_kind         TEXT NOT NULL CHECK (upload_kind IN ('original','amendment')),
    filename            TEXT NOT NULL,
    storage_path        TEXT NOT NULL,
    content_type        TEXT NOT NULL,
    sha256              TEXT NOT NULL,
    effective_date      TEXT NOT NULL,
    status              TEXT NOT NULL DEFAULT 'proposed' CHECK (status IN ('effective','proposed','superseded','rejected')),
    processing_status   TEXT NOT NULL,
    extraction_quality  INTEGER NOT NULL DEFAULT 0 CHECK (extraction_quality BETWEEN 0 AND 100),
    extracted_text      TEXT NOT NULL DEFAULT '',
    uploaded_by         TEXT NOT NULL,
    uploaded_at         TEXT NOT NULL,
    reviewed_by         TEXT,
    reviewed_at         TEXT,
    review_notes        TEXT,
    assigned_reviewer   TEXT,
    assigned_at         TEXT,
    review_started_at   TEXT,
    indexed_chunk_count INTEGER NOT NULL DEFAULT 0,
    UNIQUE (document_id, version_number)
);

CREATE TABLE IF NOT EXISTS governed_document_changes (
    change_id       TEXT PRIMARY KEY,
    version_id      TEXT NOT NULL REFERENCES governed_document_versions(version_id) ON DELETE CASCADE,
    section_key     TEXT NOT NULL,
    change_type     TEXT NOT NULL CHECK (change_type IN ('added','modified','removed','unchanged')),
    old_content     TEXT,
    proposed_content TEXT,
    summary         TEXT NOT NULL,
    required        INTEGER NOT NULL DEFAULT 1 CHECK (required IN (0,1)),
    reviewer        TEXT,
    decision        TEXT CHECK (decision IN ('accepted','rejected')),
    comment         TEXT,
    decided_at      TEXT
);

CREATE TABLE IF NOT EXISTS governed_document_audit_events (
    event_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id TEXT NOT NULL REFERENCES governed_documents(document_id) ON DELETE CASCADE,
    version_id  TEXT REFERENCES governed_document_versions(version_id) ON DELETE CASCADE,
    actor       TEXT NOT NULL,
    event       TEXT NOT NULL,
    details     TEXT,
    created_at  TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_governed_documents_status ON governed_documents(status);
CREATE INDEX IF NOT EXISTS idx_governed_versions_document ON governed_document_versions(document_id, uploaded_at DESC);
CREATE INDEX IF NOT EXISTS idx_governed_changes_version ON governed_document_changes(version_id);
CREATE INDEX IF NOT EXISTS idx_governed_audit_document ON governed_document_audit_events(document_id, event_id DESC);
"""


def init_document_schema(connection: sqlite3.Connection) -> None:
    connection.executescript(_SCHEMA)
    columns = {row["name"] for row in connection.execute("PRAGMA table_info(governed_document_versions)")}
    for name, definition in (
        ("assigned_reviewer", "TEXT"),
        ("assigned_at", "TEXT"),
        ("review_started_at", "TEXT"),
    ):
        if name not in columns:
            connection.execute(f"ALTER TABLE governed_document_versions ADD COLUMN {name} {definition}")
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_governed_versions_review_queue "
        "ON governed_document_versions(status, assigned_reviewer, uploaded_at DESC)"
    )


def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12].upper()}"


def log_event(connection: sqlite3.Connection, document_id: str, version_id: str | None, actor: str, event: str, details: Any = None) -> None:
    connection.execute(
        "INSERT INTO governed_document_audit_events (document_id, version_id, actor, event, details, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (document_id, version_id, actor, event, json.dumps(details, default=str) if details is not None else None, utc_now()),
    )


def next_version(connection: sqlite3.Connection, document_id: str) -> str:
    rows = connection.execute("SELECT version_number FROM governed_document_versions WHERE document_id = ?", (document_id,))
    numbers = []
    for row in rows:
        try:
            numbers.append(float(row["version_number"].lstrip("v")))
        except ValueError:
            continue
    return f"v{(max(numbers) + 0.1 if numbers else 1.0):.1f}"


def create_document_version(connection: sqlite3.Connection, *, document_id: str | None, version_id: str | None = None, title: str, category: str, owner_id: int, owner_email: str, access_level: str, upload_kind: str, parent_version_id: str | None, filename: str, storage_path: str, content_type: str, sha256: str, effective_date: str, extracted_text: str, extraction_quality: int, processing_status: str) -> tuple[str, str, str]:
    now = utc_now()
    document_id = document_id or new_id("DOC")
    version_id = version_id or new_id("VER")
    with connection:
        existing = connection.execute("SELECT document_id FROM governed_documents WHERE document_id = ?", (document_id,)).fetchone()
        if existing is None:
            connection.execute(
                "INSERT INTO governed_documents (document_id, title, category, owner_id, owner_email, access_level, status, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, 'pending_review', ?, ?)",
                (document_id, title, category, owner_id, owner_email, access_level, now, now),
            )
        version_number = next_version(connection, document_id)
        connection.execute(
            "INSERT INTO governed_document_versions (version_id, document_id, parent_version_id, version_number, upload_kind, filename, storage_path, content_type, sha256, effective_date, processing_status, extraction_quality, extracted_text, uploaded_by, uploaded_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (version_id, document_id, parent_version_id, version_number, upload_kind, filename, storage_path, content_type, sha256, effective_date, processing_status, extraction_quality, extracted_text, owner_email, now),
        )
        connection.execute("UPDATE governed_documents SET title = ?, category = ?, access_level = ?, status = 'pending_review', updated_at = ? WHERE document_id = ?", (title, category, access_level, now, document_id))
        log_event(connection, document_id, version_id, owner_email, "version_uploaded", {"version": version_number, "processing_status": processing_status})
    return document_id, version_id, version_number


def replace_changes(connection: sqlite3.Connection, version_id: str, changes: list[dict]) -> None:
    with connection:
        connection.execute("DELETE FROM governed_document_changes WHERE version_id = ?", (version_id,))
        connection.executemany(
            "INSERT INTO governed_document_changes (change_id, version_id, section_key, change_type, old_content, proposed_content, summary, required) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [(new_id("CHG"), version_id, item["section"], item["type"], item.get("old_content"), item.get("proposed_content"), item["summary"], int(item.get("required", True))) for item in changes],
        )


def list_documents(connection: sqlite3.Connection) -> list[dict]:
    rows = connection.execute(
        "SELECT d.*, v.version_number, v.extraction_quality FROM governed_documents d LEFT JOIN governed_document_versions v ON v.version_id = COALESCE(d.current_version_id, (SELECT version_id FROM governed_document_versions WHERE document_id = d.document_id ORDER BY uploaded_at DESC LIMIT 1)) ORDER BY d.updated_at DESC"
    )
    return [_document_row(connection, row) for row in rows]


def get_document(connection: sqlite3.Connection, document_id: str) -> dict | None:
    row = connection.execute(
        "SELECT d.*, v.version_number, v.extraction_quality FROM governed_documents d LEFT JOIN governed_document_versions v ON v.version_id = COALESCE(d.current_version_id, (SELECT version_id FROM governed_document_versions WHERE document_id = d.document_id ORDER BY uploaded_at DESC LIMIT 1)) WHERE d.document_id = ?", (document_id,)
    ).fetchone()
    return _document_row(connection, row) if row else None


def _document_row(connection: sqlite3.Connection, row: sqlite3.Row) -> dict:
    return {
        "id": row["document_id"], "title": row["title"], "type": row["category"], "owner": row["owner_email"],
        "currentVersion": row["version_number"] or "Pending", "updatedAt": row["updated_at"][:10], "status": row["status"],
        "access": row["access_level"], "extractionQuality": row["extraction_quality"] or 0, "description": row["description"],
        "versions": list_versions(connection, row["document_id"]),
    }


def list_versions(connection: sqlite3.Connection, document_id: str) -> list[dict]:
    rows = connection.execute("SELECT * FROM governed_document_versions WHERE document_id = ? ORDER BY uploaded_at DESC", (document_id,))
    return [{"id": row["version_id"], "version": row["version_number"], "status": row["status"], "uploadedAt": row["uploaded_at"][:10], "effectiveDate": row["effective_date"], "reviewer": row["reviewed_by"], "assignedReviewer": row["assigned_reviewer"], "uploadedBy": row["uploaded_by"], "extractionQuality": row["extraction_quality"], "processingStatus": row["processing_status"], "indexedChunkCount": row["indexed_chunk_count"]} for row in rows]


def get_version(connection: sqlite3.Connection, version_id: str) -> dict | None:
    row = connection.execute("SELECT * FROM governed_document_versions WHERE version_id = ?", (version_id,)).fetchone()
    return dict(row) if row else None


def current_version_id(connection: sqlite3.Connection, document_id: str) -> str | None:
    row = connection.execute(
        "SELECT current_version_id FROM governed_documents WHERE document_id = ?",
        (document_id,),
    ).fetchone()
    return row["current_version_id"] if row else None


def list_version_changes(connection: sqlite3.Connection, version_id: str) -> list[dict]:
    rows = connection.execute(
        "SELECT * FROM governed_document_changes WHERE version_id = ? ORDER BY rowid",
        (version_id,),
    )
    return [dict(row) for row in rows]


def latest_proposed_version(connection: sqlite3.Connection, document_id: str) -> dict | None:
    row = connection.execute("SELECT * FROM governed_document_versions WHERE document_id = ? AND status = 'proposed' ORDER BY uploaded_at DESC LIMIT 1", (document_id,)).fetchone()
    return dict(row) if row else None


def comparison(connection: sqlite3.Connection, document_id: str) -> dict | None:
    proposed = latest_proposed_version(connection, document_id)
    if proposed is None:
        return None
    parent = get_version(connection, proposed["parent_version_id"]) if proposed["parent_version_id"] else None
    rows = connection.execute("SELECT * FROM governed_document_changes WHERE version_id = ? ORDER BY rowid", (proposed["version_id"],))
    return {
        "documentId": document_id, "proposedVersionId": proposed["version_id"], "currentVersion": parent["version_number"] if parent else "None",
        "proposedVersion": proposed["version_number"], "currentEffectiveDate": parent["effective_date"] if parent else proposed["effective_date"],
        "proposedEffectiveDate": proposed["effective_date"], "partialAmendment": proposed["upload_kind"] == "amendment",
        "uploadedBy": proposed["uploaded_by"], "assignedReviewer": proposed["assigned_reviewer"],
        "qualityWarnings": (["This is a partial amendment. Omitted sections are preserved and are not classified as removed."] if proposed["upload_kind"] == "amendment" else []) + (["Extraction quality is below the recommended threshold; verify the original file."] if proposed["extraction_quality"] < 80 else []),
        "changes": [{"id": row["change_id"], "section": row["section_key"], "type": row["change_type"], "oldContent": row["old_content"], "proposedContent": row["proposed_content"], "summary": row["summary"], "required": bool(row["required"]), "decision": row["decision"], "comment": row["comment"]} for row in rows],
    }


def list_review_queue(connection: sqlite3.Connection) -> list[dict]:
    rows = connection.execute(
        "SELECT v.version_id, v.document_id, v.version_number, v.uploaded_by, v.uploaded_at, v.effective_date, "
        "v.assigned_reviewer, v.assigned_at, d.title, d.category, d.access_level "
        "FROM governed_document_versions v JOIN governed_documents d ON d.document_id = v.document_id "
        "WHERE v.status = 'proposed' ORDER BY v.uploaded_at DESC"
    )
    return [
        {
            "documentId": row["document_id"],
            "versionId": row["version_id"],
            "title": row["title"],
            "version": row["version_number"],
            "uploadedBy": row["uploaded_by"],
            "assignedReviewer": row["assigned_reviewer"],
            "uploadedAt": row["uploaded_at"],
            "effectiveDate": row["effective_date"],
            "status": "in_review" if row["assigned_reviewer"] else "pending",
        }
        for row in rows
    ]


def claim_review(connection: sqlite3.Connection, version_id: str, reviewer: str) -> dict:
    now = utc_now()
    with connection:
        version = get_version(connection, version_id)
        if version is None or version["status"] != "proposed":
            raise ValueError("Version does not exist or is not pending review")
        if version["uploaded_by"] == reviewer:
            raise ValueError("The uploader cannot review their own document")
        if version["assigned_reviewer"] not in (None, reviewer):
            raise ValueError("This review is already assigned to another reviewer")
        updated = connection.execute(
            "UPDATE governed_document_versions SET assigned_reviewer = ?, assigned_at = COALESCE(assigned_at, ?), "
            "review_started_at = COALESCE(review_started_at, ?) WHERE version_id = ? AND status = 'proposed' "
            "AND (assigned_reviewer IS NULL OR assigned_reviewer = ?)",
            (reviewer, now, now, version_id, reviewer),
        )
        if updated.rowcount != 1:
            raise ValueError("The review could not be claimed")
        log_event(connection, version["document_id"], version_id, reviewer, "review_claimed")
    return {"versionId": version_id, "assignedReviewer": reviewer, "status": "in_review"}


def assert_reviewer(version: dict, reviewer: str) -> None:
    if version["uploaded_by"] == reviewer:
        raise ValueError("The uploader cannot review or approve their own document")
    if version["assigned_reviewer"] != reviewer:
        raise ValueError("Claim this review before recording decisions")


def decide_change(connection: sqlite3.Connection, change_id: str, reviewer: str, decision: str, comment: str | None) -> dict:
    with connection:
        row = connection.execute("SELECT c.*, v.document_id FROM governed_document_changes c JOIN governed_document_versions v ON v.version_id = c.version_id WHERE c.change_id = ?", (change_id,)).fetchone()
        if row is None:
            raise KeyError(change_id)
        version = get_version(connection, row["version_id"])
        assert_reviewer(version, reviewer)
        connection.execute("UPDATE governed_document_changes SET reviewer = ?, decision = ?, comment = ?, decided_at = ? WHERE change_id = ?", (reviewer, decision, comment, utc_now(), change_id))
        log_event(connection, row["document_id"], row["version_id"], reviewer, "change_reviewed", {"change_id": change_id, "decision": decision})
    return {"changeId": change_id, "decision": decision}


def review_readiness(connection: sqlite3.Connection, version_id: str) -> tuple[int, int, int]:
    row = connection.execute("SELECT COUNT(*) total, SUM(CASE WHEN decision IS NOT NULL THEN 1 ELSE 0 END) reviewed, SUM(CASE WHEN decision = 'rejected' THEN 1 ELSE 0 END) rejected FROM governed_document_changes WHERE version_id = ? AND required = 1", (version_id,)).fetchone()
    return int(row["total"] or 0), int(row["reviewed"] or 0), int(row["rejected"] or 0)


def activate_version(connection: sqlite3.Connection, version_id: str, reviewer: str, notes: str | None, indexed_chunks: int) -> dict:
    total, reviewed, rejected = review_readiness(connection, version_id)
    if total == 0 or reviewed != total:
        raise ValueError("All required changes must be reviewed before activation")
    if rejected:
        raise ValueError("Rejected changes require a revised upload before activation")
    version = get_version(connection, version_id)
    if version is None or version["status"] != "proposed":
        raise ValueError("Version does not exist or is not proposed")
    assert_reviewer(version, reviewer)
    now = utc_now()
    with connection:
        connection.execute("UPDATE governed_document_versions SET status = 'superseded' WHERE document_id = ? AND status = 'effective'", (version["document_id"],))
        connection.execute("UPDATE governed_document_versions SET status = 'effective', reviewed_by = ?, reviewed_at = ?, review_notes = ?, indexed_chunk_count = ? WHERE version_id = ?", (reviewer, now, notes, indexed_chunks, version_id))
        connection.execute("UPDATE governed_documents SET status = 'active', current_version_id = ?, updated_at = ? WHERE document_id = ?", (version_id, now, version["document_id"]))
        log_event(connection, version["document_id"], version_id, reviewer, "version_activated", {"indexed_chunks": indexed_chunks})
    return {"documentId": version["document_id"], "versionId": version_id, "status": "effective", "indexedChunkCount": indexed_chunks}


def reject_version(connection: sqlite3.Connection, version_id: str, reviewer: str, notes: str | None) -> dict:
    version = get_version(connection, version_id)
    if version is None or version["status"] != "proposed":
        raise ValueError("Version does not exist or is not proposed")
    assert_reviewer(version, reviewer)
    with connection:
        connection.execute("UPDATE governed_document_versions SET status = 'rejected', reviewed_by = ?, reviewed_at = ?, review_notes = ? WHERE version_id = ?", (reviewer, utc_now(), notes, version_id))
        active = connection.execute("SELECT version_id FROM governed_document_versions WHERE document_id = ? AND status = 'effective'", (version["document_id"],)).fetchone()
        connection.execute("UPDATE governed_documents SET status = ?, updated_at = ? WHERE document_id = ?", ("active" if active else "superseded", utc_now(), version["document_id"]))
        log_event(connection, version["document_id"], version_id, reviewer, "version_rejected", {"notes": notes})
    return {"documentId": version["document_id"], "versionId": version_id, "status": "rejected"}
