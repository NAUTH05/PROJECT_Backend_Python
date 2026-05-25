from datetime import datetime
from typing import Optional, List, Any
from pydantic import BaseModel
from app.schemas.user import UserOut


class AdminStatsOut(BaseModel):
    total_users: int
    active_users: int
    total_transactions: int
    total_groups: int
    total_receipts: int
    top_categories: List[dict] = []
    most_active_users: List[dict] = []


class AuditLogOut(BaseModel):
    id: int
    user_id: Optional[int] = None
    username: Optional[str] = None
    action: str
    entity_type: Optional[str] = None
    entity_id: Optional[int] = None
    metadata: Optional[Any] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class PaginatedResponse(BaseModel):
    items: List[Any]
    total: int
    page: int
    limit: int
