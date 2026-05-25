from datetime import datetime, date
from typing import Optional
from pydantic import BaseModel


class TransactionCreate(BaseModel):
    type: str
    amount: float
    category: str
    description: str
    transaction_date: date


class TransactionUpdate(BaseModel):
    type: Optional[str] = None
    amount: Optional[float] = None
    category: Optional[str] = None
    description: Optional[str] = None
    transaction_date: Optional[date] = None


class TransactionOut(BaseModel):
    id: int
    user_id: int
    type: str
    amount: float
    category: str
    description: str
    transaction_date: date
    receipt_id: Optional[int] = None
    created_at: datetime

    model_config = {"from_attributes": True}
