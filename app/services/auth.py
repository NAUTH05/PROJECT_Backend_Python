from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from app.repositories.user import UserRepository
from app.core.security import verify_password, create_access_token
from app.models.user import User


class AuthService:
    def __init__(self, db: Session):
        self.repo = UserRepository(db)

    def register(self, username: str, email: str, password: str, full_name: str) -> User:
        if self.repo.get_by_email(email):
            raise HTTPException(status_code=400, detail="Email already registered")
        if self.repo.get_by_username(username):
            raise HTTPException(status_code=400, detail="Username already taken")
        return self.repo.create(username, email, password, full_name)

    def login(self, email: str, password: str) -> str:
        user = self.repo.get_by_email(email)
        if not user or not verify_password(password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password",
            )
        if user.status == "suspended":
            raise HTTPException(status_code=403, detail="Account suspended")
        return create_access_token({"sub": str(user.id)})
