"""Administrative account capability controls."""

import sqlite3

from fastapi import APIRouter, Depends, HTTPException

from app.api.dependencies import require_admin_account
from app.database import db
from app.schemas.auth import (
    HrReviewerAccount,
    HrReviewerAssignmentRequest,
    RegisteredUser,
)

router = APIRouter(prefix="/api/admin", tags=["Administration"])


@router.get("/hr-reviewers", response_model=list[HrReviewerAccount])
def list_hr_reviewers(
    _account: RegisteredUser = Depends(require_admin_account),
    connection: sqlite3.Connection = Depends(db.get_db),
) -> list[HrReviewerAccount]:
    return [HrReviewerAccount(**row) for row in db.list_hr_reviewer_accounts(connection)]


@router.patch("/hr-reviewers/{user_id}", response_model=HrReviewerAccount)
def update_hr_reviewer(
    user_id: int,
    request: HrReviewerAssignmentRequest,
    account: RegisteredUser = Depends(require_admin_account),
    connection: sqlite3.Connection = Depends(db.get_db),
) -> HrReviewerAccount:
    try:
        updated = db.set_hr_reviewer_assignment_for_user(
            connection,
            user_id=user_id,
            actor=account.email,
            actor_user_id=account.id,
            active=request.active,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from None
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return HrReviewerAccount(**updated)
