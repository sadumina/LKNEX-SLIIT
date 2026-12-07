"""Additive SQLite schema for document ownership and business lifecycle."""

import sqlite3
import json
from typing import get_args

from app.schemas.auth import UserRole
from app.schemas.document_versions import EffectiveSection, SourceReference

_ROLES = ", ".join(f"'{role}'" for role in get_args(UserRole))
_SCHEMA = f"""
CREATE TABLE IF NOT EXISTS documents (
    document_id TEXT PRIMARY KEY,
    title TEXT NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 200),
    owner_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS document_versions (
    version_id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL REFERENCES documents(document_id) ON DELETE RESTRICT,
    version_number INTEGER NOT NULL CHECK (version_number > 0),
    base_version_id TEXT,
    amendment_type TEXT NOT NULL CHECK (
        amendment_type IN ('initial', 'partial', 'full_replacement')
    ),
    original_filename TEXT NOT NULL CHECK (length(original_filename) BETWEEN 1 AND 255),
    storage_key TEXT NOT NULL UNIQUE,
    staging_key TEXT,
    media_type TEXT NOT NULL,
    size_bytes INTEGER NOT NULL CHECK (size_bytes BETWEEN 1 AND 26214400),
    source_sha256 TEXT NOT NULL CHECK (
        length(source_sha256) = 64 AND source_sha256 NOT GLOB '*[^0-9a-f]*'
    ),
    uploaded_by INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    business_status TEXT NOT NULL CHECK (business_status IN (
        'STORAGE_PENDING', 'PENDING_REVIEW', 'APPROVED', 'EFFECTIVE',
        'REJECTED', 'SUPERSEDED', 'FAILED'
    )),
    effective_date TEXT,
    revision INTEGER NOT NULL DEFAULT 1 CHECK (revision > 0),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE (document_id, version_number),
    UNIQUE (version_id, document_id),
    CHECK (
        (amendment_type = 'initial' AND base_version_id IS NULL)
        OR (amendment_type != 'initial' AND base_version_id IS NOT NULL)
    ),
    FOREIGN KEY (base_version_id, document_id)
        REFERENCES document_versions(version_id, document_id) ON DELETE RESTRICT
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_document_one_effective_version
    ON document_versions(document_id) WHERE business_status = 'EFFECTIVE';
CREATE INDEX IF NOT EXISTS idx_document_versions_status
    ON document_versions(business_status, updated_at);
CREATE INDEX IF NOT EXISTS idx_document_versions_base
    ON document_versions(document_id, base_version_id);

CREATE TABLE IF NOT EXISTS document_permissions (
    permission_id INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id TEXT NOT NULL REFERENCES documents(document_id) ON DELETE CASCADE,
    principal_type TEXT NOT NULL CHECK (principal_type IN ('role', 'user')),
    role TEXT CHECK (role IN ({_ROLES})),
    user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
    granted_by INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    granted_at TEXT NOT NULL,
    CHECK (
        (principal_type = 'role' AND role IS NOT NULL AND user_id IS NULL)
        OR (principal_type = 'user' AND user_id IS NOT NULL AND role IS NULL)
    )
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_document_permission_role
    ON document_permissions(document_id, role) WHERE principal_type = 'role';
CREATE UNIQUE INDEX IF NOT EXISTS idx_document_permission_user
    ON document_permissions(document_id, user_id) WHERE principal_type = 'user';
CREATE INDEX IF NOT EXISTS idx_document_permissions_user
    ON document_permissions(user_id, document_id);

CREATE TABLE IF NOT EXISTS document_reviewer_grants (
    grant_id INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id TEXT NOT NULL REFERENCES documents(document_id) ON DELETE CASCADE,
    version_id TEXT,
    reviewer_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    can_review_extraction INTEGER NOT NULL CHECK (can_review_extraction IN (0, 1)),
    can_approve_business INTEGER NOT NULL CHECK (can_approve_business IN (0, 1)),
    granted_by INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    granted_at TEXT NOT NULL,
    CHECK (can_review_extraction = 1 OR can_approve_business = 1),
    FOREIGN KEY (version_id, document_id)
        REFERENCES document_versions(version_id, document_id) ON DELETE CASCADE
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_reviewer_document_grant
    ON document_reviewer_grants(document_id, reviewer_user_id)
    WHERE version_id IS NULL;
CREATE UNIQUE INDEX IF NOT EXISTS idx_reviewer_version_grant
    ON document_reviewer_grants(document_id, version_id, reviewer_user_id)
    WHERE version_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_reviewer_user
    ON document_reviewer_grants(reviewer_user_id, document_id, version_id);

CREATE TABLE IF NOT EXISTS document_reviews (
    review_id INTEGER PRIMARY KEY AUTOINCREMENT,
    version_id TEXT NOT NULL UNIQUE
        REFERENCES document_versions(version_id) ON DELETE RESTRICT,
    reviewer_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    decision TEXT NOT NULL CHECK (decision IN ('approve', 'reject')),
    notes TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS document_audit_events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id TEXT NOT NULL REFERENCES documents(document_id) ON DELETE RESTRICT,
    version_id TEXT REFERENCES document_versions(version_id) ON DELETE RESTRICT,
    actor_user_id INTEGER REFERENCES users(id) ON DELETE RESTRICT,
    event_type TEXT NOT NULL,
    metadata TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS document_effective_sections (
    version_id TEXT NOT NULL REFERENCES document_versions(version_id) ON DELETE RESTRICT,
    document_id TEXT NOT NULL REFERENCES documents(document_id) ON DELETE RESTRICT,
    section_id TEXT NOT NULL,
    text TEXT NOT NULL,
    source_references TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (version_id, section_id),
    FOREIGN KEY (version_id, document_id)
        REFERENCES document_versions(version_id, document_id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS document_amendment_reviews (
    version_id TEXT NOT NULL REFERENCES document_versions(version_id) ON DELETE RESTRICT,
    document_id TEXT NOT NULL REFERENCES documents(document_id) ON DELETE RESTRICT,
    section_id TEXT NOT NULL,
    change_type TEXT NOT NULL CHECK (
        change_type IN ('added', 'modified', 'unchanged', 'deleted')
    ),
    original_text TEXT,
    proposed_text TEXT,
    original_source_references TEXT NOT NULL,
    proposed_source_references TEXT NOT NULL,
    decision TEXT CHECK (decision IN ('accepted', 'rejected') OR decision IS NULL),
    comment TEXT,
    reviewer_user_id INTEGER REFERENCES users(id) ON DELETE RESTRICT,
    reviewed_at TEXT,
    PRIMARY KEY (version_id, section_id),
    FOREIGN KEY (version_id, document_id)
        REFERENCES document_versions(version_id, document_id) ON DELETE RESTRICT,
    CHECK (
        (decision IS NULL AND reviewer_user_id IS NULL AND reviewed_at IS NULL)
        OR (decision IS NOT NULL AND reviewer_user_id IS NOT NULL AND reviewed_at IS NOT NULL)
    )
);
CREATE INDEX IF NOT EXISTS idx_document_audit_document
    ON document_audit_events(document_id, event_id);
CREATE INDEX IF NOT EXISTS idx_document_audit_version
    ON document_audit_events(version_id, event_id);
"""


