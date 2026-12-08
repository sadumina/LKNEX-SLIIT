# Secure document vault — backend integration handover

This note describes the integrated document-vault workflow. Finalized,
approved extraction content is compared with the current effective version;
business review resolves explicit section decisions; and approved effective
sections are served to verification with their source provenance. The vault
remains the authority for access, version state, and activation.

## Setup and operations

Run commands from `project/backend`. Install the normal backend dependencies
and then the document-extraction add-on:

```powershell
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe -m pip install -r requirements-document-extraction.txt
```

The add-on provides Pillow, pypdf and python-multipart. OCR is performed by the
native Tesseract executable, not by a Python package. Install Tesseract and the
trained language data on each API/worker host that extracts scans; make
`tesseract` available on `PATH`. The default language is `eng`.
`AEGIS_OCR_LANGUAGES` selects installed language codes, for example `eng+fra`.
Without Tesseract, image/scanned content produces extraction coverage warnings
and cannot be approved as a complete policy.

Configuration:

| Variable | Meaning |
|---|---|
| `AEGIS_DB_PATH` | SQLite database used by the API and extraction workers. Absolute paths are recommended. Relative values resolve against `project/backend`. If unset, the default is `project/backend/data/aegis.db`. |
| `AEGIS_DOCUMENT_STORAGE_DIR` | Private vault root. If unset, defaults to `project/backend/data/private_documents`. Relative values resolve against `project/backend`. Configure a private path outside the frontend's `public` directory. |
| `AEGIS_OCR_LANGUAGES` | Tesseract trained-data language codes; defaults to `eng`. |

PowerShell startup example (set secrets and host-specific paths through the
deployment environment; do not commit them):

```powershell
$env:AEGIS_DB_PATH = "D:\aegis-private\aegis.db"
$env:AEGIS_DOCUMENT_STORAGE_DIR = "D:\aegis-private\documents"
$env:AEGIS_OCR_LANGUAGES = "eng"
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

The FastAPI lifespan initializes the existing database schema, Member 2's
extraction schema, and the additive vault tables, then recovers interrupted
storage publications. No Alembic migration is used. Independently composed
workers must use the same SQLite file and call `init_extraction_db()` and
`init_document_vault_db()` before use.

The default private data root and database are excluded by the repository
`.gitignore` files. Custom storage locations outside the repository are not
covered by Git ignore rules; keep them outside the checkout and never add
uploads, database files, `.env` files, or credentials to Git. POSIX storage
directories use owner-only permissions and published files are read-only;
Windows relies on the configured directory's ACL.

Run validation from `project/backend`:

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_document_vault
.\venv\Scripts\python.exe -m pytest -q tests\test_document_extraction
.\venv\Scripts\python.exe -m pytest -q -rs
.\venv\Scripts\python.exe -m compileall -q app tests
```

Interactive API documentation is served at `http://127.0.0.1:8000/docs`.

## Security and lifecycle

All endpoints require the existing `Authorization: Bearer <session-token>`.
The token is validated against `user_sessions`; the account role is taken from
the database and checked against the approved email-domain mapping. Frontend
role checks are not authorization.

HR and Admin accounts may upload. The uploader owns the new document. Admin
replaces document permissions and reviewer assignments. Other users need an
explicit user/role read grant; ordinary readers see only effective versions.
An administrator first grants reviewer capability to an existing HR account,
then assigns that active HR Reviewer to a pending document. Assigned HR
reviewers can access assigned extraction-review sources and
pending versions. Business reviewers need an explicit `can_approve_business`
grant and must be HR or Admin. Admin does not receive universal document-read
access. Unauthorized record lookups generally return 404 to avoid confirming
that a restricted record exists.

The business lifecycle is:

```text
STORAGE_PENDING -> PENDING_REVIEW -> EFFECTIVE -> SUPERSEDED
                                  -> APPROVED -> EFFECTIVE (when due)
                                  -> REJECTED
STORAGE_PENDING -> FAILED
```

`APPROVED` with a future `effective_date` is not retrievable as evidence until
the explicit activation endpoint succeeds after the date. `REJECTED` never
replaces the previous effective version. Approval and activation use a
transaction, revision checks, an effective-version uniqueness constraint, and
an audit event. Full replacements must still be based on the current effective
version. Partial amendments preserve unchanged sections and their original
source references. Changed sections require explicit reviewer decisions;
rejected versions do not replace active evidence, and approved deletions are
excluded from the effective document.

