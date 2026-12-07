# Document extraction integration

Install `project/backend/requirements-document-extraction.txt` alongside the normal backend requirements. Place Tesseract and its trained language data on the backend worker host for OCR. The default language is `eng`. Configure `AEGIS_OCR_LANGUAGES` when the selected trained-data files are available.

Extraction runs locally in a bounded worker subprocess. The service accepts files up to 25 MiB and processes up to 120 source units and 2,500 blocks. It limits document and OCR runtimes, Office archive expansion and decoded image size. The limits produce coverage warnings when recoverable output is available. A hard worker timeout or termination returns an extraction failure.

The vault calls `ExtractionService.extract_document(path, document_id, version_id, mime_type=..., filename=...)` after storing an immutable original. Use the vault's canonical identifiers as strings. Call from a background job with a fresh database connection. Initialize with `init_extraction_db(connection)` when composing the service outside the default app. A version may have one reviewable extraction. Failed jobs can be retried against the same immutable source.

## HR review API

All routes are under `/api/document-extractions/{version_id}`, use the existing bearer session, and require both the HR role and an explicit vault grant for that document version. Configure `app.state.document_extraction_vault` with an object implementing `ReviewVault` from `app.api.routes.document_extractions`. Its `review_source(account, document_id, version_id)` returns a scoped `ReviewSource` for an authorized immutable local file or `None`. Until configured the API denies access. Apply assignment and revocation rules inside this callback.

| Method and suffix | Body | Result |
| --- | --- | --- |
| GET | | Extraction including blocks and coverage |
| GET /original | | Authorized original as a private, forced download |
| GET /pages/{page} | | Authorized PDF page or image frame rendered as a private PNG (1-based) |
| PATCH /blocks/{block_id} | `action`, `revision`, optional `corrected_text`, `comment` | Updated extraction |
| POST /approve-remaining | `revision`, optional `comment` | Updated extraction |
| POST /reject | `revision`, required `comment` | Final rejected extraction |
| POST /finalize | `revision`, optional `comment` | Final reviewed extraction |
| GET /events | | Review history with actor IDs and UTC timestamps |

Actions are `approve`, `reject` and `correct`. Supply `comment` for rejection. Correction saves a proposal and requires a subsequent individual approval. Bulk approval selects only pending high-quality blocks from high-quality source units and excludes corrections. Finalization requires every block to be resolved. Refresh after HTTP 409 and use the new `revision`. HTTP 404 means the version or block is unavailable to the caller, 403 means HR role is required, and 422 indicates malformed input. Use `finalized_at` to distinguish an in-progress partial approval from a completed review. Display extracted text, headings, and comments as escaped text. The running app exposes the full typed contract in OpenAPI.

An extraction returns document and version IDs, detected `format`, lifecycle `status`, `quality`, `warnings`, `coverage_warnings`, `units` (page, sheet, slide or other source location), `blocks`, `source_sha256`, `elapsed_ms`, `revision` and `finalized_at`. Block status is `PENDING`, `CORRECTED`, `APPROVED` or `REJECTED`. Original text remains visible after correction. Quality states are `HIGH_QUALITY`, `REVIEW_REQUIRED`, `LOW_QUALITY`, `PARTIALLY_EXTRACTED`, `FAILED` and `UNSUPPORTED`. OCR block confidence is the mean of measured Tesseract word scores from 0 to 100. Unit confidence averages the available block scores. `null` means no measured OCR confidence. Use the quality status and warnings for heuristic indicators. PDF boxes use top-left points on the rotation-normalized page. Image boxes use top-left pixels. Scale each coordinate by the ratio of the preview dimension to the corresponding `source_width` or `source_height` on the source unit. Embedded Word image boxes are local to the image.

Final states are `EXTRACTION_APPROVED`, `PARTIALLY_APPROVED` and `EXTRACTION_REJECTED`. The vault may show `UPLOADED` before starting the worker. The extraction service stores `EXTRACTING`, `PENDING_EXTRACTION_REVIEW` and `EXTRACTION_FAILED` as work progresses. The original route is also available for failed extractions that retained a verifiable fingerprint.

## Publication and amendment handoff

