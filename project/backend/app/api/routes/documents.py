

"""Authenticated document-vault API routes."""

import sqlite3
from datetime import date
from typing import Annotated, Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, HTTPException, Path as PathParam
from fastapi import Query, Request, Response, UploadFile

from app.api.dependencies import require_account
from app.database import db
from app.document_vault.models import (
    ActivationRequest,
    AuditEventResponse,
    BusinessReviewRequest,
    ComparisonResponse,
    DocumentListResponse,
    DocumentPermissionInput,
    DocumentResponse,
    PermissionResponse,
    PermissionUpdateRequest,
    ReviewQueueResponse,
    ReviewerAssignmentOverviewResponse,
    BulkReviewerAssignmentResponse,
    ReviewerGrantInput,
    ReviewerResponse,
    ReviewerUpdateRequest,
    UploadResponse,
    VersionResponse,
)
from app.document_vault.service import (
    DocumentVaultService,
    VaultConflict,
    VaultForbidden,
    VaultIntegrityError,
    VaultNotFound,
    VaultUnprocessable,
)
from app.document_vault.storage import (
    EmptyUpload,
    UnsafeStorage,
    UnsupportedUpload,
    UploadTooLarge,
)
from app.schemas.auth import RegisteredUser

router = APIRouter(prefix="/api/documents", tags=["document-vault"])


def _get_service(
    request: Request,
    connection: sqlite3.Connection = Depends(db.get_db),
) -> DocumentVaultService:
    return DocumentVaultService(
        connection,
        getattr(request.app.state, "document_storage", None),
        getattr(request.app.state, "document_connection_factory", db.connect),
    )


Service = Annotated[DocumentVaultService, Depends(_get_service)]
Account = Annotated[RegisteredUser, Depends(require_account)]
DocumentId = Annotated[str, PathParam(min_length=1, max_length=200)]
VersionId = Annotated[str, PathParam(min_length=1, max_length=200)]


def _execute(operation, *args, **kwargs):
    try:
        return operation(*args, **kwargs)
    except VaultNotFound:
        raise HTTPException(404, "document_not_found") from None
    except VaultForbidden as exc:
        raise HTTPException(403, str(exc)) from None
    except VaultConflict as exc:
        raise HTTPException(409, str(exc)) from None
    except VaultIntegrityError as exc:
        raise HTTPException(409, str(exc)) from None
    except VaultUnprocessable as exc:
        raise HTTPException(422, str(exc)) from None
    except UploadTooLarge:
        raise HTTPException(413, "upload_too_large") from None
    except EmptyUpload:
        raise HTTPException(422, "empty_upload") from None
    except UnsupportedUpload as exc:
        raise HTTPException(415, str(exc)) from None
    except UnsafeStorage:
        raise HTTPException(503, "private_document_storage_unavailable") from None
    except OSError:
        raise HTTPException(503, "private_document_storage_unavailable") from None