Member 2's extraction lifecycle is returned separately:
`UPLOADED`, `EXTRACTING`, `PENDING_EXTRACTION_REVIEW`,
`PARTIALLY_APPROVED`, `EXTRACTION_APPROVED`, `EXTRACTION_REJECTED`, or
`EXTRACTION_FAILED`. `finalized_at` distinguishes a finalized partial result
from an in-progress review. Quality values are
`HIGH_QUALITY`, `REVIEW_REQUIRED`, `LOW_QUALITY`, `PARTIALLY_EXTRACTED`,
`FAILED`, and `UNSUPPORTED`. Business approval requires finalized
`EXTRACTION_APPROVED` content with no coverage warnings and a source hash that
matches the immutable original. A corrected block must be individually
approved after correction; unresolved corrections cannot be finalized.

Uploads are limited to 25 MiB per file. The request-body middleware caps
multipart bodies before Starlette spools them. The backend accepts only
recognized signatures with matching extensions, including PDF, DOCX, TXT,
Markdown, CSV, HTML, RTF, XLSX, PPTX, PNG, JPEG, TIFF, BMP, and WebP. The
original filename is display metadata only; opaque generated storage keys are
used internally. Downloads recheck the SHA-256 fingerprint and return private,
non-cacheable responses with `nosniff` and sandbox headers.

An initial upload returns (identifiers below are synthetic):

```json
{
  "document_id": "0123456789abcdef0123456789abcdef",
  "version_id": "abcdef0123456789abcdef0123456789",
  "version_number": 1,
  "business_status": "PENDING_REVIEW",
  "extraction_status": "PENDING_EXTRACTION_REVIEW",
  "revision": 2
}
```

## Member 4 frontend API contract

### Shared request behavior

Send the bearer token for every request. The current frontend
`project/frontend/src/lib/api.ts` `api<T>()` helper reads `sessionStorage["aegis_token"]` and
sets `Content-Type: application/json` unconditionally. Do not use it unchanged
for `FormData` or binary downloads.

For multipart upload, use a small dedicated helper (or update the shared helper
to omit JSON content type for `FormData`): send the bearer header, pass the
`FormData` as `body`, and **do not set `Content-Type` manually** so the browser
can add its multipart boundary. Parse non-2xx JSON `detail` the same way as the
shared API helper.

```ts
const form = new FormData()
form.append("title", title)
form.append("file", file)
const token = sessionStorage.getItem("aegis_token")
const response = await fetch(`${API_URL}/api/documents`, {
  method: "POST",
  headers: token ? { Authorization: `Bearer ${token}` } : {},
  body: form,
  cache: "no-store",
})
```

Use the analogous amendment form fields listed below. For originals and
extraction previews, use authenticated `fetch`, check `response.ok`, then call
`response.blob()`. Do not route binary responses through `api<T>()`. The CORS
configuration exposes `Content-Disposition`; the filename is RFC 5987 encoded
as `filename*=UTF-8''...`. The configured `API_URL` is
`NEXT_PUBLIC_API_URL` or `http://127.0.0.1:8000`.

### Vault endpoints

`VersionResponse` objects contain:
`version_id`, `document_id`, `version_number`, `base_version_id`,
`amendment_type`, `original_filename`, `media_type`, `size_bytes`,
`uploaded_by`, `business_status`, `extraction_status`, `effective_date`,
`revision`, `created_at`, and `updated_at`.
`UploadResponse` contains `document_id`, `version_id`, `version_number`,
`business_status`, `extraction_status`, and `revision`.

The initial upload example above is the exact `UploadResponse` shape.
`GET /api/documents` returns a `DocumentListResponse`, while
`GET /api/documents/{document_id}/versions` returns a JSON array directly (not
an object wrapper). A visible version resembles:

```json
{
  "version_id": "abcdef0123456789abcdef0123456789",
  "document_id": "0123456789abcdef0123456789abcdef",
  "version_number": 1,
  "base_version_id": null,
  "amendment_type": "initial",
  "original_filename": "policy.pdf",
  "media_type": "application/pdf",
  "size_bytes": 2048,
  "uploaded_by": 17,
  "business_status": "PENDING_REVIEW",
  "extraction_status": "PENDING_EXTRACTION_REVIEW",
  "effective_date": "2026-12-07",
  "revision": 2,
  "created_at": "2026-12-07T04:30:00+00:00",
  "updated_at": "2026-12-07T04:30:01+00:00"
}
```