Call `get_approved_content(version_id)` from server-side version management after finalization. It yields only approved blocks and preserves source order, effective text, provenance and coverage warnings. Member 1 can pass `ApprovedContent.text` as amendment text to `compare_documents` once its branch is integrated. Resolve coverage warnings before comparison because omissions may affect the result.

Use `get_evidence(version_id, account, active_version)` when composing the managed retrieval path. `active_version(account, document_id, version_id)` must consult authoritative current activation and access rules and return `ActiveVersion` only when that exact version is active and readable by the account. Supply the active original’s SHA-256 from the vault. The service checks the scope before loading text and compares the fingerprint before returning evidence. It returns existing `EvidenceChunk` values and coverage warnings. Incomplete coverage or a security finding at medium or high risk withholds all chunks for the version. This conservative gate keeps unknown missing clauses from affecting verification. Propagate warnings and route claims depending on incomplete coverage to insufficient evidence or human review. Do not treat zero chunks as contradiction. If an index is used, apply the same exact-version authorization before search and remove retired versions from the managed index. Existing offline manifest ingestion is for its existing curated corpus. Keep uploaded files out of that manifest and index.

Extraction approval records reading accuracy. Business approval, amendment resolution, and activation stay with version management. The present branch has no vault implementation or active managed index, so these hooks require team-side composition.

## Format support and coverage limits

| Source | Method and output | Known limits |
| --- | --- | --- |
| PDF | PyMuPDF text blocks, detected tables and native coordinates. Tesseract handles scanned pages and raster regions on mixed pages. PyMuPDF repair and pypdf text recovery handle some damaged files. | Severe corruption may be unreadable. Repaired page counts, skipped regions and text-only recovery are flagged. Table detection is best-effort. |
| DOCX | Ordered paragraphs, built-in headings, list items, tables and local OCR for supported embedded images. | Headers, footers, notes, tracked changes and complex objects can cause coverage warnings. Pagination is generally unavailable in DOCX XML. |
| TXT, Markdown, CSV, HTML, RTF | Passive text extraction. CSV preserves rows, Markdown identifies headings and HTML skips script and style content. | TXT and related text adapters accept UTF-8 and BOM-marked UTF-16. RTF supports basic body text. HTML and RTF visual layout needs review. |
| XLSX, PPTX | Worksheet names, addressed cell values, slide text and tables. | Excel formulas use cached results when available. Formatting, charts, grouped slide objects and drawings can require manual inspection. |
| PNG, JPEG, TIFF, BMP, WebP | Tesseract OCR with grayscale conversion and a bounded contrast/median-filter retry. Multi-frame images have frame-level locations. | Printed text on clear scans works best. Handwriting, severe blur, skew and text in missing language packs can yield low confidence or no readable text. |
| Legacy DOC, unknown formats, encrypted documents | Explicit unsupported or failed results. | No legacy converter is configured. Password input is outside this API. |

## Reproducing evaluation

The backend tests generate synthetic files at run time. From `project/backend`, run:

```sh
python -m pytest -q -rs tests/test_document_extraction --durations=12 -o junit_family=xunit1 --junitxml=/tmp/aegis-extraction-results.xml
```

The JUnit output includes per-file OCR wall times and measured Tesseract scores. The full backend suite uses `python -m pytest -q -rs`.

### Observed results

Python 3.13 on Apple Silicon with PyMuPDF 1.28.2, ChromaDB 1.5.9, Pillow and local Tesseract 5.5.4. The full backend suite passed **215 tests** and skipped **2** existing tests that require the unavailable synthetic organizational dataset. All 24 extraction and review tests passed. The OCR fixtures below each recovered one expected text line with real OCR. The scores are engine outputs for these fixtures and are not accuracy estimates.

| Synthetic fixture | Extraction wall time | Mean OCR word score |
| --- | ---: | ---: |
| Scanned PDF | 295 ms | 96.3 |
| Mixed PDF, separate pages | 297 ms | 96.3 |
| Mixed PDF, same page | 245 ms | 96.3 |
| Clear PNG | 184 ms | 96.6 |
| Blurred, low-contrast PNG | 189 ms | 96.6 |

