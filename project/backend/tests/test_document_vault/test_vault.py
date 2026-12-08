import asyncio
import hashlib
import io
import time
from datetime import date, timedelta

import fitz
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.dependencies import require_account
from app.api.routes.document_extractions import router as extraction_router
from app.api.routes.documents import router as documents_router
from app.database import db
from app.document_extraction.service import ExtractionService, init_extraction_db
from app.document_vault.adapters import DocumentExtractionVaultAdapter, ManagedEvidenceProvider
from app.document_vault.models import BusinessReviewRequest, ReviewerGrantInput
from app.document_vault.middleware import DocumentUploadLimitMiddleware
from app.document_vault.repository import init_document_vault_db
from app.document_vault.service import (
    DocumentVaultService,
    VaultConflict,
    VaultForbidden,
    VaultIntegrityError,
)
from app.document_vault.storage import (
    DocumentStorage,
    EmptyUpload,
    UnsupportedUpload,
    UploadTooLarge,
    UnsafeStorage,
    display_filename,
)
from app.schemas.auth import RegisteredUser


HR = RegisteredUser(id=1, email="reviewer@hr.com", role="hr")
OTHER_HR = RegisteredUser(id=2, email="other@hr.com", role="hr")
ADMIN = RegisteredUser(id=3, email="admin@admin.com", role="admin")
USER = RegisteredUser(id=4, email="reader@example.com", role="user")


def _pdf_bytes(text="1. Synthetic Policy\nSYNTHETIC policy permits 4 credits."):
    if not text.lstrip().startswith(tuple(f"{number}." for number in range(1, 10))):
        text = f"1. Synthetic Policy\n{text}"
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), text)
    content = document.tobytes()
    document.close()
    return content


def _pdf_with_blank_page():
    document = fitz.open()
    document.new_page().insert_text((72, 72), "SYNTHETIC retained clause.")
    document.new_page()
    content = document.tobytes()
    document.close()
    return content


@pytest.fixture
def vault(tmp_path):
    database_path = tmp_path / "vault.sqlite"
    connection = db.connect(database_path)
    db.init_db(connection)
    init_extraction_db(connection)
    init_document_vault_db(connection)
    for account in (HR, OTHER_HR, ADMIN, USER):
        connection.execute(
            """INSERT INTO users
               (id, email, password_hash, created_at, account_role)
               VALUES (?, ?, 'fixture', ?, ?)""",
            (account.id, account.email, db.utc_now(), account.role),
        )
    connection.commit()
    storage = DocumentStorage(tmp_path / "private")
    service = DocumentVaultService(
        connection, storage, lambda: db.connect(database_path)
    )
    yield service, connection, storage, database_path
    connection.close()


def _approve_extraction(client, version_id, headers):
    result = client.get(f"/api/document-extractions/{version_id}", headers=headers)
    assert result.status_code == 200
    blocks = result.json()["blocks"]
    if blocks:
        result = client.patch(
            f"/api/document-extractions/{version_id}/blocks/{blocks[0]['block_id']}",
            headers=headers,
            json={"action": "approve", "revision": result.json()["revision"]},
        )
        assert result.status_code == 200
    if _has_bulk_approvable(result.json()):
        result = client.post(
            f"/api/document-extractions/{version_id}/approve-remaining",
            headers=headers,
            json={"revision": result.json()["revision"]},
        )
        assert result.status_code == 200
    result = client.post(
        f"/api/document-extractions/{version_id}/finalize",
        headers=headers,
        json={"revision": result.json()["revision"]},
    )
    assert result.status_code == 200
    return result.json()


def _api(vault, current_account=None):
    service, _, storage, database_path = vault
    app = FastAPI()
    app.state.document_storage = storage
    app.state.document_connection_factory = lambda: db.connect(database_path)
    app.state.document_extraction_vault = DocumentExtractionVaultAdapter(
        lambda: db.connect(database_path), storage
    )
    app.include_router(extraction_router)
    app.include_router(documents_router)

    def get_test_db():
        connection = db.connect(database_path)
        try:
            yield connection
        finally:
            connection.close()

    app.dependency_overrides[db.get_db] = get_test_db
    if current_account is not None:
        app.dependency_overrides[require_account] = lambda: current_account["value"]
    return app


def _create_sessions(connection, accounts):
    headers = {}
    for account in accounts:
        token = f"synthetic-session-{account.id}"
        connection.execute(
            """INSERT INTO user_sessions (token_hash, user_id, expires_at)
               VALUES (?, ?, ?)""",
            (
                hashlib.sha256(token.encode("ascii")).hexdigest(),
                account.id,
                int(time.time()) + 600,
            ),
        )
        headers[account.id] = {"Authorization": f"Bearer {token}"}
    connection.commit()
    return headers


def _has_bulk_approvable(extraction):
    eligible_units = {
        unit["location"]["index"]
        for unit in extraction["units"]
        if unit["quality"] == "HIGH_QUALITY"
    }
    return any(
        block["review_status"] == "PENDING"
        and block["quality"] == "HIGH_QUALITY"
        and block["location"]["index"] in eligible_units
        for block in extraction["blocks"]
    )


def _grant_reviewer(client, current_account, version_id=None):
    current_account["value"] = ADMIN
    body = {
        "reviewers": [{
            "user_id": HR.id,
            "version_id": version_id,
            "can_review_extraction": True,
            "can_approve_business": True,
        }]
    }
    return body