def init_document_vault_db(connection: sqlite3.Connection) -> None:
    """Create vault tables and indexes without altering existing data."""
    connection.executescript(_SCHEMA)


class VaultVersionAuthority:
    """Expose the vault's immutable version rows to amendment resolution."""

    _STATUS = {
        "EFFECTIVE": "effective",
        "PENDING_REVIEW": "proposed",
        "APPROVED": "proposed",
        "SUPERSEDED": "superseded",
        "REJECTED": "rejected",
        "FAILED": "rejected",
        "STORAGE_PENDING": "proposed",
    }

    def get_version(
        self, connection: sqlite3.Connection, version_id: str
    ) -> dict[str, object] | None:
        row = connection.execute(
            "SELECT * FROM document_versions WHERE version_id = ?", (version_id,)
        ).fetchone()
        if row is None:
            return None
        return {
            "document_id": row["document_id"],
            "version_id": row["version_id"],
            "parent_version_id": row["base_version_id"],
            "version_number": str(row["version_number"]),
            "upload_kind": (
                "original" if row["amendment_type"] == "initial" else "amendment"
            ),
            "status": self._STATUS[row["business_status"]],
            "sha256": row["source_sha256"],
            "effective_date": row["effective_date"],
        }

    @staticmethod
    def current_version_id(
        connection: sqlite3.Connection, document_id: str
    ) -> str | None:
        row = connection.execute(
            """SELECT version_id FROM document_versions
               WHERE document_id = ? AND business_status = 'EFFECTIVE'""",
            (document_id,),
        ).fetchone()
        return row["version_id"] if row is not None else None


