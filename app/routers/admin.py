from typing import List
from fastapi import APIRouter, Depends, Query, Body
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.dependencies import get_current_admin
from app.schemas.user import UserOut
from app.schemas.admin import AdminStatsOut, AuditLogOut, PaginatedResponse
from app.services.admin import AdminService
from app.models.user import User

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/stats", response_model=AdminStatsOut)
def admin_stats(admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    return AdminService(db).get_stats()


@router.get("/users", response_model=PaginatedResponse)
def list_users(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    svc = AdminService(db)
    users = svc.get_users(skip, limit)
    total = svc.user_repo.count()
    return PaginatedResponse(
        items=[UserOut.model_validate(u).model_dump() for u in users],
        total=total, page=skip // limit + 1, limit=limit,
    )


@router.patch("/users/{user_id}/status", response_model=UserOut)
def update_user_status(
    user_id: int,
    status: str = Body(..., embed=True),
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    svc = AdminService(db)
    user = svc.set_user_status(user_id, status)
    svc.log_action(admin.id, f"set_status:{status}", "user", user_id)
    return user


@router.get("/logs", response_model=PaginatedResponse)
def list_logs(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    svc = AdminService(db)
    logs = svc.get_logs(skip, limit)
    total = svc.count_logs()
    result = []
    for log in logs:
        d = AuditLogOut.model_validate(log).model_dump()
        if log.user:
            d["username"] = log.user.username
        result.append(d)
    return PaginatedResponse(items=result, total=total, page=skip // limit + 1, limit=limit)


@router.get("/transactions", response_model=PaginatedResponse)
def admin_transactions(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    from app.models.transaction import Transaction
    from app.schemas.transaction import TransactionOut
    q = db.query(Transaction).order_by(Transaction.created_at.desc())
    total = q.count()
    items = q.offset(skip).limit(limit).all()
    return PaginatedResponse(
        items=[TransactionOut.model_validate(t).model_dump() for t in items],
        total=total, page=skip // limit + 1, limit=limit,
    )


@router.get("/receipts", response_model=PaginatedResponse)
def admin_receipts(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    from app.repositories.receipt import ReceiptRepository
    from app.schemas.receipt import ReceiptOut
    repo = ReceiptRepository(db)
    items = repo.get_all(skip, limit)
    total = repo.count_all()
    return PaginatedResponse(
        items=[ReceiptOut.model_validate(r).model_dump() for r in items],
        total=total, page=skip // limit + 1, limit=limit,
    )
