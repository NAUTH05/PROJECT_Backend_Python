from datetime import date
from typing import Optional, List, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import and_, func
from app.models.transaction import Transaction


class TransactionRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, tx_id: int, user_id: int) -> Optional[Transaction]:
        return self.db.query(Transaction).filter(
            Transaction.id == tx_id, Transaction.user_id == user_id
        ).first()

    def get_all(
        self,
        user_id: int,
        skip: int = 0,
        limit: int = 20,
        category: Optional[str] = None,
        tx_type: Optional[str] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> Tuple[List[Transaction], int]:
        q = self.db.query(Transaction).filter(Transaction.user_id == user_id)
        if category:
            q = q.filter(Transaction.category == category)
        if tx_type:
            q = q.filter(Transaction.type == tx_type)
        if start_date:
            q = q.filter(Transaction.transaction_date >= start_date)
        if end_date:
            q = q.filter(Transaction.transaction_date <= end_date)
        total = q.count()
        items = q.order_by(Transaction.transaction_date.desc()).offset(skip).limit(limit).all()
        return items, total

    def count_all(self) -> int:
        return self.db.query(Transaction).count()

    def get_monthly_summary(self, user_id: int, year: int, month: int) -> dict:
        q = self.db.query(
            Transaction.type,
            func.sum(Transaction.amount).label("total"),
        ).filter(
            Transaction.user_id == user_id,
            func.year(Transaction.transaction_date) == year,
            func.month(Transaction.transaction_date) == month,
        ).group_by(Transaction.type)
        result = {row.type: float(row.total) for row in q}
        return {"income": result.get("income", 0), "expense": result.get("expense", 0)}

    def get_category_totals(self, user_id: int, start_date: date, end_date: date) -> List[dict]:
        q = self.db.query(
            Transaction.category,
            func.sum(Transaction.amount).label("total"),
        ).filter(
            Transaction.user_id == user_id,
            Transaction.type == "expense",
            Transaction.transaction_date.between(start_date, end_date),
        ).group_by(Transaction.category).all()
        return [{"category": r.category, "total": float(r.total)} for r in q]

    def get_last_6_months(self, user_id: int) -> List[dict]:
        q = self.db.query(
            func.year(Transaction.transaction_date).label("year"),
            func.month(Transaction.transaction_date).label("month"),
            Transaction.type,
            func.sum(Transaction.amount).label("total"),
        ).filter(Transaction.user_id == user_id).group_by(
            func.year(Transaction.transaction_date),
            func.month(Transaction.transaction_date),
            Transaction.type,
        ).order_by(
            func.year(Transaction.transaction_date),
            func.month(Transaction.transaction_date),
        ).all()
        return [{"year": r.year, "month": r.month, "type": r.type, "total": float(r.total)} for r in q]

    def get_top_categories_all(self, limit: int = 5) -> List[dict]:
        q = self.db.query(
            Transaction.category,
            func.sum(Transaction.amount).label("total"),
        ).filter(Transaction.type == "expense").group_by(Transaction.category).order_by(
            func.sum(Transaction.amount).desc()
        ).limit(limit).all()
        return [{"category": r.category, "total": float(r.total)} for r in q]

    def create(self, user_id: int, **kwargs) -> Transaction:
        tx = Transaction(user_id=user_id, **kwargs)
        self.db.add(tx)
        self.db.commit()
        self.db.refresh(tx)
        return tx

    def update(self, tx: Transaction, **kwargs) -> Transaction:
        for k, v in kwargs.items():
            if v is not None:
                setattr(tx, k, v)
        self.db.commit()
        self.db.refresh(tx)
        return tx

    def delete(self, tx: Transaction) -> None:
        self.db.delete(tx)
        self.db.commit()
