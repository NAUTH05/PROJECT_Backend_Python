from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.schemas.transaction import TransactionCreate, TransactionUpdate, TransactionOut
from app.schemas.admin import PaginatedResponse
from app.services.transaction import TransactionService
from app.models.user import User

router = APIRouter(prefix="/api/transactions", tags=["transactions"])


@router.get("", response_model=PaginatedResponse)
def list_transactions(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    category: Optional[str] = None,
    type: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    svc = TransactionService(db)
    items, total = svc.get_list(current_user.id, skip, limit, category, type, start_date, end_date)
    page = skip // limit + 1 if limit else 1
    return PaginatedResponse(
        items=[TransactionOut.model_validate(t).model_dump() for t in items],
        total=total, page=page, limit=limit,
    )


@router.post("", response_model=TransactionOut, status_code=201)
def create_transaction(
    data: TransactionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    svc = TransactionService(db)
    return svc.create(current_user.id, **data.model_dump())


@router.put("/{tx_id}", response_model=TransactionOut)
def update_transaction(
    tx_id: int,
    data: TransactionUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    svc = TransactionService(db)
    return svc.update(tx_id, current_user.id, **data.model_dump(exclude_none=True))


@router.delete("/{tx_id}", status_code=204)
def delete_transaction(
    tx_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    TransactionService(db).delete(tx_id, current_user.id)


@router.get("/summary/monthly")
def monthly_summary(
    year: int = Query(...),
    month: int = Query(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return TransactionService(db).get_summary(current_user.id, year, month)


@router.get("/summary/chart")
def chart_data(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return TransactionService(db).get_chart_data(current_user.id)


@router.get("/summary/categories")
def category_totals(
    start_date: date = Query(...),
    end_date: date = Query(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return TransactionService(db).get_category_totals(current_user.id, start_date, end_date)
