"""Authenticated question-to-verified-answer endpoints for the dashboard."""

import sqlite3

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status

from app.api.dependencies import require_account
from app.database import db
from app.schemas.api import ChatAcceptedResponse, ChatRequest
from app.schemas.auth import RegisteredUser
from app.document_vault.adapters import ManagedEvidenceProvider
from app.services.draft_chatbot import generate_draft
from app.services.verification_service import VerificationService

router = APIRouter(prefix="/api", tags=["Chat"])


def _run_chat(
    run_id: str,
    user_id: int,
    role: str,
    question: str,
    account: RegisteredUser | None = None,
    managed_evidence_provider: ManagedEvidenceProvider | None = None,
) -> None:
    connection = db.connect()
    try:
        db.init_db(connection)
        db.update_run_stage(connection, run_id, "draft_generation", 15)
        draft = generate_draft(question, role)
        db.update_run_draft(connection, run_id, draft)
        db.update_run_stage(connection, run_id, "claim_extraction", 25)
        VerificationService(
            connection,
            managed_evidence_provider=managed_evidence_provider,
        ).verify_complete(
            question=question,
            draft_answer=draft,
            user_role=role,
            run_id=run_id,
            user_id=user_id,
            account=account,
        )
    except Exception as error:
        db.fail_run(connection, run_id, f"{type(error).__name__}: {str(error)[:400]}")
    finally:
        connection.close()


@router.post("/chat", response_model=ChatAcceptedResponse, status_code=status.HTTP_202_ACCEPTED)
def submit_chat(
    request: ChatRequest,
    background_tasks: BackgroundTasks,
    account: RegisteredUser = Depends(require_account),
    connection: sqlite3.Connection = Depends(db.get_db),
):
    run_id = db.start_run(
        connection,
        mode="multi_agent",
        user_role=account.role,
        question=request.question,
        user_id=account.id,
    )
    db.log_event(connection, run_id, "gateway", "request_authenticated", {"user_id": account.id})
    background_tasks.add_task(
        _run_chat,
        run_id,
        account.id,
        account.role,
        request.question,
        account,
        ManagedEvidenceProvider(),
    )
    return ChatAcceptedResponse(run_id=run_id)


@router.get("/runs")
def my_runs(
    limit: int = Query(default=20, ge=1, le=100),
    account: RegisteredUser = Depends(require_account),
    connection: sqlite3.Connection = Depends(db.get_db),
):
    if account.role in ("systems_engineer", "admin"):
        return db.list_runs(connection, limit=limit)
    return db.list_user_runs(connection, account.id, limit=limit)


@router.get("/runs/{run_id}/status")
def run_status(
    run_id: str,
    account: RegisteredUser = Depends(require_account),
    connection: sqlite3.Connection = Depends(db.get_db),
):
    run = db.get_run(connection, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    if account.role not in ("systems_engineer", "hr", "admin") and run.get("user_id") != account.id:
        raise HTTPException(status_code=404, detail="Run not found")
    return {
        "run": run,
        "claims": db.get_claim_results(connection, run_id),
        "events": db.get_audit_trail(connection, run_id),
    }
