# AEGIS AI — Grand Finale Team Contributions

**Team:** LKNEX-SLIIT  
**Competition:** Innodata AI Catalyst '26 — Grand Finale  
**Date:** 7 December 2026  
**Project:** AEGIS AI — AI Evidence Guard for Integrity and Security  
**Development window:** 2 hours and 45 minutes

## Overview

The team addressed three assigned challenges by extending the existing AEGIS AI verification platform with document intelligence, version governance and secure evidence management. Development was divided into four parallel workstreams.

## Member 1 — Y.L.O.L. Prathibhani — Intelligent Document Versioning and Amendment Resolution (Gap 1)

- Compare newly uploaded revisions and partial amendments against the current effective document.
- Identify added, modified and explicitly removed content while preserving unchanged sections.
- Generate structured changes for human review and approval.
- Apply approved changes to construct the effective document without overwriting the original.
- Preserve source-version attribution and coordinate integration with the existing verification pipeline.
- Consume finalized, human-validated extraction output from Member 2.

## Member 2 — Sandalika Gunawardhana — Adaptive Document Intelligence and Human Validation (Gap 2)

- Implement multi-format extraction for digital, scanned, mixed and recoverable damaged PDFs, Word documents, spreadsheets, presentations, text formats and images.
- Implement adaptive native parsing, local OCR and document recovery.
- Preserve source locations, measured OCR confidence where available, and extraction coverage warnings.
- Implement HR review APIs for original downloads, page previews, approval, rejection, correction, bulk approval and finalization.
- Preserve original extraction results and reviewer audit history; require separate approval of corrections.
- Withhold incomplete, pending, rejected or unauthorized evidence and require an active version with a matching source fingerprint for evidence export.
- Provide documented integration contracts and five synthetic demonstration files.

**Reported local validation:** 215 backend tests passed, including all 24 dedicated Gap 2 tests; two existing tests were skipped because their dataset was unavailable. OCR recovered expected text in the tested scanned/mixed PDF and low-contrast image fixtures, with earlier observed processing times of 189–298 ms per file. Compatibility with Member 1's comparator was smoke-tested. Local commit: `f752d4b`, branch: `feature/document-extraction`.

## Member 3 — P.G.R. Thiranjaya — Secure Document Vault and Backend Integration (Gap 3)

- Develop document upload APIs and persistent private storage for originals and amendments.
- Manage document identifiers, immutable version history and associated metadata.
- Implement document-level authorization, reviewer permissions and protected document access.
- Coordinate extraction jobs, version activation and authorization-aware evidence retrieval.
- Integrate the document extraction and amendment resolution services with the existing backend.
- Coordinate backend integration and end-to-end validation across the team's workstreams.

## Member 4 — S.B. Rathnayaka — Frontend Development and Human Review Experience

- Develop the document upload interface and unified Document Vault workspace.
- Introduce a dedicated HR Reviewer role with access to the Data Review section for reviewing, correcting, approving and rejecting extracted document content.
- Present document processing status, extraction quality warnings and source previews.
- Build the HR extraction review interface for inspecting, correcting, approving and rejecting extracted content.
- Build the version comparison and approval interface with current and proposed content, change indicators and effective-document previews.
- Display version history and access-management controls as supported by the backend.
- Connect frontend components to the backend APIs and support demonstration of the integrated workflow.

## Shared Team Contributions

- Agree on common document identifiers, data structures and API contracts.
- Coordinate independent development and integration while preserving the existing AEGIS AI functionality.
- Prepare demonstration scenarios, test the integrated workflow and communicate known limitations.
- Present the technical solution and its enterprise value to the judging panel.

## Integrated Solution

```mermaid
flowchart TD
    A[Secure upload and storage] --> B[Adaptive extraction and OCR]
    B --> C[Human extraction validation]
    C --> D{Document type}
    D -->|Original| F[Authorized activation]
    D -->|Revision or amendment| E[Version comparison and business approval]
    E --> F
    F --> G[Current authorized evidence]
    G --> H[AEGIS AI verification]
```

The two human review stages serve distinct purposes: extraction validation confirms that the document has been read accurately, while version approval determines whether proposed changes should become active business knowledge.

## Contribution Summary

| Team member | Primary contribution | Challenge |
|---|---|---|
| Member 1 — Y.L.O.L. Prathibhani | Version comparison and amendment resolution | Gap 1 |
| Member 2 — Sandalika Gunawardhana | Multi-format extraction, OCR and human validation | Gap 2 |
| Member 3 — P.G.R. Thiranjaya | Secure upload, document storage, authorization and backend integration | Gap 3 |
| Member 4 — S.B. Rathnayaka | Unified frontend, HR Reviewer role, data review access and human review interfaces | All three gaps |

**Status note:** This document records the assigned workstreams and reported Gap 2 validation. Final integrated test results and completion status for the other modules should be confirmed against the team's final build.

---

**AEGIS AI — Where Intelligence Meets Integrity.**