The native PDF and damaged cross-reference fixture pair completed in 0.31 seconds. The damaged copy recovered both readable pages and reported that the original page count was unconfirmed. In the three-page fixture with an unreadable middle page, the first and third pages remained reviewable and the missing coverage was reported. The native table, DOCX table, worksheet/slide, unsupported and password-protected fixtures also passed.

An additional smoke check supplied finalized synthetic amendment text to Member 1's `compare_documents` on `origin/feature/version-resolution`. It detected the modified section while the inactive amendment returned zero evidence chunks.

## Member 3 · Vault integration checklist

1. Carry over `app/document_extraction/`, `app/api/routes/document_extractions.py`, the router and lifespan wiring in `app/main.py`, the optional extraction provenance field in `app/schemas/verification.py`, and `requirements-document-extraction.txt`. Paths in this checklist are relative to `project/backend`. Keep the existing backend requirements and install the add-on with `python -m pip install -r requirements-document-extraction.txt`. Provision Tesseract and language packs on the worker host and point `AEGIS_DB_PATH` at the same SQLite database for API and upload jobs. Use an absolute DB path in deployment.
2. On startup, `init_extraction_db` creates two additive SQLite tables. `document_extractions` uses `version_id` as its primary key and stores document ID, status, revision, worker lease expiry and the JSON extraction. `document_extraction_events` is keyed by version and revision and has a foreign key to the extraction row. It stores the review action, actor, time, comment and any correction proposal. No existing table changes or backfill are required. Treat these rows and database backups as restricted document data.
3. After successful authorization and immutable storage, queue `ExtractionService(connection).extract_document(local_path, document_id, version_id, mime_type=content_type, filename=original_filename)`. Use a fresh connection outside any upload write transaction. Version IDs must be globally unique and path-safe because the service keys by version ID alone and the API takes a URL path segment. Keep the original fingerprint and bytes stable. For remote storage, the vault must supply a protected local materialization with a lifetime that covers extraction and each original/preview request; the extraction API does not resolve object keys or presigned URLs. Both the worker and API processes need access to the original bytes.
4. Register `app.state.document_extraction_vault` with `review_source(account, document_id, version_id) -> ReviewSource | None`. Return `ReviewSource(path=local_path, filename=original_filename)` only after checking the HR assignment and exact-version permissions against current vault state. Mutation calls check scope again inside the review transaction. The callback must avoid SQLite writes and must keep access fail-closed. The vault must provide a scoped version list or review queue and the version IDs for Member 4.
5. Publish approved originals only after the authorized activation action. Wire retrieval to `get_evidence(version_id, account, active_version)`, where the callback returns `ActiveVersion(document_id=..., version_id=..., title=..., source_sha256=..., effective_date=...)` for the exact current and readable source, or `None`. Derive the hash from authoritative immutable storage metadata. Recheck access and current version at query time. Carry coverage warnings into the verification decision, and exclude stale entries if the managed caller uses an index. The existing curated-manifest retriever does not call this adapter.
6. Send finalized amendment content to Member 1 for comparison. Keep the raw amendment out of the primary active source slot. Publish only the separately authorized effective result after business approval and activation.

The default FastAPI startup registers the review routes and schema. Independently composed processes which own database initialization must call `init_extraction_db` once before serving requests or consuming jobs. The local `origin/feature/secure-document-vault` ref has no concrete vault adapter to wire on this branch.

## Member 4 · Frontend wire contract

Use the existing authenticated API client and send `Authorization: Bearer <session-token>` on every request, including binary fetches. Prefix the following paths with the configured backend base URL. Every successful write returns HTTP 200 and the full updated extraction.

| Request | JSON body example | HTTP 200 body |
| --- | --- | --- |
| `GET /api/document-extractions/{version_id}` | — | Extraction JSON |
| `GET /api/document-extractions/{version_id}/events` | — | Review event array |
| `GET /api/document-extractions/{version_id}/original` | — | `application/octet-stream`, attachment filename via `Content-Disposition` |
| `GET /api/document-extractions/{version_id}/pages/{page}` | — | `image/png`, page or frame 1–120 |
| `PATCH /api/document-extractions/{version_id}/blocks/{block_id}` | `{"revision":2,"action":"correct","corrected_text":"Seven demo credits.","comment":"Checked the original."}` | Extraction JSON with block `CORRECTED` |
| Same PATCH, approve | `{"revision":3,"action":"approve"}` | Extraction JSON with block `APPROVED` |
| Same PATCH, reject | `{"revision":3,"action":"reject","comment":"Unreadable source."}` | Extraction JSON with block `REJECTED` |
| `POST /api/document-extractions/{version_id}/approve-remaining` | `{"revision":3}` | Extraction JSON |
| `POST /api/document-extractions/{version_id}/reject` | `{"revision":3,"comment":"Source cannot be verified."}` | Final rejected extraction JSON |
| `POST /api/document-extractions/{version_id}/finalize` | `{"revision":4,"comment":"Review complete."}` | Final extraction JSON |

