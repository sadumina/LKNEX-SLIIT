"""Additive SQLite schema for document ownership and business lifecycle."""

import sqlite3
from typing import get_args

from app.schemas.auth import UserRole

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
CREATE INDEX IF NOT EXISTS idx_document_audit_document
    ON document_audit_events(document_id, event_id);
CREATE INDEX IF NOT EXISTS idx_document_audit_version
    ON document_audit_events(version_id, event_id);
"""


def init_document_vault_db(connection: sqlite3.Connection) -> None:
    """Create vault tables and indexes without altering existing data."""
    connection.executescript(_SCHEMA)