def test_storage_streaming_limits_format_and_opaque_immutable_keys(tmp_path):
    storage = DocumentStorage(tmp_path / "private")
    with pytest.raises(EmptyUpload):
        storage.stage(io.BytesIO(b""), "empty.txt", "text/plain")
    assert list(storage.staging_dir.iterdir()) == []

    with pytest.raises(UnsupportedUpload):
        storage.stage(io.BytesIO(b"legacy"), "legacy.doc", "application/msword")
    assert list(storage.staging_dir.iterdir()) == []

    with pytest.raises(UploadTooLarge):
        storage.stage(
            io.BytesIO(b"x" * (25 * 1024 * 1024 + 1)),
            "large.txt",
            "text/plain",
        )
    assert list(storage.staging_dir.iterdir()) == []

    staged, filename = storage.stage(
        io.BytesIO(b"SYNTHETIC private text"), r"..\..\secret.txt", "text/plain"
    )
    assert filename == "secret.txt"
    destination = storage.publish(staged.staging_key, "a" * 32)
    assert destination.parent == storage.objects_dir
    assert destination.read_bytes() == b"SYNTHETIC private text"
    with pytest.raises(UnsafeStorage):
        storage.publish(staged.staging_key, "a" * 32)
    assert display_filename("C:\\private\\policy.txt") == "policy.txt"
    storage.remove_staged(staged.staging_key)


def test_upload_middleware_bounds_chunked_request_body():
    messages = [
        {"type": "http.request", "body": b"12345", "more_body": True},
        {"type": "http.request", "body": b"6", "more_body": False},
    ]
    responses = []

    async def receive():
        return messages.pop(0)

    async def send(message):
        responses.append(message)

    async def app(scope, receive, send):
        while True:
            message = await receive()
            if not message.get("more_body", False):
                break
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    middleware = DocumentUploadLimitMiddleware(app, max_body_size=5)
    asyncio.run(
        middleware(
            {"type": "http", "method": "POST", "path": "/api/documents/abc/versions",
             "headers": []},
            receive,
            send,
        )
    )

    assert responses[0]["status"] == 413
    assert responses[1]["body"] == b'{"detail": "upload_too_large"}'
    responses.clear()
    asyncio.run(
        middleware(
            {"type": "http", "method": "POST", "path": "/api/documents",
             "headers": [(b"content-length", b"invalid")]},
            receive,
            send,
        )
    )
    assert responses[0]["status"] == 400
    assert responses[1]["body"] == b'{"detail": "invalid_content_length"}'


def test_upload_requires_authorized_role_and_failed_persistence_cleans_stage(vault):
    service, connection, storage, _ = vault
    with pytest.raises(VaultForbidden):
        service.upload_initial(
            USER, "Synthetic", io.BytesIO(b"SYNTHETIC"), "policy.txt", "text/plain", None
        )

    connection.execute(
        """CREATE TRIGGER reject_document_insert BEFORE INSERT ON documents
           BEGIN SELECT RAISE(ABORT, 'fixture failure'); END"""
    )
    connection.commit()
    with pytest.raises(VaultConflict):
        service.upload_initial(
            HR, "Synthetic", io.BytesIO(b"SYNTHETIC"), "policy.txt", "text/plain", None
        )
    assert list(storage.staging_dir.iterdir()) == []
    assert list(storage.objects_dir.iterdir()) == []
    assert connection.execute("SELECT COUNT(*) FROM documents").fetchone()[0] == 0


