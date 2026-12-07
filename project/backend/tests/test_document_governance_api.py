from fastapi.testclient import TestClient

from app.database import db
from app.knowledge_base.embeddings import HashingEmbedder
from app.knowledge_base.vector_store import VectorStore
from app.main import app
from app.services import document_governance


def _account(client: TestClient, email: str, signup_code: str | None = None) -> dict[str, str]:
    payload = {"email": email, "password": "Demo1234"}
    if signup_code:
        payload["signup_code"] = signup_code
    assert client.post("/api/auth/signup", json=payload).status_code == 201
    login = client.post("/api/auth/login", json={"email": email, "password": "Demo1234"})
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_hr_upload_review_and_activation_are_persisted(monkeypatch, tmp_path):
    database = tmp_path / "documents.sqlite3"
    monkeypatch.setenv("AEGIS_DB_PATH", str(database))
    monkeypatch.setenv("AEGIS_DOCUMENT_STORAGE_DIR", str(tmp_path / "private-documents"))
    monkeypatch.setenv("AEGIS_HR_SIGNUP_CODE", "hr-secret")
    monkeypatch.setenv("AEGIS_ADMIN_SIGNUP_CODE", "admin-secret")

    with TestClient(app) as client:
        hr = _account(client, "reviewer@hr.com", "hr-secret")
        admin = _account(client, "administrator@admin.com", "admin-secret")
        employee = _account(client, "employee@example.com")

        connection = db.connect(database)
        try:
            hr_id = connection.execute(
                "SELECT id FROM users WHERE email = ?", ("reviewer@hr.com",)
            ).fetchone()["id"]
            employee_id = connection.execute(
                "SELECT id FROM users WHERE email = ?", ("employee@example.com",)
            ).fetchone()["id"]
        finally:
            connection.close()

        content = b"1. Annual leave\nEmployees receive twenty days of annual leave each year."
        uploaded = client.post(
            "/api/documents",
            headers=hr,
            data={"title": "Leave Policy"},
            files={"file": ("leave-policy.txt", content, "text/plain")},
        )
        assert uploaded.status_code == 201, uploaded.text
        body = uploaded.json()
        document_id = body["document_id"]
        version_id = body["version_id"]

        grant = client.patch(
            f"/api/documents/{document_id}/reviewers",
            headers=admin,
            json={
                "reviewers": [
                    {
                        "user_id": hr_id,
                        "version_id": version_id,
                        "can_review_extraction": True,
                        "can_approve_business": True,
                    }
                ]
            },
        )
        assert grant.status_code == 200, grant.text
        assert client.get("/api/documents", headers=employee).json()["documents"] == []
        assert client.get(
            f"/api/documents/{document_id}/versions/{version_id}", headers=employee
        ).status_code == 404
        permission = client.patch(
            f"/api/documents/{document_id}/permissions",
            headers=admin,
            json={
                "permissions": [
                    {"principal_type": "user", "user_id": employee_id}
                ]
            },
        )
        assert permission.status_code == 200, permission.text
        assert client.get(
            f"/api/documents/{document_id}/versions/{version_id}", headers=employee
        ).status_code == 404

        comparison = client.get(
            f"/api/documents/{document_id}/versions/{version_id}/comparison",
            headers=hr,
        )
        assert comparison.status_code == 200
        assert comparison.json()["status"] == "INITIAL_VERSION_NO_COMPARISON_REQUIRED"

        version = client.get(
            f"/api/documents/{document_id}/versions/{version_id}", headers=hr
        ).json()
        blocked = client.post(
            f"/api/documents/{document_id}/versions/{version_id}/review",
            headers=hr,
            json={"decision": "approve", "revision": version["revision"]},
        )
        assert blocked.status_code == 409

        extraction = client.get(
            f"/api/document-extractions/{version_id}", headers=hr
        )
        assert extraction.status_code == 200, extraction.text
        for block in extraction.json()["blocks"]:
            if block["review_status"] == "PENDING":
                extraction = client.patch(
                    f"/api/document-extractions/{version_id}/blocks/{block['block_id']}",
                    headers=hr,
                    json={
                        "action": "approve",
                        "revision": extraction.json()["revision"],
                    },
                )
                assert extraction.status_code == 200, extraction.text
        finalized = client.post(
            f"/api/document-extractions/{version_id}/finalize",
            headers=hr,
            json={"revision": extraction.json()["revision"]},
        )
        assert finalized.status_code == 200, finalized.text

        version = client.get(
            f"/api/documents/{document_id}/versions/{version_id}", headers=hr
        ).json()
        approved = client.post(
            f"/api/documents/{document_id}/versions/{version_id}/review",
            headers=hr,
            json={
                "decision": "approve",
                "revision": version["revision"],
                "notes": "Approved after extraction review.",
            },
        )
        assert approved.status_code == 200, approved.text
        assert approved.json()["business_status"] == "EFFECTIVE"

        visible_to_employee = client.get(
            f"/api/documents/{document_id}/versions/{version_id}",
            headers=employee,
        )
        assert visible_to_employee.status_code == 200
        assert visible_to_employee.json()["version_id"] == version_id

    connection = db.connect(database)
    try:
        version = connection.execute(
            """SELECT business_status, uploaded_by
               FROM document_versions WHERE version_id = ?""",
            (version_id,),
        ).fetchone()
        document = connection.execute(
            """SELECT title, owner_user_id FROM documents
               WHERE document_id = ?""",
            (document_id,),
        ).fetchone()
        review = connection.execute(
            """SELECT reviewer_user_id, decision FROM document_reviews
               WHERE version_id = ?""",
            (version_id,),
        ).fetchone()
        sections = connection.execute(
            """SELECT text, source_references FROM document_effective_sections
               WHERE document_id = ? AND version_id = ?""",
            (document_id, version_id),
        ).fetchall()
        events = connection.execute(
            """SELECT event_type FROM document_audit_events
               WHERE document_id = ? ORDER BY event_id""",
            (document_id,),
        ).fetchall()
        assert version["business_status"] == "EFFECTIVE"
        assert version["uploaded_by"] == hr_id
        assert document["title"] == "Leave Policy"
        assert document["owner_user_id"] == hr_id
        assert dict(review) == {"reviewer_user_id": hr_id, "decision": "approve"}
        assert len(sections) == 1
        assert "twenty days" in sections[0]["text"]
        assert sections[0]["source_references"]
        assert [row["event_type"] for row in events][-2:] == [
            "business_approved",
            "version_activated",
        ]
    finally:
        connection.close()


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