@router.get("/review-queue", response_model=ReviewQueueResponse)
def get_review_queue(
    service: Service,
    account: Account,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> ReviewQueueResponse:
    return ReviewQueueResponse(items=_execute(service.review_queue, account, limit))


@router.get(
    "/reviewer-assignment-overview",
    response_model=ReviewerAssignmentOverviewResponse,
)
def get_reviewer_assignment_overview(
    service: Service, account: Account
) -> ReviewerAssignmentOverviewResponse:
    return _execute(service.reviewer_assignment_overview, account)


@router.post(
    "/reviewer-assignments/{reviewer_user_id}/pending",
    response_model=BulkReviewerAssignmentResponse,
)
def assign_pending_documents(
    service: Service,
    account: Account,
    reviewer_user_id: Annotated[int, PathParam(gt=0)],
) -> BulkReviewerAssignmentResponse:
    return _execute(
        service.assign_unassigned_pending_documents, account, reviewer_user_id
    )


@router.post("", response_model=UploadResponse, status_code=201)
def upload_document(
    service: Service,
    account: Account,
    file: Annotated[UploadFile, File(...)],
    title: Annotated[str, Form(min_length=1, max_length=200)],
) -> UploadResponse:
    file.file.seek(0)
    return _execute(
        service.upload_initial, account, title, file.file, file.filename,
        file.content_type, None,
    )


@router.get("", response_model=DocumentListResponse)
def list_documents(
    service: Service,
    account: Account,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> DocumentListResponse:
    return DocumentListResponse(documents=_execute(service.list_documents, account, limit))


@router.post("/{document_id}/versions", response_model=UploadResponse, status_code=201)
def upload_amendment(
    service: Service,
    account: Account,
    document_id: DocumentId,
    file: Annotated[UploadFile, File(...)],
    base_version_id: Annotated[str, Form(min_length=1, max_length=200)],
    amendment_type: Annotated[Literal["partial", "full_replacement"], Form()],
    effective_date: Annotated[date | None, Form()] = None,
) -> UploadResponse:
    file.file.seek(0)
    return _execute(
        service.upload_amendment, account, document_id, file.file, file.filename,
        file.content_type, base_version_id, amendment_type, effective_date,
    )


@router.get("/{document_id}/permissions", response_model=list[PermissionResponse])
def get_permissions(service: Service, account: Account, document_id: DocumentId):
    return _execute(service.list_permissions, account, document_id)


@router.patch("/{document_id}/permissions", response_model=list[PermissionResponse])
def update_permissions(
    service: Service,
    account: Account,
    document_id: DocumentId,
    request: PermissionUpdateRequest,
):
    return _execute(service.replace_permissions, account, document_id, request.permissions)


@router.get("/{document_id}/reviewers", response_model=list[ReviewerResponse])
def get_reviewers(service: Service, account: Account, document_id: DocumentId):
    return _execute(service.list_reviewers, account, document_id)


@router.patch("/{document_id}/reviewers", response_model=list[ReviewerResponse])
def update_reviewers(
    service: Service,
    account: Account,
    document_id: DocumentId,
    request: ReviewerUpdateRequest,
):
    return _execute(service.replace_reviewers, account, document_id, request.reviewers)


@router.get("/{document_id}/audit", response_model=list[AuditEventResponse])
def get_document_audit(
    service: Service,
    account: Account,
    document_id: DocumentId,
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
):
    return _execute(service.audit_events, account, document_id, limit)


@router.get("/{document_id}/versions", response_model=list[VersionResponse])
def list_versions(service: Service, account: Account, document_id: DocumentId):
    return _execute(service.list_versions, account, document_id)


@router.get("/{document_id}/versions/{version_id}", response_model=VersionResponse)
def get_version(
    service: Service, account: Account, document_id: DocumentId, version_id: VersionId
):
    return _execute(service.get_version, account, document_id, version_id)


@router.get("/{document_id}/versions/{version_id}/comparison", response_model=ComparisonResponse)
def compare_version(
    service: Service, account: Account, document_id: DocumentId, version_id: VersionId
):
    return _execute(service.comparison, account, document_id, version_id)


@router.post("/{document_id}/versions/{version_id}/review", response_model=VersionResponse)
def review_version(
    service: Service,
    account: Account,
    document_id: DocumentId,
    version_id: VersionId,
    request: BusinessReviewRequest,
):
    return _execute(service.review_version, account, document_id, version_id, request)


@router.post("/{document_id}/versions/{version_id}/activate", response_model=VersionResponse)
def activate_version(
    service: Service,
    account: Account,
    document_id: DocumentId,
    version_id: VersionId,
    request: ActivationRequest,
):
    return _execute(
        service.activate_version, account, document_id, version_id, request.revision
    )


@router.post("/{document_id}/versions/{version_id}/retry-extraction", response_model=UploadResponse)
def retry_extraction(
    service: Service, account: Account, document_id: DocumentId, version_id: VersionId
):
    return _execute(service.retry_extraction, account, document_id, version_id)


@router.get("/{document_id}/versions/{version_id}/download")
def download_original(
    service: Service,
    account: Account,
    document_id: DocumentId,
    version_id: VersionId,
) -> Response:
    content, filename, media_type = _execute(
        service.read_original, account, document_id, version_id
    )
    return Response(
        content,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{quote(filename)}"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/{document_id}", response_model=DocumentResponse)
def get_document(
    service: Service,
    account: Account,
    document_id: DocumentId,
) -> DocumentResponse:
    return _execute(service.get_document, account, document_id)
