"""Integration tests for the HR/admin review API."""

from fastapi.testclient import TestClient

from app.api.dependencies import require_review_account
from app.database import db
from app.main import app
from app.schemas.auth import RegisteredUser


def test_reviewer_lists_inspects_and_resolves_case(tmp_path):
    database = tmp_path / "reviews.sqlite3"
    connection = db.connect(database)
    db.init_db(connection)
    run_id = db.start_run(
        connection,
        mode="multi_agent",
        user_role="user",
        question="What is the return policy?",
        draft_answer="Returns are accepted within 14 days.",
    )
    db.finish_run(connection, run_id, action="human_review", risk_level="medium")
    review_id = db.create_human_review(connection, run_id)
    connection.close()

    def test_database():
        conn = db.connect(database)
        try:
            yield conn
        finally:
            conn.close()

    app.dependency_overrides[db.get_db] = test_database
    app.dependency_overrides[require_review_account] = lambda: RegisteredUser(
        id=7, email="reviewer@hr.com", role="hr"
    )
    try:
        with TestClient(app) as client:
            queue = client.get("/api/reviews?status=pending")
            assert queue.status_code == 200
            assert queue.json()[0]["review_id"] == review_id

            stats = client.get("/api/reviews/stats")
            assert stats.status_code == 200
            assert stats.json() == {
                "pending": 1,
                "resolved": 0,
                "high_risk_pending": 0,
                "medium_risk_pending": 1,
            }

            case = client.get(f"/api/reviews/{review_id}")
            assert case.status_code == 200
            assert case.json()["review"]["run_id"] == run_id

            resolved = client.post(
                f"/api/reviews/{review_id}/resolve",
                json={"decision": "correct", "corrected_answer": "Returns are accepted within 30 days.", "notes": "Aligned to current evidence."},
            )
            assert resolved.status_code == 200

            resolved_stats = client.get("/api/reviews/stats")
            assert resolved_stats.json()["resolved"] == 1

        conn = db.connect(database)
        run = db.get_run(conn, run_id)
        assert run["action"] == "correct"
        assert run["final_answer"] == "Returns are accepted within 30 days."
        assert db.list_reviews(conn, "pending") == []
        assert db.get_audit_trail(conn, run_id)[-1]["event"] == "review_resolved"
        conn.close()
    finally:
        app.dependency_overrides.pop(db.get_db, None)
        app.dependency_overrides.pop(require_review_account, None)