def load_effective_sections(
    connection: sqlite3.Connection, version_id: str
) -> list[EffectiveSection] | None:
    rows = connection.execute(
        """SELECT section_id, text, source_references
           FROM document_effective_sections WHERE version_id = ? ORDER BY rowid""",
        (version_id,),
    ).fetchall()
    if not rows:
        return None
    return [
        EffectiveSection(
            section_id=row["section_id"],
            text=row["text"],
            source_references=json.loads(row["source_references"]),
        )
        for row in rows
    ]


def persist_effective_sections(
    connection: sqlite3.Connection,
    document_id: str,
    version_id: str,
    sections: list[EffectiveSection],
    created_at: str,
) -> None:
    """Persist a resolved artifact once, within the caller's activation transaction."""
    if not sections:
        raise ValueError("An effective document must contain at least one section")
    section_ids = [section.section_id for section in sections]
    if len(section_ids) != len(set(section_ids)):
        raise ValueError("Effective section IDs must be unique")
    existing = load_effective_sections(connection, version_id)
    if existing is not None:
        if existing != sections:
            raise ValueError("Effective section artifact is immutable")
        return
    connection.executemany(
        """INSERT INTO document_effective_sections
           (version_id, document_id, section_id, text, source_references, created_at)
           VALUES (?, ?, ?, ?, ?, ?)""",
        [
            (
                version_id,
                document_id,
                section.section_id,
                section.text,
                json.dumps(
                    [reference.model_dump(mode="json") for reference in section.source_references],
                    ensure_ascii=False,
                    separators=(",", ":"),
                ),
                created_at,
            )
            for section in sections
        ],
    )


def persist_amendment_review(
    connection: sqlite3.Connection,
    document_id: str,
    version_id: str,
    changes: list[dict[str, object]],
    decisions: dict[str, tuple[str, str | None]],
    reviewer_user_id: int,
    reviewed_at: str,
) -> None:
    """Store the exact reviewed comparison and explicit decisions immutably."""
    expected = {
        str(change["section_id"])
        for change in changes
        if bool(change["required"])
    }
    if set(decisions) != expected:
        raise ValueError("Every proposed change must have one explicit decision")
    if connection.execute(
        "SELECT 1 FROM document_amendment_reviews WHERE version_id = ? LIMIT 1",
        (version_id,),
    ).fetchone():
        raise ValueError("Amendment review snapshot already exists")

    values = []
    for change in changes:
        section_id = str(change["section_id"])
        decision_comment = decisions.get(section_id)
        values.append(
            (
                version_id,
                document_id,
                section_id,
                str(change["change_type"]),
                change.get("original_text"),
                change.get("proposed_text"),
                json.dumps(change.get("original_source_references", []), separators=(",", ":")),
                json.dumps(change.get("proposed_source_references", []), separators=(",", ":")),
                decision_comment[0] if decision_comment else None,
                decision_comment[1] if decision_comment else None,
                reviewer_user_id if decision_comment else None,
                reviewed_at if decision_comment else None,
            )
        )
    connection.executemany(
        """INSERT INTO document_amendment_reviews
           (version_id, document_id, section_id, change_type, original_text,
            proposed_text, original_source_references, proposed_source_references,
            decision, comment, reviewer_user_id, reviewed_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        values,
    )


def validate_source_lineage(
    connection: sqlite3.Connection,
    document_id: str,
    effective_version_id: str,
    source_references: list[SourceReference],
) -> None:
    """Require each citation to identify an immutable ancestor in this document."""
    lineage: dict[str, str] = {}
    version_id: str | None = effective_version_id
    while version_id is not None:
        if version_id in lineage:
            raise ValueError("Document version lineage contains a cycle")
        row = connection.execute(
            """SELECT document_id, version_id, base_version_id, source_sha256
               FROM document_versions WHERE version_id = ?""",
            (version_id,),
        ).fetchone()
        if row is None or row["document_id"] != document_id:
            raise ValueError("Document version lineage is incomplete")
        lineage[version_id] = row["source_sha256"]
        version_id = row["base_version_id"]

    for source in source_references:
        if source.source_document_id != document_id:
            raise ValueError("Section source belongs to a different document")
        if lineage.get(source.source_version_id) != source.source_sha256:
            raise ValueError("Section source is outside the amendment lineage")
