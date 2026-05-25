from datetime import date
from typing import Optional, Tuple, List
from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.repositories.transaction import TransactionRepository
from app.models.transaction import Transaction


class TransactionService:
    def __init__(self, db: Session):
        self.repo = TransactionRepository(db)

    def get_list(
        self, user_id: int, skip: int, limit: int,
        category: Optional[str], tx_type: Optional[str],
        start_date: Optional[date], end_date: Optional[date],
    ) -> Tuple[List[Transaction], int]:
        return self.repo.get_all(user_id, skip, limit, category, tx_type, start_date, end_date)

    def get_one(self, tx_id: int, user_id: int) -> Transaction:
        tx = self.repo.get_by_id(tx_id, user_id)
        if not tx:
            raise HTTPException(status_code=404, detail="Transaction not found")
        return tx

    def create(self, user_id: int, **kwargs) -> Transaction:
        return self.repo.create(user_id, **kwargs)

    def update(self, tx_id: int, user_id: int, **kwargs) -> Transaction:
        tx = self.get_one(tx_id, user_id)
        return self.repo.update(tx, **kwargs)

    def delete(self, tx_id: int, user_id: int) -> None:
        tx = self.get_one(tx_id, user_id)
        self.repo.delete(tx)

    def get_summary(self, user_id: int, year: int, month: int) -> dict:
        return self.repo.get_monthly_summary(user_id, year, month)

    def get_category_totals(self, user_id: int, start_date: date, end_date: date) -> List[dict]:
        return self.repo.get_category_totals(user_id, start_date, end_date)

    def get_chart_data(self, user_id: int) -> List[dict]:
        return self.repo.get_last_6_months(user_id)