def test_pdf_upload_extraction_review_business_activation_and_evidence(vault):
    _, connection, storage, database_path = vault
    headers = _create_sessions(connection, (HR, OTHER_HR, ADMIN, USER))
    app = _api(vault)
    provider = ManagedEvidenceProvider(lambda: db.connect(database_path), storage)

    with TestClient(app) as client:
        pdf = _pdf_bytes()
        assert client.post("/api/documents", files={"file": ("travel.pdf", pdf)}).status_code == 401
        uploaded = client.post(
            "/api/documents",
            data={"title": "Synthetic travel policy"},
            files={"file": ("travel.pdf", pdf, "application/pdf")},
            headers=headers[HR.id],
        )
        assert uploaded.status_code == 201, uploaded.text
        created = uploaded.json()
        document_id, version_id = created["document_id"], created["version_id"]
        assert created["business_status"] == "PENDING_REVIEW"
        assert created["extraction_status"] == "PENDING_EXTRACTION_REVIEW"
        assert len(document_id) == len(version_id) == 32
        detail = client.get(
            f"/api/documents/{document_id}", headers=headers[HR.id]
        )
        assert detail.status_code == 200
        assert detail.json()["document_id"] == document_id
        assert client.get(
            f"/api/documents/{document_id}", headers=headers[USER.id]
        ).status_code == 404
        storage_row = connection.execute(
            "SELECT storage_key, source_sha256 FROM document_versions WHERE version_id = ?",
            (version_id,),
        ).fetchone()
        assert storage.read_verified(
            storage_row["storage_key"], storage_row["source_sha256"]
        ) == pdf
        assert provider.get_evidence(HR, document_id, version_id) == ([], [])
        assert client.get(
            f"/api/document-extractions/{version_id}",
            headers=headers[OTHER_HR.id],
        ).status_code == 404
        assert client.get(
            f"/api/document-extractions/{version_id}",
            headers=headers[ADMIN.id],
        ).status_code == 403
        assert client.get(
            "/api/documents/review-queue", headers=headers[HR.id]
        ).json()["items"] == []
        assert client.patch(
            f"/api/documents/{document_id}/reviewers",
            json={
                "reviewers": [{
                    "user_id": HR.id,
                    "version_id": version_id,
                    "can_review_extraction": True,
                    "can_approve_business": True,
                }]
            },
            headers=headers[ADMIN.id],
        ).status_code == 200

        queued = client.get(
            "/api/documents/review-queue", headers=headers[HR.id]
        ).json()["items"]
        assert [item["version_id"] for item in queued] == [version_id]
        assert queued[0]["can_review_extraction"] is True
        assert queued[0]["can_approve_business"] is True
        extraction_url = f"/api/document-extractions/{version_id}"
        initial_extraction = client.get(extraction_url, headers=headers[HR.id])
        assert initial_extraction.status_code == 200
        first_block = initial_extraction.json()["blocks"][0]
        block_review = client.patch(
            f"{extraction_url}/blocks/{first_block['block_id']}",
            headers=headers[HR.id],
            json={
                "action": "approve",
                "revision": initial_extraction.json()["revision"],
            },
        )
        assert block_review.status_code == 200
        pending_business = client.get(
            f"/api/documents/{document_id}/versions/{version_id}",
            headers=headers[HR.id],
        ).json()
        premature = client.post(
            f"/api/documents/{document_id}/versions/{version_id}/review",
            headers=headers[HR.id],
            json={"decision": "approve", "revision": pending_business["revision"]},
        )
        assert premature.status_code == 409
        activation_before_extraction = client.post(
            f"/api/documents/{document_id}/versions/{version_id}/activate",
            headers=headers[HR.id],
            json={"revision": pending_business["revision"]},
        )
        assert activation_before_extraction.status_code == 409
        review_result = block_review
        if _has_bulk_approvable(review_result.json()):
            review_result = client.post(
                f"{extraction_url}/approve-remaining",
                headers=headers[HR.id],
                json={"revision": review_result.json()["revision"]},
            )
            assert review_result.status_code == 200
        finalized = client.post(
            f"{extraction_url}/finalize",
            headers=headers[HR.id],
            json={"revision": review_result.json()["revision"]},
        )
        assert finalized.status_code == 200
        reviewed = finalized.json()
        assert reviewed["status"] == "EXTRACTION_APPROVED"
        current_version = client.get(
            f"/api/documents/{document_id}/versions/{version_id}",
            headers=headers[HR.id],
        )
        assert current_version.status_code == 200
        response = client.post(
            f"/api/documents/{document_id}/versions/{version_id}/review",
            json={"decision": "approve", "revision": current_version.json()["revision"]},
            headers=headers[HR.id],
        )
        assert response.status_code == 200, response.text
        assert response.json()["business_status"] == "EFFECTIVE"
        duplicate = client.post(
            f"/api/documents/{document_id}/versions/{version_id}/review",
            json={"decision": "approve", "revision": response.json()["revision"]},
            headers=headers[HR.id],
        )
        assert duplicate.status_code == 409

        extraction_connection = db.connect(database_path)
        try:
            result = ExtractionService(extraction_connection).get_extraction_result(version_id)
            source_row = connection.execute(
                "SELECT source_sha256 FROM document_versions WHERE version_id = ?",
                (version_id,),
            ).fetchone()
            assert result.source_sha256 == source_row["source_sha256"]
        finally:
            extraction_connection.close()
        chunks, warnings = provider.get_evidence(HR, document_id, version_id)
        assert warnings == []
        assert chunks and all(chunk.document_version == version_id for chunk in chunks)
        assert chunks[0].extraction is not None

        assert provider.get_evidence(USER, document_id, version_id) == ([], [])
        assert client.get(
            f"/api/documents/{document_id}/versions/{version_id}/download",
            headers=headers[USER.id],
        ).status_code == 404

        permissions = client.patch(
            f"/api/documents/{document_id}/permissions",
            json={"permissions": [{"principal_type": "user", "user_id": USER.id}]},
            headers=headers[ADMIN.id],
        )
        assert permissions.status_code == 200
        assert client.get(
            f"/api/documents/{document_id}/versions/{version_id}/download",
            headers=headers[USER.id],
        ).content == pdf
        assert provider.get_evidence(USER, document_id, version_id)[0]

        assert client.patch(
            f"/api/documents/{document_id}/permissions",
            json={"permissions": []},
            headers=headers[ADMIN.id],
        ).status_code == 200
        assert client.get(
            f"/api/documents/{document_id}/versions/{version_id}/download",
            headers=headers[USER.id],
        ).status_code == 404
        assert provider.get_evidence(USER, document_id, version_id) == ([], [])
        admin_upload = client.post(
            "/api/documents",
            data={"title": "Synthetic admin policy"},
            files={"file": ("admin.txt", b"SYNTHETIC admin document", "text/plain")},
            headers=headers[ADMIN.id],
        )
        assert admin_upload.status_code == 201, admin_upload.text


def test_partial_amendment_uses_reviewed_comparison_and_provenance(vault):
    service, _, _, _ = vault
    current = {"value": HR}
    app = _api(vault, current)
    with TestClient(app) as client:
        first = client.post(
            "/api/documents",
            data={"title": "Synthetic policy"},
            files={"file": ("policy.pdf", _pdf_bytes(), "application/pdf")},
        ).json()
        current["value"] = ADMIN
        assert client.patch(
            f"/api/documents/{first['document_id']}/reviewers",
            json=_grant_reviewer(client, current),
        ).status_code == 200
        current["value"] = HR
        _approve_extraction(
            client, first["version_id"], {"Authorization": "Bearer synthetic"}
        )
        version = client.get(
            f"/api/documents/{first['document_id']}/versions/{first['version_id']}"
        ).json()
        approved = client.post(
            f"/api/documents/{first['document_id']}/versions/{first['version_id']}/review",
            json={"decision": "approve", "revision": version["revision"]},
        )
        assert approved.status_code == 200, approved.text

        amendment = client.post(
            f"/api/documents/{first['document_id']}/versions",
            data={
                "base_version_id": first["version_id"],
                "amendment_type": "partial",
            },
            files={"file": ("amendment.txt", b"1. Policy changes.", "text/plain")},
        )
        assert amendment.status_code == 201, amendment.text
        _approve_extraction(
            client,
            amendment.json()["version_id"],
            {"Authorization": "Bearer synthetic"},
        )
        comparison = client.get(
            f"/api/documents/{first['document_id']}/versions/{amendment.json()['version_id']}/comparison"
        )
        assert comparison.status_code == 200
        assert comparison.json()["status"] == "AMENDMENT_COMPARISON_READY"
        assert [change["section_id"] for change in comparison.json()["changes"]] == ["1"]
        approved_amendment = client.post(
            f"/api/documents/{first['document_id']}/versions/{amendment.json()['version_id']}/review",
            json={
                "decision": "approve",
                "revision": comparison.json()["revision"],
                "section_decisions": [
                    {"section_id": "1", "decision": "accepted"}
                ],
            },
        )
        assert approved_amendment.status_code == 200, approved_amendment.text
        assert approved_amendment.json()["business_status"] == "EFFECTIVE"
        assert client.get(
            f"/api/documents/{first['document_id']}/versions/{amendment.json()['version_id']}"
        ).json()["business_status"] == "EFFECTIVE"


