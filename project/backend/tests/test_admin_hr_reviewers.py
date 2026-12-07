"""Admin-only HR reviewer capability management regression tests."""

from fastapi.testclient import TestClient

from app.database import db
from app.main import app


PASSWORD = "Demo1234"


def _signup(client: TestClient, email: str, signup_code: str | None = None) -> None:
    payload = {"email": email, "password": PASSWORD}
    if signup_code:
        payload["signup_code"] = signup_code
    response = client.post("/api/auth/signup", json=payload)
    assert response.status_code == 201, response.text


def _login(client: TestClient, email: str) -> tuple[dict[str, str], dict]:
    response = client.post(
        "/api/auth/login", json={"email": email, "password": PASSWORD}
    )
    assert response.status_code == 200, response.text
    body = response.json()
    return {"Authorization": f"Bearer {body['access_token']}"}, body["user"]


def test_admin_can_grant_and_revoke_hr_reviewer_capability(monkeypatch, tmp_path):
    database = tmp_path / "admin-reviewers.sqlite3"
    monkeypatch.setenv("AEGIS_DB_PATH", str(database))
    monkeypatch.setenv("AEGIS_ADMIN_SIGNUP_CODE", "admin-code")
    monkeypatch.setenv("AEGIS_HR_SIGNUP_CODE", "hr-code")

    with TestClient(app) as client:
        _signup(client, "owner@admin.com", "admin-code")
        _signup(client, "reviewer@hr.com", "hr-code")
        _signup(client, "employee@example.com")
        admin_headers, _ = _login(client, "owner@admin.com")
        hr_headers, hr_account = _login(client, "reviewer@hr.com")
        employee_headers, _ = _login(client, "employee@example.com")

        assert client.get(
            "/api/admin/hr-reviewers", headers=employee_headers
        ).status_code == 403

        accounts = client.get(
            "/api/admin/hr-reviewers", headers=admin_headers
        )
        assert accounts.status_code == 200, accounts.text
        assert accounts.json() == [{
            "id": hr_account["id"],
            "email": "reviewer@hr.com",
            "role": "hr",
            "reviewer_active": False,
            "assigned_by": None,
            "assigned_at": None,
        }]

        granted = client.patch(
            f"/api/admin/hr-reviewers/{hr_account['id']}",
            headers=admin_headers,
            json={"active": True},
        )
        assert granted.status_code == 200, granted.text
        assert granted.json()["role"] == "hr_reviewer"
        assert granted.json()["reviewer_active"] is True
        assert granted.json()["assigned_by"] == "owner@admin.com"

        # The capability change invalidates any session carrying the old role.
        assert client.get("/api/auth/me", headers=hr_headers).status_code == 401
        reviewer_headers, reviewer = _login(client, "reviewer@hr.com")
        assert reviewer["role"] == "hr_reviewer"

        revoked = client.patch(
            f"/api/admin/hr-reviewers/{hr_account['id']}",
            headers=admin_headers,
            json={"active": False},
        )
        assert revoked.status_code == 200, revoked.text
        assert revoked.json()["role"] == "hr"
        assert revoked.json()["reviewer_active"] is False
        assert client.get("/api/auth/me", headers=reviewer_headers).status_code == 401
        _, restored = _login(client, "reviewer@hr.com")
        assert restored["role"] == "hr"

    connection = db.connect(database)
    try:
        events = connection.execute(
            "SELECT event FROM account_security_events WHERE user_id = ? ORDER BY event_id",
            (hr_account["id"],),
        ).fetchall()
    finally:
        connection.close()
    assert [row["event"] for row in events] == [
        "hr_reviewer_granted",
        "hr_reviewer_revoked",
    ]


def test_admin_reviewer_assignment_rejects_non_hr_target(monkeypatch, tmp_path):
    monkeypatch.setenv("AEGIS_DB_PATH", str(tmp_path / "non-hr.sqlite3"))
    monkeypatch.setenv("AEGIS_ADMIN_SIGNUP_CODE", "admin-code")

    with TestClient(app) as client:
        _signup(client, "owner@admin.com", "admin-code")
        _signup(client, "employee@example.com")
        admin_headers, _ = _login(client, "owner@admin.com")
        _, employee = _login(client, "employee@example.com")

        response = client.patch(
            f"/api/admin/hr-reviewers/{employee['id']}",
            headers=admin_headers,
            json={"active": True},
        )
    assert response.status_code == 422
    assert response.json()["detail"] == "Only an HR account can receive HR reviewer capability"
