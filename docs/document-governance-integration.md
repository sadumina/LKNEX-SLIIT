# Document Governance Integration

The HR Document Governance workspace is backed by SQLite and an isolated ChromaDB collection.

## Security boundary

- Every `/api/documents` endpoint requires an authenticated `hr` account.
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

## Next retrieval task

Before querying approved governed chunks from the chatbot:

1. Resolve the authenticated account and role.
2. Query SQLite for effective documents allowed by that role and record scope.
3. Pass only those document IDs to ChromaDB.
4. Apply a second authorization check to returned chunks.
5. Include document version and effective date in citations.
6. Invalidate or rebuild the runtime BM25 corpus after an activation.

Do not merge the governed collection into retrieval without these checks.