def test_future_full_replacement_requires_explicit_due_activation(vault):
    _, _, _, _ = vault
    current = {"value": HR}
    app = _api(vault, current)
    with TestClient(app) as client:
        initial = client.post(
            "/api/documents",
            data={"title": "Synthetic policy"},
            files={"file": ("policy.pdf", _pdf_bytes(), "application/pdf")},
        ).json()
        current["value"] = ADMIN
        assert client.patch(
            f"/api/documents/{initial['document_id']}/reviewers",
            json=_grant_reviewer(client, current),
        ).status_code == 200
        current["value"] = HR
        _approve_extraction(client, initial["version_id"], {})
        current_version = client.get(
            f"/api/documents/{initial['document_id']}/versions/{initial['version_id']}"
        ).json()
        approved = client.post(
            f"/api/documents/{initial['document_id']}/versions/{initial['version_id']}/review",
            json={"decision": "approve", "revision": current_version["revision"]},
        )
        assert approved.status_code == 200, approved.text
        assert approved.json()["business_status"] == "EFFECTIVE"

        future = (date.today() + timedelta(days=2)).isoformat()
        candidate = client.post(
            f"/api/documents/{initial['document_id']}/versions",
            data={
                "base_version_id": initial["version_id"],
                "amendment_type": "full_replacement",
                "effective_date": future,
            },
            files={"file": ("replacement.pdf", _pdf_bytes("SYNTHETIC replacement"), "application/pdf")},
        ).json()
        _approve_extraction(client, candidate["version_id"], {})
        version = client.get(
            f"/api/documents/{initial['document_id']}/versions/{candidate['version_id']}"
        ).json()
        approved = client.post(
            f"/api/documents/{initial['document_id']}/versions/{candidate['version_id']}/review",
            json={
                "decision": "approve",
                "revision": version["revision"],
                "section_decisions": [
                    {"section_id": "1", "decision": "accepted"}
                ],
            },
        )
        assert approved.json()["business_status"] == "APPROVED"
        activation = client.post(
            f"/api/documents/{initial['document_id']}/versions/{candidate['version_id']}/activate",
            json={"revision": approved.json()["revision"]},
        )
        assert activation.status_code == 409
        assert client.get(
            f"/api/documents/{initial['document_id']}/versions/{initial['version_id']}"
        ).json()["business_status"] == "EFFECTIVE"


def test_rejection_preserves_previous_effective_version(vault):
    _, connection, storage, database_path = vault
    current = {"value": HR}
    app = _api(vault, current)
    provider = ManagedEvidenceProvider(lambda: db.connect(database_path), storage)
    with TestClient(app) as client:
        initial = client.post(
            "/api/documents",
            data={"title": "Synthetic policy"},
            files={"file": ("policy.pdf", _pdf_bytes(), "application/pdf")},
        ).json()
        current["value"] = ADMIN
        assert client.patch(
            f"/api/documents/{initial['document_id']}/reviewers",
            json=_grant_reviewer(client, current),
        ).status_code == 200
        current["value"] = HR
        _approve_extraction(client, initial["version_id"], {})
        version = client.get(
            f"/api/documents/{initial['document_id']}/versions/{initial['version_id']}"
        ).json()
        approved = client.post(
            f"/api/documents/{initial['document_id']}/versions/{initial['version_id']}/review",
            json={"decision": "approve", "revision": version["revision"]},
        )
        assert approved.status_code == 200
        assert approved.json()["business_status"] == "EFFECTIVE"

        amendment = client.post(
            f"/api/documents/{initial['document_id']}/versions",
            data={
                "base_version_id": initial["version_id"],
                "amendment_type": "full_replacement",
            },
            files={
                "file": (
                    "replacement.pdf",
                    _pdf_bytes("SYNTHETIC proposed replacement clause."),
                    "application/pdf",
                )
            },
        )
        assert amendment.status_code == 201, amendment.text
        _approve_extraction(client, amendment.json()["version_id"], {})
        candidate = client.get(
            f"/api/documents/{initial['document_id']}/versions/{amendment.json()['version_id']}"
        ).json()
        rejected = client.post(
            f"/api/documents/{initial['document_id']}/versions/{amendment.json()['version_id']}/review",
            json={
                "decision": "reject",
                "revision": candidate["revision"],
                "notes": "Synthetic reviewer rejected this replacement.",
            },
        )
        assert rejected.status_code == 200
        assert rejected.json()["business_status"] == "REJECTED"
        assert client.get(
            f"/api/documents/{initial['document_id']}/versions/{initial['version_id']}"
        ).json()["business_status"] == "EFFECTIVE"
        assert provider.get_evidence(HR, initial["document_id"], initial["version_id"])[0]
        assert provider.get_evidence(HR, initial["document_id"], amendment.json()["version_id"]) == (
            [],
            [],
        )
        service_count = connection.execute(
            "SELECT COUNT(*) FROM document_reviews WHERE version_id = ? AND decision = 'reject'",
            (amendment.json()["version_id"],),
        ).fetchone()[0]
        assert service_count == 1