| Method and URL | Authorization / request | Success response |
|---|---|---|
| `GET /api/admin/hr-reviewers` | Authenticated Admin only. | `200 HrReviewerAccount[]` containing every base HR account and its explicit reviewer-capability status. |
| `PATCH /api/admin/hr-reviewers/{user_id}` | Authenticated Admin only. JSON `{"active":true}` grants reviewer capability; `{"active":false}` revokes it. | `200 HrReviewerAccount`. The target's sessions are invalidated. Revocation also removes document reviewer grants and records audit events. |
| `POST /api/documents/reviewer-assignments/{reviewer_user_id}/pending` | Authenticated Admin only; target must be an active HR Reviewer. | Atomically assigns every pending version to the selected reviewer. Existing assignments to another reviewer are replaced and audited; the response reports new, replaced, and unchanged assignments. |
| `POST /api/documents` | HR or Admin. Multipart: required `file`, `title` (1–200 chars). | `201 UploadResponse`; normally `PENDING_REVIEW` and Member 2's current extraction status. |
| `GET /api/documents?limit=50` | Any authenticated account; owned or explicitly readable documents. `limit` 1–100. | `200 {"documents":[DocumentResponse,...]}`. Each document has `document_id`, `title`, `owner_user_id`, timestamps, and visible `versions`. |
| `GET /api/documents/review-queue?limit=50` | HR/Admin; only explicitly assigned pending versions for granted capabilities. `limit` 1–100. | `200 {"items":[VersionResponse,...]}`. |
| `GET /api/documents/{document_id}` | Owner, explicit reader, or an applicable reviewer grant. | `200 DocumentResponse`. |
| `POST /api/documents/{document_id}/versions` | HR owner or Admin; `base_version_id` must be effective. Multipart: required `file`, `base_version_id`, `amendment_type` (`partial` or `full_replacement`), optional ISO `effective_date` (`YYYY-MM-DD`). | `201 UploadResponse`. |
| `GET /api/documents/{document_id}/versions` | Document reader or applicable reviewer. | `200 VersionResponse[]`, newest version first, filtered to visible versions. |
| `GET /api/documents/{document_id}/versions/{version_id}` | Owner, explicit reader of an effective version, or applicable reviewer grant. | `200 VersionResponse`. |
| `GET /api/documents/{document_id}/versions/{version_id}/download` | Same record-level access as version detail; original hash must match. | Binary original with detected media type, `Content-Disposition`, `Cache-Control: private, no-store`, `X-Content-Type-Options: nosniff`, and sandbox CSP. |
| `GET /api/documents/{document_id}/permissions` | Admin only. | `200 PermissionResponse[]`. |
| `PATCH /api/documents/{document_id}/permissions` | Admin only. Replaces the complete permission set: `{"permissions":[{"principal_type":"role","role":"user"},{"principal_type":"user","user_id":42}]}`. | `200 PermissionResponse[]`; refresh document/list access after update. |
| `GET /api/documents/{document_id}/reviewers` | Admin only. | `200 ReviewerResponse[]`. |
| `PATCH /api/documents/{document_id}/reviewers` | Admin only. Replaces all assignments. Example: `{"reviewers":[{"user_id":17,"version_id":null,"can_review_extraction":true,"can_approve_business":true}]}`. `version_id:null` is document-wide; otherwise the version must belong to the document. | `200 ReviewerResponse[]`; refresh queue and review screen after update or revocation. |
| `GET /api/documents/{document_id}/versions/{version_id}/comparison` | Caller must be able to view that version. | `200 ComparisonResponse`. Initial versions return `INITIAL_VERSION_NO_COMPARISON_REQUIRED`; finalized amendments return provenance-bearing section changes. |
| `POST /api/documents/{document_id}/versions/{version_id}/review` | Assigned HR/Admin with business-review capability. JSON below; `revision` must be current. Amendment approvals include explicit `section_decisions`. | `200 VersionResponse`; due approvals activate atomically, future approvals stay `APPROVED`; rejection returns `REJECTED`. |
| `POST /api/documents/{document_id}/versions/{version_id}/activate` | Assigned HR/Admin business reviewer. JSON `{"revision":n}`. | `200 VersionResponse` when approved, current-base, and due. |
| `POST /api/documents/{document_id}/versions/{version_id}/retry-extraction` | Assigned HR reviewer; only a pending version with failed/expired extraction. | `200 UploadResponse`. |
| `GET /api/documents/{document_id}/audit?limit=200` | Owner, applicable reviewer, or explicit reader. Ordinary readers see effective-version events only. `limit` 1–500. | `200 AuditEventResponse[]`. |

