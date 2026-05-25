from typing import List
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.repositories.user import UserRepository
from app.repositories.transaction import TransactionRepository
from app.repositories.receipt import ReceiptRepository
from app.repositories.group import GroupRepository
from app.models.audit_log import AuditLog
from app.models.transaction import Transaction
from app.schemas.admin import AdminStatsOut, AuditLogOut
from app.schemas.user import UserOut


class AdminService:
    def __init__(self, db: Session):
        self.db = db
        self.user_repo = UserRepository(db)
        self.tx_repo = TransactionRepository(db)
        self.receipt_repo = ReceiptRepository(db)
        self.group_repo = GroupRepository(db)

    def get_stats(self) -> AdminStatsOut:
        top_cats = self.tx_repo.get_top_categories_all(5)
        most_active = (
            self.db.query(Transaction.user_id, func.count(Transaction.id).label("cnt"))
            .group_by(Transaction.user_id)
            .order_by(func.count(Transaction.id).desc())
            .limit(5)
            .all()
        )
        most_active_users = []
        for row in most_active:
            u = self.user_repo.get_by_id(row.user_id)
            if u:
                most_active_users.append({"user": UserOut.model_validate(u).model_dump(), "transaction_count": row.cnt})

        return AdminStatsOut(
            total_users=self.user_repo.count(),
            active_users=self.user_repo.count_active(),
            total_transactions=self.tx_repo.count_all(),
            total_groups=self.group_repo.count(),
            total_receipts=self.receipt_repo.count_all(),
            top_categories=top_cats,
            most_active_users=most_active_users,
        )

    def get_users(self, skip: int = 0, limit: int = 50):
        return self.user_repo.get_all(skip, limit)

    def set_user_status(self, user_id: int, status: str):
        from fastapi import HTTPException
        user = self.user_repo.get_by_id(user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        return self.user_repo.set_status(user, status)

    def log_action(self, user_id, action: str, entity_type: str = None, entity_id: int = None, metadata: dict = None):
        log = AuditLog(
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            metadata=metadata,
        )
        self.db.add(log)
        self.db.commit()

    def get_logs(self, skip: int = 0, limit: int = 50) -> List[AuditLog]:
        return (
            self.db.query(AuditLog)
            .order_by(AuditLog.created_at.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )

    def count_logs(self) -> int:
        return self.db.query(AuditLog).count()
