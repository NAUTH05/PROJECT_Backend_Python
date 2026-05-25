from typing import Optional, List
from sqlalchemy.orm import Session, joinedload
from app.models.receipt import Receipt, ReceiptItem


class ReceiptRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, receipt_id: int) -> Optional[Receipt]:
        return (
            self.db.query(Receipt)
            .filter(Receipt.id == receipt_id)
            .options(joinedload(Receipt.items))
            .first()
        )

    def get_by_user(self, user_id: int, skip: int = 0, limit: int = 20) -> List[Receipt]:
        return (
            self.db.query(Receipt)
            .filter(Receipt.user_id == user_id)
            .options(joinedload(Receipt.items))
            .order_by(Receipt.created_at.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )

    def count_all(self) -> int:
        return self.db.query(Receipt).count()

    def get_all(self, skip: int = 0, limit: int = 100) -> List[Receipt]:
        return self.db.query(Receipt).order_by(Receipt.created_at.desc()).offset(skip).limit(limit).all()

    def create(self, user_id: int, **kwargs) -> Receipt:
        receipt = Receipt(user_id=user_id, **kwargs)
        self.db.add(receipt)
        self.db.commit()
        self.db.refresh(receipt)
        return receipt

    def add_item(self, receipt_id: int, **kwargs) -> ReceiptItem:
        item = ReceiptItem(receipt_id=receipt_id, **kwargs)
        self.db.add(item)
        self.db.commit()
        self.db.refresh(item)
        return item