def test_incomplete_coverage_and_unapproved_corrections_cannot_activate(vault):
    service, _, _, database_path = vault
    current = {"value": HR}
    app = _api(vault, current)
    with TestClient(app) as client:
        upload = client.post(
            "/api/documents",
            data={"title": "Synthetic coverage policy"},
            files={"file": ("coverage.pdf", _pdf_with_blank_page(), "application/pdf")},
        )
        assert upload.status_code == 201, upload.text
        document_id, version_id = upload.json()["document_id"], upload.json()["version_id"]
        current["value"] = ADMIN
        assert client.patch(
            f"/api/documents/{document_id}/reviewers",
            json=_grant_reviewer(client, current),
        ).status_code == 200
        current["value"] = HR
        extraction_url = f"/api/document-extractions/{version_id}"
        extraction = client.get(extraction_url).json()
        assert extraction["coverage_warnings"]
        reviewed = _approve_extraction(client, version_id, {})
        assert reviewed["status"] == "PARTIALLY_APPROVED"
        assert reviewed["coverage_warnings"]
        version = client.get(f"/api/documents/{document_id}/versions/{version_id}").json()
        blocked = client.post(
            f"/api/documents/{document_id}/versions/{version_id}/review",
            json={"decision": "approve", "revision": version["revision"]},
        )
        assert blocked.status_code == 409
        assert blocked.json()["detail"] == "extraction_not_fully_approved"

        second = client.post(
            "/api/documents",
            data={"title": "Synthetic correction policy"},
            files={"file": ("correction.pdf", _pdf_bytes(), "application/pdf")},
        ).json()
        current["value"] = ADMIN
        assert client.patch(
            f"/api/documents/{second['document_id']}/reviewers",
            json=_grant_reviewer(client, current),
        ).status_code == 200
        current["value"] = HR
        correction_url = f"/api/document-extractions/{second['version_id']}"
        pending = client.get(correction_url).json()
        block = pending["blocks"][0]
        corrected = client.patch(
            f"{correction_url}/blocks/{block['block_id']}",
            json={
                "action": "correct",
                "revision": pending["revision"],
                "corrected_text": "Synthetic unapproved correction.",
            },
        )
        assert corrected.status_code == 200
        assert corrected.json()["blocks"][0]["review_status"] == "CORRECTED"
        cannot_finalize = client.post(
            f"{correction_url}/finalize",
            json={"revision": corrected.json()["revision"]},
        )
        assert cannot_finalize.status_code == 409
        extraction_connection = db.connect(database_path)
        try:
            assert ExtractionService(extraction_connection).get_approved_content(
                second["version_id"]
            ) is None
        finally:
            extraction_connection.close()
        second_version = client.get(
            f"/api/documents/{second['document_id']}/versions/{second['version_id']}"
        ).json()
        approval = client.post(
            f"/api/documents/{second['document_id']}/versions/{second['version_id']}/review",
            json={"decision": "approve", "revision": second_version["revision"]},
        )
        assert approval.status_code == 409
        assert service.get_version(HR, second["document_id"], second["version_id"]).business_status == "PENDING_REVIEW"


def test_stale_amendment_cannot_replace_newer_effective_version(vault):
    _, _, _, _ = vault
    current = {"value": HR}
    app = _api(vault, current)
    with TestClient(app) as client:
        initial = client.post(
            "/api/documents",
            data={"title": "Synthetic concurrent policy"},
            files={"file": ("policy.pdf", _pdf_bytes(), "application/pdf")},
        ).json()
        current["value"] = ADMIN
        assert client.patch(
            f"/api/documents/{initial['document_id']}/reviewers",
            json=_grant_reviewer(client, current),
        ).status_code == 200
        current["value"] = HR
        _approve_extraction(client, initial["version_id"], {})
        initial_version = client.get(
            f"/api/documents/{initial['document_id']}/versions/{initial['version_id']}"
        ).json()
        first_approval = client.post(
            f"/api/documents/{initial['document_id']}/versions/{initial['version_id']}/review",
            json={"decision": "approve", "revision": initial_version["revision"]},
        )
        assert first_approval.status_code == 200
        assert first_approval.json()["business_status"] == "EFFECTIVE"

        candidates = []
        for label in ("first", "stale"):
            candidate = client.post(
                f"/api/documents/{initial['document_id']}/versions",
                data={
                    "base_version_id": initial["version_id"],
                    "amendment_type": "full_replacement",
                },
                files={
                    "file": (
                        f"{label}.pdf",
                        _pdf_bytes(f"SYNTHETIC {label} replacement."),
                        "application/pdf",
                    )
                },
            )
            assert candidate.status_code == 201, candidate.text
            _approve_extraction(client, candidate.json()["version_id"], {})
            candidates.append(candidate.json())

        first_version = client.get(
            f"/api/documents/{initial['document_id']}/versions/{candidates[0]['version_id']}"
        ).json()
        activated = client.post(
            f"/api/documents/{initial['document_id']}/versions/{candidates[0]['version_id']}/review",
            json={
                "decision": "approve",
                "revision": first_version["revision"],
                "section_decisions": [
                    {"section_id": "1", "decision": "accepted"}
                ],
            },
        )
        assert activated.status_code == 200
        assert activated.json()["business_status"] == "EFFECTIVE"

        stale_version = client.get(
            f"/api/documents/{initial['document_id']}/versions/{candidates[1]['version_id']}"
        ).json()
        stale = client.post(
            f"/api/documents/{initial['document_id']}/versions/{candidates[1]['version_id']}/review",
            json={"decision": "approve", "revision": stale_version["revision"]},
        )
        assert stale.status_code == 409
        assert stale.json()["detail"] == "stale_base_version"
        assert client.get(
            f"/api/documents/{initial['document_id']}/versions/{candidates[0]['version_id']}"
        ).json()["business_status"] == "EFFECTIVE"
        assert client.get(
            f"/api/documents/{initial['document_id']}/versions/{candidates[1]['version_id']}"
        ).json()["business_status"] == "PENDING_REVIEW"


def test_reviewer_revocation_and_admin_extraction_denial(vault):
    _, connection, _, _ = vault
    headers = _create_sessions(connection, (HR, ADMIN))
    app = _api(vault)
    with TestClient(app) as client:
        upload = client.post(
            "/api/documents",
            data={"title": "Synthetic policy"},
            files={"file": ("policy.pdf", _pdf_bytes(), "application/pdf")},
            headers=headers[HR.id],
        ).json()
        assert client.patch(
            f"/api/documents/{upload['document_id']}/reviewers",
            json={
                "reviewers": [{
                    "user_id": HR.id,
                    "can_review_extraction": True,
                    "can_approve_business": True,
                }]
            },
            headers=headers[ADMIN.id],
        ).status_code == 200
        assert client.get(
            f"/api/document-extractions/{upload['version_id']}",
            headers=headers[HR.id],
        ).status_code == 200
        assert client.get(
            f"/api/document-extractions/{upload['version_id']}",
            headers=headers[ADMIN.id],
        ).status_code == 403
        assert client.patch(
            f"/api/documents/{upload['document_id']}/reviewers",
            json={"reviewers": []},
            headers=headers[ADMIN.id],
        ).status_code == 200
        assert client.get(
            f"/api/document-extractions/{upload['version_id']}",
            headers=headers[HR.id],
        ).status_code == 404


