from typing import List
from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.repositories.budget import BudgetRepository
from app.models.budget import Budget


class BudgetService:
    def __init__(self, db: Session):
        self.repo = BudgetRepository(db)

    def get_all(self, user_id: int) -> List[Budget]:
        return self.repo.get_by_user(user_id)

    def create_or_update(self, user_id: int, category: str, monthly_limit: float) -> Budget:
        existing = self.repo.get_by_category(user_id, category)
        if existing:
            return self.repo.update(existing, monthly_limit)
        return self.repo.create(user_id, category, monthly_limit)

    def delete(self, budget_id: int, user_id: int) -> None:
        budget = self.repo.get_by_id(budget_id, user_id)
        if not budget:
            raise HTTPException(status_code=404, detail="Budget not found")
        self.repo.delete(budget)
