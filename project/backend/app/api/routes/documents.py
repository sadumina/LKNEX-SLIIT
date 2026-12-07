"""HR-only document governance routes backed by SQLite and ChromaDB."""

import sqlite3

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.dependencies import require_hr_account, require_hr_reviewer
from app.database import db
from app.database import documents as repository
from app.schemas.auth import RegisteredUser
from app.schemas.documents import ChangeDecisionRequest, DocumentUploadRequest, VersionDecisionRequest
from app.services.document_governance import BACKEND_DIR, content_type, decode_upload, detect_changes, extract_text, index_approved_version, persist_upload, sha256, validate_extension

router = APIRouter(prefix="/api/documents", tags=["Document governance"])


@router.get("")
def list_governed_documents(account: RegisteredUser = Depends(require_hr_account), connection: sqlite3.Connection = Depends(db.get_db)):
    return repository.list_documents(connection)


@router.post("", status_code=status.HTTP_201_CREATED)
def upload_document(request: DocumentUploadRequest, account: RegisteredUser = Depends(require_hr_account), connection: sqlite3.Connection = Depends(db.get_db)):
    try:
        extension = validate_extension(request.filename)
        content = decode_upload(request.content_base64)
        text, quality, processing = extract_text(content, extension)
        parent_version = None
        document_id = request.parent_document_id if request.upload_kind == "amendment" else None
        if request.upload_kind == "amendment":
            if not document_id:
                raise ValueError("An amendment requires a parent document")
            parent_document = repository.get_document(connection, document_id)
            if parent_document is None:
                raise ValueError("Parent document was not found")
            versions = repository.list_versions(connection, document_id)
            parent_summary = next((version for version in versions if version["status"] == "effective"), None)
            if parent_summary is None:
                raise ValueError("An amendment requires an effective parent version")
            parent_version = repository.get_version(connection, parent_summary["id"])

        provisional_document_id = document_id or repository.new_id("DOC")
        provisional_version_id = repository.new_id("VER")
        path = persist_upload(provisional_document_id, provisional_version_id, request.filename, content)
        document_id, version_id, version_number = repository.create_document_version(
            connection, document_id=provisional_document_id, version_id=provisional_version_id, title=request.title, category=request.type,
            owner_id=account.id, owner_email=account.email, access_level=request.access, upload_kind=request.upload_kind,
            parent_version_id=parent_version["version_id"] if parent_version else None, filename=request.filename,
            storage_path=str(path.relative_to(BACKEND_DIR)), content_type=content_type(request.filename), sha256=sha256(content),
            effective_date=request.effective_date.isoformat(), extracted_text=text, extraction_quality=quality, processing_status=processing,
        )
        version = repository.get_version(connection, version_id)
        changes = detect_changes(parent_version["extracted_text"] if parent_version else "", text, partial_amendment=request.upload_kind == "amendment")
        repository.replace_changes(connection, version["version_id"], changes)
        return {"document": repository.get_document(connection, document_id), "versionId": version["version_id"], "version": version_number, "processingStatus": processing, "persisted": True}
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/reviews")
def list_document_reviews(account: RegisteredUser = Depends(require_hr_reviewer), connection: sqlite3.Connection = Depends(db.get_db)):
    return repository.list_review_queue(connection)


@router.post("/versions/{version_id}/claim")
def claim_document_review(version_id: str, account: RegisteredUser = Depends(require_hr_reviewer), connection: sqlite3.Connection = Depends(db.get_db)):
    try:
        return repository.claim_review(connection, version_id, account.email)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.get("/{document_id}")
def get_governed_document(document_id: str, account: RegisteredUser = Depends(require_hr_account), connection: sqlite3.Connection = Depends(db.get_db)):
    document = repository.get_document(connection, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return document


@router.get("/{document_id}/versions")
def get_version_history(document_id: str, account: RegisteredUser = Depends(require_hr_account), connection: sqlite3.Connection = Depends(db.get_db)):
    if repository.get_document(connection, document_id) is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return repository.list_versions(connection, document_id)


@router.get("/{document_id}/comparison")
def compare_document_versions(document_id: str, account: RegisteredUser = Depends(require_hr_reviewer), connection: sqlite3.Connection = Depends(db.get_db)):
    result = repository.comparison(connection, document_id)
    if result is None:
        raise HTTPException(status_code=404, detail="No proposed version is available for comparison")
    return result


@router.post("/changes/{change_id}/decision")
def review_change(change_id: str, request: ChangeDecisionRequest, account: RegisteredUser = Depends(require_hr_reviewer), connection: sqlite3.Connection = Depends(db.get_db)):
    try:
        return repository.decide_change(connection, change_id, account.email, request.decision, request.comment)
    except KeyError as error:
        raise HTTPException(status_code=404, detail="Document change not found") from error
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.post("/versions/{version_id}/approve")
def approve_version(version_id: str, request: VersionDecisionRequest, account: RegisteredUser = Depends(require_hr_reviewer), connection: sqlite3.Connection = Depends(db.get_db)):
    version = repository.get_version(connection, version_id)
    if version is None:
        raise HTTPException(status_code=404, detail="Document version not found")
    try:
        repository.assert_reviewer(version, account.email)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    total, reviewed, rejected = repository.review_readiness(connection, version_id)
    if total == 0 or reviewed != total or rejected:
        raise HTTPException(status_code=409, detail="All required changes must be accepted before activation")
    document = repository.get_document(connection, version["document_id"])
    try:
        indexed = index_approved_version(version, document["title"])
        return repository.activate_version(connection, version_id, account.email, request.notes, indexed)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.post("/versions/{version_id}/reject")
def reject_version(version_id: str, request: VersionDecisionRequest, account: RegisteredUser = Depends(require_hr_reviewer), connection: sqlite3.Connection = Depends(db.get_db)):
    try:
        return repository.reject_version(connection, version_id, account.email, request.notes)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