def test_admin_can_assign_one_active_hr_reviewer_from_overview(vault):
    _, connection, _, _ = vault
    headers = _create_sessions(connection, (HR, OTHER_HR, ADMIN))
    app = _api(vault)
    with TestClient(app) as client:
        upload = client.post(
            "/api/documents",
            data={"title": "Synthetic assignment policy"},
            files={"file": ("policy.txt", b"1. Synthetic policy", "text/plain")},
            headers=headers[HR.id],
        ).json()
        db.set_hr_reviewer_assignment(
            connection, email=HR.email, actor="synthetic-admin"
        )

        assert client.get(
            "/api/documents/reviewer-assignment-overview",
            headers=headers[OTHER_HR.id],
        ).status_code == 403
        overview = client.get(
            "/api/documents/reviewer-assignment-overview",
            headers=headers[ADMIN.id],
        )
        assert overview.status_code == 200, overview.text
        assert overview.json()["reviewers"] == [
            {"user_id": HR.id, "email": HR.email, "role": "hr_reviewer"}
        ]
        assert overview.json()["documents"][0]["version_id"] == upload["version_id"]
        assert overview.json()["documents"][0]["reviewer_user_id"] is None

        assigned = client.patch(
            f"/api/documents/{upload['document_id']}/reviewers",
            headers=headers[ADMIN.id],
            json={
                "reviewers": [{
                    "user_id": HR.id,
                    "version_id": upload["version_id"],
                    "can_review_extraction": True,
                    "can_approve_business": True,
                }]
            },
        )
        assert assigned.status_code == 200, assigned.text
        refreshed = client.get(
            "/api/documents/reviewer-assignment-overview",
            headers=headers[ADMIN.id],
        ).json()
        assert refreshed["documents"][0]["reviewer_user_id"] == HR.id
        assert refreshed["documents"][0]["reviewer_email"] == HR.email


def test_admin_can_bulk_assign_and_reassign_pending_documents(vault):
    _, connection, _, _ = vault
    db.set_hr_reviewer_assignment(
        connection, email=HR.email, actor="synthetic-admin"
    )
    db.set_hr_reviewer_assignment(
        connection, email=OTHER_HR.email, actor="synthetic-admin"
    )
    headers = _create_sessions(connection, (HR, OTHER_HR, ADMIN))
    app = _api(vault)
    with TestClient(app) as client:
        for title in ("Synthetic emergency policy", "Synthetic leave policy"):
            upload = client.post(
                "/api/documents",
                data={"title": title},
                files={"file": ("policy.txt", b"1. Synthetic policy", "text/plain")},
                headers=headers[OTHER_HR.id],
            )
            assert upload.status_code == 201, upload.text

        forbidden = client.post(
            f"/api/documents/reviewer-assignments/{HR.id}/pending",
            headers=headers[OTHER_HR.id],
        )
        assert forbidden.status_code == 403

        assigned = client.post(
            f"/api/documents/reviewer-assignments/{HR.id}/pending",
            headers=headers[ADMIN.id],
        )
        assert assigned.status_code == 200, assigned.text
        assert assigned.json() == {
            "reviewer_user_id": HR.id,
            "assigned_documents": 2,
            "reassigned_documents": 0,
            "unchanged_documents": 0,
        }

        queue = client.get(
            "/api/documents/review-queue", headers=headers[HR.id]
        )
        assert queue.status_code == 200, queue.text
        assert len(queue.json()["items"]) == 2
        assert all(item["can_review_extraction"] for item in queue.json()["items"])

        repeated = client.post(
            f"/api/documents/reviewer-assignments/{HR.id}/pending",
            headers=headers[ADMIN.id],
        )
        assert repeated.status_code == 200
        assert repeated.json() == {
            "reviewer_user_id": HR.id,
            "assigned_documents": 0,
            "reassigned_documents": 0,
            "unchanged_documents": 2,
        }

        reassigned = client.post(
            f"/api/documents/reviewer-assignments/{OTHER_HR.id}/pending",
            headers=headers[ADMIN.id],
        )
        assert reassigned.status_code == 200, reassigned.text
        assert reassigned.json() == {
            "reviewer_user_id": OTHER_HR.id,
            "assigned_documents": 0,
            "reassigned_documents": 2,
            "unchanged_documents": 0,
        }
        assert client.get(
            "/api/documents/review-queue", headers=headers[HR.id]
        ).json()["items"] == []
        assert len(client.get(
            "/api/documents/review-queue", headers=headers[OTHER_HR.id]
        ).json()["items"]) == 2