Business decision body:

```json
{"decision":"approve","revision":2,"notes":"Reviewed the finalized extraction."}
```

For rejection, `decision` is `"reject"` and a non-empty `notes` string is
required (maximum 4,000 characters). The response is a `VersionResponse`, not
an `UploadResponse`.

An amendment upload uses `FormData` fields `file`, `base_version_id`,
`amendment_type`, and optionally `effective_date`. It returns the same
`UploadResponse` shape with the next document-local version number. Example
comparison response while the comparator is missing:

```json
{
  "document_id": "0123456789abcdef0123456789abcdef",
  "version_id": "abcdef0123456789abcdef0123456789",
  "available": false,
  "status": "COMPARISON_UNAVAILABLE",
  "reason": "member1_comparator_unavailable"
}
```

`DocumentResponse` shape:

```json
{
  "document_id": "32-character-generated-id",
  "title": "Synthetic policy",
  "owner_user_id": 17,
  "created_at": "UTC timestamp",
  "updated_at": "UTC timestamp",
  "versions": []
}
```

Permission response fields are `principal_type`, `role`, `user_id`,
`granted_by`, and `granted_at`. Reviewer response fields are `user_id`,
`version_id`, `can_review_extraction`, `can_approve_business`, `granted_by`,
and `granted_at`. Permission and reviewer PATCHes replace the entire set, so
the UI should load the current set before submitting an edit.

`AuditEventResponse` has `event_id`, `document_id`, optional `version_id`,
optional `actor_user_id`, `event_type`, JSON `metadata`, and `created_at`.
`ReviewQueueResponse` is an object with an `items` array of the same
`VersionResponse` shape used in version history. `ComparisonResponse` has
`document_id`, `version_id`, `available`, `status`, and optional `reason`.

### Member 2 extraction-review endpoints

All routes below require a current authenticated **HR** account plus an
applicable `can_review_extraction` grant. Admin is not allowed to perform
extraction review. Read/preview access is checked through the real vault
adapter on each request; review mutations recheck it inside the extraction
transaction.

| Method and URL | Request | Success response |
|---|---|---|
| `GET /api/document-extractions/{version_id}` | — | Full `ExtractionResult`, including blocks, units, warnings, quality, status, revision and source fingerprint. |
| `GET /api/document-extractions/{version_id}/events` | — | `ReviewEvent[]`. |
| `GET /api/document-extractions/{version_id}/original` | — | Private `application/octet-stream` attachment. |
| `GET /api/document-extractions/{version_id}/pages/{page}` | 1-based page/frame, 1–120. PDF/image only. | Private PNG preview. |
| `PATCH /api/document-extractions/{version_id}/blocks/{block_id}` | `{"action":"approve","revision":2}`; actions are `approve`, `reject`, `correct`. Correction requires `corrected_text`; rejection requires `comment`. | Updated full `ExtractionResult`. |
| `POST /api/document-extractions/{version_id}/approve-remaining` | `{"revision":2,"comment":"optional"}`. Bulk approves only eligible high-quality pending blocks. | Updated full `ExtractionResult`. |
| `POST /api/document-extractions/{version_id}/reject` | `{"revision":2,"comment":"Required explanation"}`. | Final rejected `ExtractionResult`. |
| `POST /api/document-extractions/{version_id}/finalize` | `{"revision":3,"comment":"optional"}`. All blocks must be resolved. | Final full `ExtractionResult`. |

The extraction block shape includes `block_id`, document/version IDs,
`location`, `section`, `content_type`, extraction `method`, OCR confidence,
bounding box and coordinate space, quality/warnings, `extracted_text`,
`review_status`, `corrected_text`, reviewer ID/time, and comment. Display all
extracted/corrected text as escaped text. A `CORRECTED` block is not approved:
it must be explicitly approved before finalization.

Example mutation bodies:

