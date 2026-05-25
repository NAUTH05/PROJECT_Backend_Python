from typing import Optional, List
from sqlalchemy.orm import Session
from app.models.user import User
from app.core.security import hash_password


class UserRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, user_id: int) -> Optional[User]:
        return self.db.query(User).filter(User.id == user_id).first()

    def get_by_email(self, email: str) -> Optional[User]:
        return self.db.query(User).filter(User.email == email).first()

    def get_by_username(self, username: str) -> Optional[User]:
        return self.db.query(User).filter(User.username == username).first()

    def get_all(self, skip: int = 0, limit: int = 100) -> List[User]:
        return self.db.query(User).offset(skip).limit(limit).all()

    def count(self) -> int:
        return self.db.query(User).count()

    def count_active(self) -> int:
        return self.db.query(User).filter(User.status == "active").count()

    def create(self, username: str, email: str, password: str, full_name: str, role: str = "user") -> User:
        user = User(
            username=username,
            email=email,
            password_hash=hash_password(password),
            full_name=full_name,
            role=role,
        )
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return user

    def update(self, user: User, **kwargs) -> User:
        for k, v in kwargs.items():
            if v is not None:
                setattr(user, k, v)
        self.db.commit()
        self.db.refresh(user)
        return user

    def set_status(self, user: User, status: str) -> User:
        user.status = status
        self.db.commit()
        self.db.refresh(user)
        return user

    def search(self, query: str, limit: int = 10) -> List[User]:
        q = f"%{query}%"
        return (
            self.db.query(User)
            .filter(
                (User.email.ilike(q)) | (User.username.ilike(q)) | (User.full_name.ilike(q))
            )
            .filter(User.status == "active")
            .limit(limit)
            .all()
        )