def test_assigned_hr_reviewer_role_and_detail_scope(vault):
    service, connection, _, _ = vault
    reviewer = RegisteredUser(
        id=5, email="assigned-reviewer@hr.com", role="hr_reviewer"
    )
    connection.execute(
        """INSERT INTO users
           (id, email, password_hash, created_at, account_role)
           VALUES (?, ?, 'fixture', ?, 'hr')""",
        (reviewer.id, reviewer.email, db.utc_now()),
    )
    db.set_hr_reviewer_assignment(
        connection, email=reviewer.email, actor="synthetic-admin"
    )

    headers = _create_sessions(connection, (HR, reviewer))
    app = _api(vault)
    with TestClient(app) as client:
        uploaded = client.post(
            "/api/documents",
            data={"title": "Synthetic assigned-reviewer policy"},
            files={
                "file": (
                    "assigned-policy.txt",
                    b"1. Access\nSynthetic access requires review.",
                    "text/plain",
                )
            },
            headers=headers[HR.id],
        )
        assert uploaded.status_code == 201, uploaded.text
        uploaded = uploaded.json()
        document_id, version_id = uploaded["document_id"], uploaded["version_id"]

        service.replace_reviewers(
            ADMIN,
            document_id,
            [
                ReviewerGrantInput(
                    user_id=reviewer.id,
                    can_review_extraction=True,
                    can_approve_business=True,
                )
            ],
        )

        detail = client.get(
            f"/api/documents/{document_id}", headers=headers[reviewer.id]
        )
        assert detail.status_code == 200, detail.text
        assert detail.json()["document_id"] == document_id
        queue = client.get(
            "/api/documents/review-queue", headers=headers[reviewer.id]
        )
        assert queue.status_code == 200, queue.text
        assert [item["version_id"] for item in queue.json()["items"]] == [version_id]
        assert client.get(
            f"/api/document-extractions/{version_id}",
            headers=headers[reviewer.id],
        ).status_code == 200

        extraction = _approve_extraction(
            client, version_id, headers[reviewer.id]
        )
        assert extraction["status"] == "EXTRACTION_APPROVED"
        version = client.get(
            f"/api/documents/{document_id}/versions/{version_id}",
            headers=headers[reviewer.id],
        )
        assert version.status_code == 200, version.text
        approved = client.post(
            f"/api/documents/{document_id}/versions/{version_id}/review",
            json={"decision": "approve", "revision": version.json()["revision"]},
            headers=headers[reviewer.id],
        )
        assert approved.status_code == 200, approved.text
        assert approved.json()["business_status"] == "EFFECTIVE"

        db.set_hr_reviewer_assignment(
            connection,
            email=reviewer.email,
            actor="synthetic-admin",
            active=False,
        )
        assert client.get(
            f"/api/documents/{document_id}", headers=headers[reviewer.id]
        ).status_code == 401
        assert client.get(
            f"/api/document-extractions/{version_id}",
            headers=headers[reviewer.id],
        ).status_code == 401

        db.set_hr_reviewer_assignment(
            connection, email=reviewer.email, actor="synthetic-admin"
        )
        headers[reviewer.id] = _create_sessions(connection, (reviewer,))[reviewer.id]
        service.replace_reviewers(ADMIN, document_id, [])
        assert client.get(
            f"/api/documents/{document_id}", headers=headers[reviewer.id]
        ).status_code == 404
        assert client.get(
            f"/api/document-extractions/{version_id}",
            headers=headers[reviewer.id],
        ).status_code == 404
        assert client.get(
            "/api/documents/review-queue", headers=headers[reviewer.id]
        ).json()["items"] == []


def test_base_version_and_review_revision_are_enforced(vault):
    service, connection, _, _ = vault
    uploaded = service.upload_initial(
        HR, "Synthetic", io.BytesIO(b"SYNTHETIC policy"),
        "policy.txt", "text/plain", None,
    )
    service.replace_reviewers(
        ADMIN,
        uploaded.document_id,
        [ReviewerGrantInput(
            user_id=HR.id, can_review_extraction=True, can_approve_business=True,
        )],
    )
    with pytest.raises(VaultConflict, match="version_revision_changed"):
        service.review_version(
            HR, uploaded.document_id, uploaded.version_id,
            BusinessReviewRequest(decision="reject", revision=1, notes="Synthetic rejection"),
        )

    with pytest.raises(VaultConflict, match="base_version_is_not_effective"):
        service.upload_amendment(
            HR, uploaded.document_id, io.BytesIO(b"SYNTHETIC amendment"),
            "amendment.txt", "text/plain", "f" * 32, "full_replacement", None,
        )
    assert connection.execute(
        "SELECT COUNT(*) FROM document_versions WHERE document_id = ?",
        (uploaded.document_id,),
    ).fetchone()[0] == 1


def test_source_fingerprint_mismatch_fails_closed_and_is_audited(vault):
    service, connection, storage, _ = vault
    uploaded = service.upload_initial(
        HR, "Synthetic", io.BytesIO(b"SYNTHETIC original policy"),
        "policy.txt", "text/plain", None,
    )
    row = connection.execute(
        "SELECT storage_key FROM document_versions WHERE version_id = ?",
        (uploaded.version_id,),
    ).fetchone()
    stored_path = storage.object_path(row["storage_key"])
    stored_path.unlink()
    stored_path.write_bytes(b"SYNTHETIC tampered policy")

    with pytest.raises(VaultIntegrityError, match="document_integrity_check_failed"):
        service.read_original(HR, uploaded.document_id, uploaded.version_id)
    assert service.get_version(
        HR, uploaded.document_id, uploaded.version_id
    ).business_status == "FAILED"
    assert connection.execute(
        """SELECT COUNT(*) FROM document_audit_events
           WHERE version_id = ? AND event_type = 'integrity_failure'""",
        (uploaded.version_id,),
    ).fetchone()[0] == 1


