"""HR/admin human-review queue and resolution endpoints."""

import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.dependencies import require_review_account
from app.database import db
from app.schemas.api import ReviewResolutionRequest
from app.schemas.auth import RegisteredUser

router = APIRouter(prefix="/api/reviews", tags=["Human review"])


@router.get("")
def list_review_queue(
    review_status: str | None = Query(default=None, alias="status", pattern="^(pending|resolved)$"),
    account: RegisteredUser = Depends(require_review_account),
    connection: sqlite3.Connection = Depends(db.get_db),
):
    return db.list_reviews(connection, review_status)


@router.get("/stats")
def get_review_statistics(
    account: RegisteredUser = Depends(require_review_account),
    connection: sqlite3.Connection = Depends(db.get_db),
):
    return db.review_counts(connection)


@router.get("/{review_id}")
def get_review_case(
    review_id: int,
    account: RegisteredUser = Depends(require_review_account),
    connection: sqlite3.Connection = Depends(db.get_db),
):
    review = db.get_review(connection, review_id)
    if review is None:
        raise HTTPException(status_code=404, detail="Review not found")
    return {
        "review": review,
        "claims": db.get_claim_results(connection, review["run_id"]),
        "events": db.get_audit_trail(connection, review["run_id"]),
    }


@router.post("/{review_id}/resolve", status_code=status.HTTP_200_OK)
def resolve_review_case(
    review_id: int,
    request: ReviewResolutionRequest,
    account: RegisteredUser = Depends(require_review_account),
    connection: sqlite3.Connection = Depends(db.get_db),
):
    try:
        db.resolve_human_review(
            connection,
            review_id,
            reviewer=account.email,
            decision=request.decision,
            notes=request.notes,
            corrected_answer=request.corrected_answer,
        )
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return {"review_id": review_id, "status": "resolved", "decision": request.decision}
