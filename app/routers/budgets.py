from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.schemas.budget import BudgetCreate, BudgetOut
from app.services.budget import BudgetService
from app.models.user import User

router = APIRouter(prefix="/api/budgets", tags=["budgets"])


@router.get("", response_model=List[BudgetOut])
def list_budgets(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return BudgetService(db).get_all(current_user.id)


@router.post("", response_model=BudgetOut, status_code=201)
def upsert_budget(data: BudgetCreate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return BudgetService(db).create_or_update(current_user.id, data.category, data.monthly_limit)


@router.delete("/{budget_id}", status_code=204)
def delete_budget(budget_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    BudgetService(db).delete(budget_id, current_user.id)