```json
{"revision": 3, "action": "approve"}
{"revision": 4, "action": "correct", "corrected_text": "Synthetic corrected clause.", "comment": "Compared with the source."}
{"revision": 5, "comment": "The original is unreadable."}
```

These are respectively block approval, block correction, and extraction
rejection. The extraction response is the full `ExtractionResult`, not a
success-only wrapper; its `revision`, `status`, `coverage_warnings`, and block
`review_status` values are the state the UI should render. The authoritative
field definitions are in `app/document_extraction/models.py`.

### Errors and UI refreshes

| HTTP | Typical `detail` / meaning |
|---|---|
| 400 | `invalid_content_length` from the upload-body guard. |
| 401 | Missing, invalid, or expired bearer session. |
| 403 | Authenticated role lacks the required capability (for example, Admin attempting extraction review). |
| 404 | Unknown or unauthorized document/version/review source. |
| 409 | Stale `revision`, wrong lifecycle state, stale base, unavailable comparator, incomplete extraction, premature activation, or fingerprint mismatch. Refetch the version/extraction before allowing a new decision. |
| 413 | `upload_too_large`; file exceeds 25 MiB or multipart request exceeds the ingress cap. |
| 415 | Unsupported or mismatched file extension/signature. |
| 422 | Invalid multipart fields, empty file, invalid request data, or reviewer/permission constraints. |
| 503 | Private storage unavailable. |

After each mutation, use the returned `revision` when present and refetch the
affected version, extraction, queue, and/or permission list before presenting
the next action. Refresh after reviewer or permission revocation so the UI
does not imply access that the server has removed. A successful business
approval may already have changed the effective version; refetch version
history and document details. On HTTP 409, do not blindly retry: show the
latest state and ask the reviewer to confirm the action again.

## Member 1 comparator and resolved-policy handoff

No comparator implementation is available in this branch. The current
`DocumentVaultService.comparison()` returns an unavailable state for
amendments, and `review_version()` rejects partial approvals. Do not work
around either guard.

Relevant existing hooks:

* `ExtractionService.get_approved_content(version_id)` returns `ApprovedContent`
  only after extraction finalization and an approved extraction status. It
  carries the source SHA-256, coverage warnings, and approved blocks with their
  locations/methods. `ApprovedContent.text` concatenates block text. The vault
  separately requires the stricter `EXTRACTION_APPROVED` status and zero
  coverage warnings before business approval.
* `DocumentVaultService._validate_base_is_current(row)` resolves the base from
  the database's current `EFFECTIVE` row. Upload already records
  `base_version_id`; business approval and activation revalidate it
  transactionally.
* `DocumentVaultService.comparison()` is the current comparison availability
  API hook. `review_version()` is the approval gate; `_activate_in_transaction()`
  performs the effective-version switch.
* `document_reviews` stores the reviewer decision, notes and time.
  `document_audit_events` stores lifecycle events and JSON metadata. There is
  currently **no** comparison-result table or resolved-policy artifact.
* `ManagedEvidenceProvider` currently exports approved extracted blocks for an
  exact active version. It does not consume clause-comparison output.

Member 1 should provide the actual comparator callable and typed output
contract on their branch, then coordinate changes in
`app/document_vault/service.py`, `models.py`, and `repository.py` to invoke it
after finalized extraction and persist comparison/resolution results. The
result must preserve clause-level provenance: unchanged clauses should point
to their base version/block, and amended/new clauses to the amendment
version/block. Activation must publish the resolved policy artifact rather
than treating a partial amendment's raw file as a complete replacement.
Update `adapters.py` so the managed evidence provider exports that resolved,
approved content with its clause provenance. No duplicate comparison algorithm
is implemented here.

## Verification integration handoff

The actual provider is in `app/document_vault/adapters.py`:

```python
from app.document_vault.adapters import ManagedEvidenceProvider
from app.document_extraction.models import ActiveVersion
from app.schemas.auth import RegisteredUser
from app.schemas.verification import EvidenceChunk

account: RegisteredUser = authenticated_account
provider: ManagedEvidenceProvider = app.state.managed_document_evidence_provider
active: ActiveVersion | None = provider.active_version(account, document_id, version_id)
chunks: list[EvidenceChunk]
warnings: list[str]
chunks, warnings = provider.get_evidence(account, document_id, version_id)
```

