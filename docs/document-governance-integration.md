# Document Governance Integration

The HR Document Governance workspace is backed by SQLite and an isolated ChromaDB collection.

## Security boundary

- Vault, history, and upload endpoints require an authenticated `hr` or `hr_reviewer` account.
- Comparison, claim, change-decision, activation, and rejection endpoints require `hr_reviewer`.
- Reviewer assignment is explicit and server-side. The uploader cannot claim or decide their own version.
- A proposed version must be claimed before decisions are accepted; the conditional assignment prevents concurrent reviewers from owning the same review.
- Pending and rejected versions are stored in SQLite and on disk but are never indexed.
- Activation requires every required detected change to be accepted.
- Activation records the reviewer and audit event before the UI displays success.
- Approved chunks are stored in the `aegis_governed_chunks` ChromaDB collection.
- The existing chatbot retriever does not query this collection yet. This is intentional: retrieval must first map the authenticated role to permitted document IDs from SQLite.

## Storage ownership

SQLite is the source of truth for:

- Document metadata and access level.
- Immutable versions and processing state.
- Extracted text and extraction quality.
- Detected changes and reviewer decisions.
- Effective/superseded status.
- Audit events and Chroma indexing counts.

Uploaded files are stored under `project/backend/data/governed_documents/`, which is ignored by Git. Chroma persists vectors under the existing ignored processed-data directory.

## API contract

| Method | Route | Purpose |
|---|---|---|
| `GET` | `/api/documents` | List governed documents and versions. |
| `POST` | `/api/documents` | Upload and process an original or amendment. |
| `GET` | `/api/documents/reviews` | List the pending reviewer queue (`hr_reviewer` only). |
| `POST` | `/api/documents/versions/{version_id}/claim` | Atomically assign an unowned review to the current reviewer. |
| `GET` | `/api/documents/{document_id}` | Read document metadata and history. |
| `GET` | `/api/documents/{document_id}/versions` | Read immutable version history. |
| `GET` | `/api/documents/{document_id}/comparison` | Read the latest proposed comparison and saved decisions. |
| `POST` | `/api/documents/changes/{change_id}/decision` | Persist an accept/reject decision and comment. |
| `POST` | `/api/documents/versions/{version_id}/approve` | Activate and index an accepted version. |
| `POST` | `/api/documents/versions/{version_id}/reject` | Reject a proposed version. |

The upload endpoint currently accepts base64 file content in JSON to avoid adding a multipart runtime dependency. The request is limited to 15 MB. A production deployment should move direct file transfer to encrypted object storage with signed uploads.

## Processing support

- TXT: native extraction.
- PDF: PyMuPDF with the existing pypdf fallback.
- DOCX: standard-library XML extraction.
- PNG/JPG: accepted and persisted, but marked with a quality warning because OCR is not implemented.

Partial amendments never classify omitted content as removed. Full versions may produce removed-section changes.

## Gap 1 amendment-resolution bridge

`app.services.amendment_resolution.AmendmentResolutionService` builds a typed
section comparison and resolves only changes whose existing
`governed_document_changes` rows exactly match that comparison and have an
explicit accepted or rejected decision. Rejected changes preserve their prior
content and provenance. Deletions must be explicitly supplied and persisted as
`removed` changes; omission from a partial amendment is not a deletion.

The bridge re-reads both version records from SQLite, verifies the expected
current parent, fingerprints, document identity and finalized extraction, and
rejects stale or ambiguous change mappings. It returns `EffectiveSection`
values only. It does not publish to Chroma, update active retrieval state, or
activate a version.

Member 3 must connect these fail-closed interfaces before using the bridge:

- `AmendmentAccessPolicy.is_authorized(connection, account, document_id, parent_version_id, amendment_version_id) -> bool`
- `CurrentEffectiveDocumentProvider.get_current_effective_document(connection, document_id, version_id) -> CurrentEffectiveDocument | None`. Return the authoritative active section set, including historical source references.
- `AmendmentActivationPolicy.may_prepare_activation(connection, account, document_id, parent_version_id, amendment_version_id, approved_sections, deleted_sections) -> bool`
- `ApprovedContentProvider.get_approved_content(connection, version_id) -> ApprovedContent | None`. The default adapter uses `ExtractionService.get_approved_content`, which returns only finalized extraction review output.

The access, current-state and activation interfaces deny or return unavailable
by default. The activation policy is only a gate; it does not perform
publication or activation. A caller must persist the returned comparison through the existing
governed-change repository before reviewers can decide it. After resolution,
Member 3 must still provide authoritative `DocumentMeta` permissions and call
`publish_effective_document` only within the vault's separately authorized,
atomic activation workflow. No public endpoint or vault storage is added here.

## Next retrieval task

Before querying approved governed chunks from the chatbot:

1. Resolve the authenticated account and role.
2. Query SQLite for effective documents allowed by that role and record scope.
3. Pass only those document IDs to ChromaDB.
4. Apply a second authorization check to returned chunks.
5. Include document version and effective date in citations.
6. Invalidate or rebuild the runtime BM25 corpus after an activation.

Do not merge the governed collection into retrieval without these checks.

## Reviewer assignment

Signup remains unchanged: an approved HR-domain account is initially created as `hr`. An administrator assigns the reviewer capability with the backend management command:

```powershell
cd project\backend
.\venv\Scripts\python.exe scripts\assign_hr_reviewer.py reviewer@hr.com
```

Revoke it with `--revoke`. Either operation invalidates the account's existing sessions, so the user must sign in again and receive the new effective role. The assignment and revocation are written to the account security-event table.
