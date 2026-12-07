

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