The implemented signatures are
`__init__(self, connection_factory: Callable[[], sqlite3.Connection] = db.connect, storage: DocumentStorage | None = None)`,
`active_version(self, account: RegisteredUser, document_id: str, version_id: str) -> ActiveVersion | None`,
and
`get_evidence(self, account: RegisteredUser, document_id: str, version_id: str) -> tuple[list[EvidenceChunk], list[str]]`.

`RegisteredUser` must be the server-authenticated account (`id`, `email`,
current database-approved `role`), not a client-supplied user ID or role.
`active_version()` denies a missing, non-effective, future-dated, unreadable,
partial, or fingerprint-mismatched version. `get_evidence()` calls Member 2's
`ExtractionService.get_evidence()` for that exact version. It yields existing
`EvidenceChunk` objects with extraction provenance and warnings. Unauthorized
or inactive versions return `([], [])`; the empty warning list intentionally
does not distinguish an inaccessible record from a nonexistent one. For an
eligible version, warnings can include `extraction_not_validated`, extraction
coverage warnings, `extraction_not_approved`,
`active_source_fingerprint_mismatch`, or
`document_security_review_required`. Coverage warnings and non-low security
assessment withhold evidence.

`VerificationService.verify_complete()` invokes the static retriever with its
existing role filter and, when given the authenticated account, searches
current effective vault sections for each extracted claim. Vault retrieval
checks the account's read grant and active version before returning evidence.
The verification response and persisted audit citations retain the typed
source references. Vault content is not copied into the curated Chroma index.

Each call rechecks the effective row, effective date, read grant, and source
fingerprint. Activation marks the prior version `SUPERSEDED`, so it is
excluded on the next provider call. Permission/reviewer revocation similarly
denies subsequent calls. Any future managed index must apply the same
version/access check at query time and remove or filter superseded versions.

## Synthetic end-to-end demonstration

Run the deterministic workflow test from `project/backend`:

```bash
./.venv/bin/python -m pytest -q \
  tests/test_document_vault/test_vault.py::test_approved_amendment_retrieval_citations_and_rejection_are_end_to_end
```

It uploads and approves a synthetic 30-day return policy, approves a 14-day
amendment, verifies the unchanged receipt requirement and source-version
citations through `/api/verify`, checks that an unauthorized reader is denied,
and confirms a rejected amendment leaves active evidence unchanged. For the
interactive API, start the backend with `./.venv/bin/python -m uvicorn
app.main:app --reload` and open `http://127.0.0.1:8000/docs`; create HR and
reader accounts using the configured signup codes, then use the vault upload,
extraction review, reviewer-assignment, amendment review, and verification
routes documented above.

Citation provenance is represented by `EvidenceChunk.extraction`
(`EvidenceExtractionProvenance`) and copied by
`VerificationService._persist_success()` and `_build_response()` into
`CitationResponse` and persisted citations. The final citation can preserve
source hash, source unit/page/worksheet/slide/row, extraction method and
quality, OCR confidence, bounding box, review status, and review time.
Member 1's resolved clause provenance must extend this chain rather than
discard it.

## Team ownership and known limitations

* **Member 1:** supply and integrate the comparator/resolved-policy contract;
  persist clause-level decisions and provenance; keep partials blocked until
  resolved content can be activated and searched safely. Do not merge a branch
  automatically.
* **Member 2:** own `app/document_extraction/` and
  `app/api/routes/document_extractions.py`. The vault uses its real
  `ExtractionService`, review API and typed models. OCR requires native
  Tesseract and trained data on the host. Preserve the extraction provenance
  contract when changing extraction behavior.
* **Member 3:** own `app/document_vault/`, `app/api/routes/documents.py`,
  startup wiring in `app/main.py`, the citation provenance propagation in
  `app/schemas/api.py` and `app/services/verification_service.py`, and the
  add-on dependency list.
* **Member 4:** own the frontend vault/list/detail, version timeline, upload
  forms, HR extraction review, business review and permission screens. Extend
  `src/lib/api.ts` for multipart and Blob requests; its existing JSON helper
  always sets JSON content type. Use the role types and lifecycle values above,
  but rely on backend authorization for access.

Current remaining boundaries: no amendment comparison/resolved-policy store;
no automatic managed-document candidate selection in the verification
workflow; no frontend changes in this branch. The current backend is ready for
Member 4 to integrate the existing vault and extraction APIs and for Member 1
to connect through the documented service hooks, but the entire
document-to-verification path is not complete.
