from pydantic import BaseModel
from typing import Optional


class BudgetCreate(BaseModel):
    category: str
    monthly_limit: float


class BudgetUpdate(BaseModel):
    monthly_limit: Optional[float] = None


class BudgetOut(BaseModel):
    id: int
    user_id: int
    category: str
    monthly_limit: float

    model_config = {"from_attributes": True}
