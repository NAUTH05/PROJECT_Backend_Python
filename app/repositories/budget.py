from typing import Optional, List
from sqlalchemy.orm import Session
from app.models.budget import Budget


class BudgetRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_user(self, user_id: int) -> List[Budget]:
        return self.db.query(Budget).filter(Budget.user_id == user_id).all()

    def get_by_category(self, user_id: int, category: str) -> Optional[Budget]:
        return self.db.query(Budget).filter(
            Budget.user_id == user_id, Budget.category == category
        ).first()

    def get_by_id(self, budget_id: int, user_id: int) -> Optional[Budget]:
        return self.db.query(Budget).filter(
            Budget.id == budget_id, Budget.user_id == user_id
        ).first()

    def create(self, user_id: int, category: str, monthly_limit: float) -> Budget:
        b = Budget(user_id=user_id, category=category, monthly_limit=monthly_limit)
        self.db.add(b)
        self.db.commit()
        self.db.refresh(b)
        return b

    def update(self, budget: Budget, monthly_limit: float) -> Budget:
        budget.monthly_limit = monthly_limit
        self.db.commit()
        self.db.refresh(budget)
        return budget

    def delete(self, budget: Budget) -> None:
        self.db.delete(budget)
        self.db.commit()