Revisions above are illustrative. Always submit the revision returned by the most recent successful read or write. `revision` is a nonnegative integer. `comment` is optional except for rejection and is limited to 4,000 characters. `corrected_text` is required for `correct`, limited to 16,000 characters, and must be omitted or null on approve and reject. The original and preview responses are private and non-cacheable. The response's attachment filename can be read from the header when the frontend origin has access to it; the vault's display filename is a fallback. Fetch binary data with the bearer client and display page preview blobs. Use the vault's assigned-version list to find review items.

Example extraction after a correction, with representative synthetic values:

```json
{
  "document_id": "demo-travel",
  "version_id": "demo-v2",
  "format": "pdf",
  "status": "PENDING_EXTRACTION_REVIEW",
  "quality": "HIGH_QUALITY",
  "blocks": [{
    "block_id": "503cfe96194f463980ea32f548866e47",
    "document_id": "demo-travel",
    "version_id": "demo-v2",
    "location": {"index": 1, "page": 1, "worksheet": null, "slide": null, "row_start": null, "row_end": null},
    "section": null,
    "content_type": "paragraph",
    "method": "native_pdf",
    "ocr_confidence": null,
    "bbox": [55, 92, 248, 108],
    "coordinate_space": "pdf_points",
    "quality": "HIGH_QUALITY",
    "warnings": [],
    "extracted_text": "Four demo credits.",
    "review_status": "CORRECTED",
    "corrected_text": "Seven demo credits.",
    "reviewer_id": 7,
    "reviewed_at": "2026-12-07T04:30:00+00:00",
    "comment": "Checked the original."
  }],
  "units": [{
    "location": {"index": 1, "page": 1, "worksheet": null, "slide": null, "row_start": null, "row_end": null},
    "methods": ["native_pdf"],
    "quality": "HIGH_QUALITY",
    "warnings": [],
    "text_characters": 18,
    "source_width": 595,
    "source_height": 842,
    "invalid_character_ratio": 0.0,
    "ocr_confidence": null,
    "missing_content": false
  }],
  "warnings": [],
  "coverage_warnings": [],
  "source_sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
  "elapsed_ms": 133,
  "revision": 3,
  "finalized_at": null
}
```

Example `GET /events` response. Event revisions are mutation revisions; the series can start above 1.

```json
[
  {
    "revision": 3,
    "action": "correct",
    "reviewer_id": 7,
    "timestamp": "2026-12-07T04:30:00+00:00",
    "block_ids": ["503cfe96194f463980ea32f548866e47"],
    "comment": "Checked the original.",
    "corrected_text": "Seven demo credits."
  }
]
```

| HTTP | `detail` | UI handling |
| --- | --- | --- |
| 401 | `Missing, invalid, or expired bearer token` | Refresh session or sign in |
| 403 | `hr_role_required` | Show access denied. Access requires the HR account role. |
| 404 | `document_extraction_unavailable`, `original_unavailable`, `page_preview_unavailable` | Show unavailable. Unknown versions/blocks and inaccessible versions share the first code. |
| 409 | `review_closed_or_revision_changed`, `failed_extraction_requires_rejection_or_retry`, `unresolved_blocks`, `no_high_quality_pending_blocks`, `original_fingerprint_unconfirmed` | Refresh on stale revision. Resolve pending blocks before finalizing. Route source mismatch to the vault. |
| 422 | `rejection_comment_required`, `corrected_text_required`, `use_correct_action_to_submit_text`, or a FastAPI field-validation array | Show field-level validation feedback. |