def test_approved_amendment_retrieval_citations_and_rejection_are_end_to_end(
    vault, monkeypatch
):
    _, connection, storage, database_path = vault
    current = {"value": HR}
    app = _api(vault, current)
    provider = ManagedEvidenceProvider(lambda: db.connect(database_path), storage)

    class EmptyRetriever:
        docs = {}

        def search_many(self, queries, _role):
            return [[] for _ in queries]

    class SupportedVerifier:
        def __call__(self, _system, _user, _schema, **_kwargs):
            from app.schemas.verification import FactVerificationDecision, Verdict

            return FactVerificationDecision(
                verdict=Verdict.SUPPORTED,
                explanation="The active resolved section supports the claim.",
            )

    from app.agents.fact_verification import FactVerificationAgent
    from app.api.routes.verify import router as verification_router
    from app.orchestration.workflow import build_post_retrieval_graph
    from app.schemas.verification import Claim
    from app.services import verification_service

    graph = build_post_retrieval_graph(
        fact_agent=FactVerificationAgent(llm_client=SupportedVerifier())
    )
    monkeypatch.setattr(
        verification_service, "build_post_retrieval_graph", lambda: graph
    )
    monkeypatch.setattr(
        verification_service.claim_extraction,
        "run",
        lambda *_args, **_kwargs: {
            "claims": [
                Claim(
                    claim_id="C-return",
                    claim_text="The return period is 14 days.",
                )
            ]
        },
    )
    monkeypatch.setattr(
        verification_service.evidence_retrieval,
        "get_retriever",
        lambda: EmptyRetriever(),
    )
    app.state.managed_document_evidence_provider = provider
    app.include_router(verification_router)

    with TestClient(app) as client:
        original = client.post(
            "/api/documents",
            data={"title": "Synthetic returns policy"},
            files={
                "file": (
                    "returns.txt",
                    (
                        "1. Return period\n"
                        "Customers may return items within 30 days.\n\n"
                        "2. Receipt requirement\n"
                        "A receipt is required for every return."
                    ).encode(),
                    "text/plain",
                )
            },
        )
        assert original.status_code == 201, original.text
        original = original.json()
        document_id, original_version_id = (
            original["document_id"],
            original["version_id"],
        )

        current["value"] = ADMIN
        assert client.patch(
            f"/api/documents/{document_id}/reviewers",
            json=_grant_reviewer(client, current),
        ).status_code == 200
        assert provider.get_evidence(USER, document_id, original_version_id) == ([], [])
        current["value"] = HR
        _approve_extraction(client, original_version_id, {})
        original_meta = client.get(
            f"/api/documents/{document_id}/versions/{original_version_id}"
        ).json()
        approved_original = client.post(
            f"/api/documents/{document_id}/versions/{original_version_id}/review",
            json={"decision": "approve", "revision": original_meta["revision"]},
        )
        assert approved_original.status_code == 200, approved_original.text
        assert approved_original.json()["business_status"] == "EFFECTIVE"

        current["value"] = ADMIN
        assert client.patch(
            f"/api/documents/{document_id}/permissions",
            json={"permissions": [{"principal_type": "user", "user_id": USER.id}]},
        ).status_code == 200
        current["value"] = HR

        amendment = client.post(
            f"/api/documents/{document_id}/versions",
            data={
                "base_version_id": original_version_id,
                "amendment_type": "partial",
            },
            files={
                "file": (
                    "returns-amendment.txt",
                    (
                        "1. Return period\n"
                        "Customers may return items within 14 days."
                    ).encode(),
                    "text/plain",
                )
            },
        )
        assert amendment.status_code == 201, amendment.text
        amendment = amendment.json()
        amendment_version_id = amendment["version_id"]
        _approve_extraction(client, amendment_version_id, {})
        comparison = client.get(
            f"/api/documents/{document_id}/versions/{amendment_version_id}/comparison"
        )
        assert comparison.status_code == 200, comparison.text
        changes = {
            change["section_id"]: change for change in comparison.json()["changes"]
        }
        assert changes["1"]["change_type"] == "modified"
        assert changes["2"]["change_type"] == "unchanged"
        approved_amendment = client.post(
            f"/api/documents/{document_id}/versions/{amendment_version_id}/review",
            json={
                "decision": "approve",
                "revision": comparison.json()["revision"],
                "section_decisions": [
                    {"section_id": "1", "decision": "accepted"}
                ],
            },
        )
        assert approved_amendment.status_code == 200, approved_amendment.text
        assert approved_amendment.json()["business_status"] == "EFFECTIVE"

        active_chunks, warnings = provider.get_evidence(
            HR, document_id, amendment_version_id
        )
        assert warnings == []
        by_section = {chunk.section_id: chunk for chunk in active_chunks}
        assert "14 days" in by_section["1"].text
        assert "30 days" not in "\n".join(chunk.text for chunk in active_chunks)
        assert "receipt" in by_section["2"].text.lower()
        assert by_section["1"].source_references[0].source_version_id == amendment_version_id
        assert by_section["2"].source_references[0].source_version_id == original_version_id
        assert by_section["1"].page is None

        current["value"] = USER
        verified = client.post(
            "/api/verify",
            json={
                "question": "What is the return period?",
                "draft_answer": "The return period is 14 days.",
            },
        )
        assert verified.status_code == 200, verified.text
        citation = verified.json()["verification"]["claims"][0]["citations"][0]
        assert citation["page"] is None
        assert citation["source_references"][0]["source_version_id"] == amendment_version_id
        assert "14 days" in citation["excerpt"]
        saved = db.get_claim_results(connection, verified.json()["run_id"])[0]
        assert saved["citations"][0]["source_references"][0]["source_version_id"] == amendment_version_id

        current["value"] = HR
        rejected_amendment = client.post(
            f"/api/documents/{document_id}/versions",
            data={
                "base_version_id": amendment_version_id,
                "amendment_type": "partial",
            },
            files={
                "file": (
                    "rejected-amendment.txt",
                    (
                        "1. Return period\n"
                        "Customers may return items within 7 days."
                    ).encode(),
                    "text/plain",
                )
            },
        )
        assert rejected_amendment.status_code == 201, rejected_amendment.text
        rejected_amendment = rejected_amendment.json()
        _approve_extraction(client, rejected_amendment["version_id"], {})
        pending = client.get(
            f"/api/documents/{document_id}/versions/{rejected_amendment['version_id']}"
        ).json()
        rejected = client.post(
            f"/api/documents/{document_id}/versions/{rejected_amendment['version_id']}/review",
            json={
                "decision": "reject",
                "revision": pending["revision"],
                "notes": "Synthetic reviewer rejected this amendment.",
            },
        )
        assert rejected.status_code == 200
        assert rejected.json()["business_status"] == "REJECTED"
        still_active, warnings = provider.get_evidence(
            HR, document_id, amendment_version_id
        )
        assert warnings == []
        assert "14 days" in "\n".join(chunk.text for chunk in still_active)
        assert "7 days" not in "\n".join(chunk.text for chunk in still_active)
