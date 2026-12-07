import base64

from fastapi.testclient import TestClient

from app.database import db
from app.knowledge_base.embeddings import HashingEmbedder
from app.knowledge_base.vector_store import VectorStore
from app.main import app
from app.services import document_governance


def _signup(client: TestClient, email: str, signup_code: str | None = None) -> None:
    payload = {"email": email, "password": "Demo1234"}
    if signup_code:
        payload["signup_code"] = signup_code
    assert client.post("/api/auth/signup", json=payload).status_code == 201


def _login(client: TestClient, email: str) -> dict[str, str]:
    login = client.post("/api/auth/login", json={"email": email, "password": "Demo1234"})
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def _account(client: TestClient, email: str, signup_code: str | None = None) -> dict[str, str]:
    _signup(client, email, signup_code)
    return _login(client, email)


def test_hr_upload_review_and_activation_are_persisted(monkeypatch, tmp_path):
    database = tmp_path / "documents.sqlite3"
    monkeypatch.setenv("AEGIS_DB_PATH", str(database))
    monkeypatch.setenv("AEGIS_HR_SIGNUP_CODE", "hr-secret")
    monkeypatch.setattr("app.api.routes.documents.index_approved_version", lambda version, title: 3)

    with TestClient(app) as client:
        uploader = _account(client, "uploader@hr.com", "hr-secret")
        _signup(client, "reviewer@hr.com", "hr-secret")
        connection = db.connect(database)
        try:
            assignment = db.set_hr_reviewer_assignment(connection, email="reviewer@hr.com", actor="test-admin")
            assert assignment["role"] == "hr_reviewer"
        finally:
            connection.close()
        reviewer = _login(client, "reviewer@hr.com")
        employee = _account(client, "employee@example.com")

        assert client.get("/api/documents", headers=employee).status_code == 403
        assert client.get("/api/documents", headers=uploader).json() == []
        assert client.get("/api/documents/reviews", headers=uploader).status_code == 403

        content = b"1 Annual leave\n\nEmployees receive twenty days of annual leave each year."
        uploaded = client.post(
            "/api/documents",
            headers=uploader,
            json={
                "filename": "leave-policy.txt",
                "contentBase64": base64.b64encode(content).decode("ascii"),
                "title": "Leave Policy",
                "type": "Policy",
                "uploadKind": "original",
                "effectiveDate": "2027-01-01",
                "access": "All employees",
            },
        )
        assert uploaded.status_code == 201, uploaded.text
        body = uploaded.json()
        document_id = body["document"]["id"]
        version_id = body["versionId"]
        assert body["persisted"] is True

        assert client.get(f"/api/documents/{document_id}/comparison", headers=uploader).status_code == 403
        comparison = client.get(f"/api/documents/{document_id}/comparison", headers=reviewer)
        assert comparison.status_code == 200
        assert comparison.json()["uploadedBy"] == "uploader@hr.com"
        assert comparison.json()["assignedReviewer"] is None
        required = [change for change in comparison.json()["changes"] if change["required"]]
        assert required
        queue = client.get("/api/documents/reviews", headers=reviewer)
        assert queue.status_code == 200
        assert queue.json()[0]["versionId"] == version_id
        assert queue.json()[0]["uploadedBy"] == "uploader@hr.com"

        blocked = client.post(f"/api/documents/versions/{version_id}/approve", headers=reviewer, json={})
        assert blocked.status_code == 409

        claimed = client.post(f"/api/documents/versions/{version_id}/claim", headers=reviewer)
        assert claimed.status_code == 200
        assert claimed.json()["assignedReviewer"] == "reviewer@hr.com"

        for change in required:
            decision = client.post(
                f"/api/documents/changes/{change['id']}/decision",
                headers=reviewer,
                json={"decision": "accepted", "comment": "Checked against the uploaded source."},
            )
            assert decision.status_code == 200

        approved = client.post(
            f"/api/documents/versions/{version_id}/approve",
            headers=reviewer,
            json={"notes": "Approved for the effective knowledge base."},
        )
        assert approved.status_code == 200, approved.text
        assert approved.json()["indexedChunkCount"] == 3

    connection = db.connect(database)
    try:
        version = connection.execute(
            "SELECT status, reviewed_by, indexed_chunk_count FROM governed_document_versions WHERE version_id = ?",
            (version_id,),
        ).fetchone()
        document = connection.execute(
            "SELECT status, current_version_id FROM governed_documents WHERE document_id = ?",
            (document_id,),
        ).fetchone()
        events = connection.execute(
            "SELECT event FROM governed_document_audit_events WHERE document_id = ? ORDER BY event_id",
            (document_id,),
        ).fetchall()
        assert dict(version) == {"status": "effective", "reviewed_by": "reviewer@hr.com", "indexed_chunk_count": 3}
        assert dict(document) == {"status": "active", "current_version_id": version_id}
        assert [row["event"] for row in events][-1] == "version_activated"
    finally:
        connection.close()


def test_reviewer_cannot_claim_own_upload(monkeypatch, tmp_path):
    database = tmp_path / "documents.sqlite3"
    monkeypatch.setenv("AEGIS_DB_PATH", str(database))
    monkeypatch.setenv("AEGIS_HR_SIGNUP_CODE", "hr-secret")

    with TestClient(app) as client:
        _signup(client, "self-reviewer@hr.com", "hr-secret")
        connection = db.connect(database)
        try:
            db.set_hr_reviewer_assignment(connection, email="self-reviewer@hr.com", actor="test-admin")
        finally:
            connection.close()
        reviewer = _login(client, "self-reviewer@hr.com")
        uploaded = client.post(
            "/api/documents",
            headers=reviewer,
            json={
                "filename": "procedure.txt",
                "contentBase64": base64.b64encode(b"1 Procedure\n\nUse the approved process.").decode("ascii"),
                "title": "HR Procedure",
                "type": "Procedure",
                "uploadKind": "original",
                "effectiveDate": "2027-01-01",
                "access": "HR only",
            },
        )
        assert uploaded.status_code == 201
        claim = client.post(f"/api/documents/versions/{uploaded.json()['versionId']}/claim", headers=reviewer)
        assert claim.status_code == 409
        assert "uploader" in claim.json()["detail"].lower()


def test_approved_version_indexes_into_isolated_chroma_collection(monkeypatch, tmp_path):
    monkeypatch.setattr(document_governance, "GOVERNED_CHROMA_PATH", tmp_path / "chroma")
    monkeypatch.setattr(document_governance, "get_embedder", lambda: HashingEmbedder())
    version = {
        "document_id": "DOC-INDEX-1",
        "version_id": "VER-INDEX-1",
        "version_number": "v1.0",
        "effective_date": "2027-01-01",
        "extracted_text": "1 Leave policy\n\nEmployees receive annual leave.\n\n2 Approval\n\nManagers approve leave requests.",
    }

    indexed = document_governance.index_approved_version(version, "Leave Policy")
    store = VectorStore(tmp_path / "chroma", collection_name=document_governance.GOVERNED_COLLECTION)
    assert indexed == 3
    assert store.count() == 3