A service error is shaped like `{"detail":"unresolved_blocks"}`. A schema error uses `{"detail":[{"loc":["body","revision"],"msg":"Field required","type":"missing","input":{}}]}`. Unsupported extraction arrives as a normal extraction object with `status: "EXTRACTION_FAILED"` and `quality: "UNSUPPORTED"`.

| Lifecycle status | Meaning |
| --- | --- |
| `UPLOADED` | Pre-extraction state available to the vault |
| `EXTRACTING` | Worker holds an extraction lease |
| `PENDING_EXTRACTION_REVIEW` | Review is open and no block is currently approved |
| `PARTIALLY_APPROVED` | Review is open with an approved block, or finalized with coverage gaps. Check `finalized_at`. |
| `EXTRACTION_APPROVED` | Finalized with approved content and no recorded coverage warnings |
| `EXTRACTION_REJECTED` | Finalized by rejection or with no approved blocks |
| `EXTRACTION_FAILED` | No reviewable blocks. The vault may retry against the same source, or HR may reject the extraction. |

`PENDING` blocks await a decision. `CORRECTED` blocks are proposals requiring separate individual approval. `APPROVED` blocks contribute effective text after finalization. `REJECTED` blocks contribute coverage warnings. Quality is independent of review status. `HIGH_QUALITY` indicates no detected quality issue. `REVIEW_REQUIRED` and `LOW_QUALITY` indicate extraction concerns, `PARTIALLY_EXTRACTED` indicates known missing content, and `FAILED` and `UNSUPPORTED` distinguish unreadable output from unsupported input.

## Member 1 · Exact comparison handoff

Call `get_approved_content(version_id)` only from an authorized server-side workflow. It returns `None` until a version has finalized with approved blocks. Its `ApprovedContent` contains `document_id`, `version_id`, `source_sha256`, `coverage_warnings` and ordered `blocks`. Each `ApprovedBlock` contains effective `text`, source location and section, format-specific extraction metadata, block ID, approval status, reviewer ID and approval timestamp. Historical original/correction pairs belong to the HR audit view.

Pass `ApprovedContent.text` (a property that joins approved block text with two newlines) to `compare_documents(original_text, amendment_text, deleted_sections=())`. Use the authoritative effective baseline for `original_text`. Validate coverage and the immutable source fingerprint first. The comparator recognizes numbered sections, rejects duplicate section numbers and rejects unstructured amendment preamble text at the inspected ref. Route such content to human review. `ApprovedContent.model_dump()` omits the computed property; use `approved.text` or reconstruct it from ordered `blocks[*].text`. For effective retrieval, Member 1's chunk builder also requires positive `source_page` values. Its resolver returns source document/version IDs, so the caller still needs to map each effective section to an approved block and the applicable page or source-unit index. For effective retrieval, enforce the intersection of source permissions and apply the vault’s current exact-version authorization before returning candidates. Business approval, authorized activation and current retrieval replacement are separate integration steps.

## Judging demo

All five files under `docs/gap-2-demo/` are synthetic, visibly labeled and safe to share. Use the digital PDF as the baseline and the scanned PDF as its amendment. The real Member 1 comparison at `2570b2c` reported section 1 modified from four to seven credits and section 2 unchanged. The approved amendment returned no current evidence before activation. Separately demonstrate a manual correction, its audit event, and individual approval. Use the damaged and blurred files to show why uncertain extraction is withheld.

| Demo file | Observed extraction | Wall time |
| --- | --- | ---: |
| `synthetic-digital.pdf` | Native PDF, four blocks, high quality | 186 ms |
| `synthetic-scanned.pdf` | OCR, two blocks, scores 95.7 and 96.1, high quality | 295 ms |
| `synthetic-low-quality.png` | No readable OCR text after the bounded retry | 293 ms |
| `synthetic-table.docx` | Native extraction, two blocks including the table | 133 ms |
| `synthetic-recoverable-damage.pdf` | Native recovery, four blocks, original page count unconfirmed | 183 ms |

Times are one local run per demo file and include worker startup. Test and format coverage are listed above. The demos and tests verify the Gap 2 contracts with a simulated vault boundary. A deployed upload-to-retrieval path still depends on the production vault and effective-version wiring.
