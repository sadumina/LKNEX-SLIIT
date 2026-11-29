"""Explicit role-boundary and cross-user isolation regression tests."""

import pytest
from fastapi.testclient import TestClient

from app.database import db
from app.main import app


def _signup_and_login(client: TestClient, email: str, code: str | None = None) -> tuple[dict, dict]:
    credentials = {"email": email, "password": "Demo1234"}
    signup_payload = {**credentials, **({"signup_code": code} if code else {})}
    signup = client.post("/api/auth/signup", json=signup_payload)
    assert signup.status_code == 201
    login = client.post("/api/auth/login", json=credentials)
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}, login.json()["user"]


@pytest.mark.parametrize(
    ("email", "code_env", "audit_status", "review_status"),
    [
        ("employee@example.com", None, 403, 403),
        ("reviewer@hr.com", "AEGIS_HR_SIGNUP_CODE", 403, 200),
        ("operator@systemengineer.com", "AEGIS_SYSTEMS_ENGINEER_SIGNUP_CODE", 200, 403),
        ("owner@admin.com", "AEGIS_ADMIN_SIGNUP_CODE", 200, 200),
    ],
)
def test_role_endpoint_access_matrix(monkeypatch, tmp_path, email, code_env, audit_status, review_status):
    monkeypatch.setenv("AEGIS_DB_PATH", str(tmp_path / "role-matrix.sqlite3"))
    signup_code = None
    if code_env:
        signup_code = f"code-for-{code_env.lower()}"
        monkeypatch.setenv(code_env, signup_code)

    with TestClient(app) as client:
        headers, _ = _signup_and_login(client, email, signup_code)
        assert client.get("/api/audit/runs", headers=headers).status_code == audit_status
        assert client.get("/api/reviews", headers=headers).status_code == review_status


def test_employee_cannot_read_another_employees_run(monkeypatch, tmp_path):
    database = tmp_path / "cross-user.sqlite3"
    monkeypatch.setenv("AEGIS_DB_PATH", str(database))

    with TestClient(app) as client:
        first_headers, first_user = _signup_and_login(client, "first@example.com")
        second_headers, _ = _signup_and_login(client, "second@example.com")

        connection = db.connect(database)
        try:
            run_id = db.start_run(
                connection,
                mode="multi_agent",
                user_role="user",
                question="What is my private record?",
                user_id=first_user["id"],
            )
        finally:
            connection.close()

        assert client.get(f"/api/runs/{run_id}/status", headers=first_headers).status_code == 200
        assert client.get(f"/api/runs/{run_id}/status", headers=second_headers).status_code == 404


def test_invalid_bearer_token_is_rejected(monkeypatch, tmp_path):
    monkeypatch.setenv("AEGIS_DB_PATH", str(tmp_path / "invalid-token.sqlite3"))
    with TestClient(app) as client:
        response = client.get(
            "/api/runs",
            headers={"Authorization": "Bearer invalid-session-token"},
        )
    assert response.status_code == 401
