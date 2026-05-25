from datetime import datetime, date
from typing import Optional, List
from pydantic import BaseModel
from app.schemas.user import UserOut


class GroupCreate(BaseModel):
    name: str
    description: Optional[str] = None


class GroupUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None


# Virtual Members
class VirtualMemberCreate(BaseModel):
    name: str


class VirtualMemberOut(BaseModel):
    id: int
    group_id: int
    name: str
    created_at: datetime
    model_config = {"from_attributes": True}


# Expense Items (item-level checklist)
class ExpenseItemCreate(BaseModel):
    name: str
    qty: float = 1
    unit_price: float
    total_price: float
    participants: List[int] = []
    virtual_participants: List[int] = []


class ExpenseItemOut(BaseModel):
    name: str
    qty: float
    unit_price: float
    total_price: float
    participants: List[int] = []
    virtual_participants: List[int] = []


# Group Expenses
class GroupExpenseUpdate(BaseModel):
    description: Optional[str] = None
    amount: Optional[float] = None
    expense_date: Optional[date] = None
    payer_id: Optional[int] = None
    participants: Optional[List[int]] = None


class GroupExpenseCreate(BaseModel):
    description: str
    amount: float
    expense_date: date
    payer_id: int
    participants: List[int]
    virtual_participants: List[int] = []
    items: Optional[List[ExpenseItemCreate]] = None


class GroupExpenseOut(BaseModel):
    id: int
    group_id: int
    payer_id: int
    description: str
    amount: float
    expense_date: date
    created_at: datetime
    participants: List[int] = []
    virtual_participants: List[int] = []
    items: Optional[List[ExpenseItemOut]] = None
    model_config = {"from_attributes": True}


# Group Members & Group
class GroupMemberOut(BaseModel):
    id: int
    group_id: int
    user_id: int
    joined_at: datetime
    user: Optional[UserOut] = None
    model_config = {"from_attributes": True}


class GroupOut(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    created_by: int
    created_at: datetime
    members: List[GroupMemberOut] = []
    virtual_members: List[VirtualMemberOut] = []
    model_config = {"from_attributes": True}


class SettlementOut(BaseModel):
    from_user_id: int
    from_user_name: str
    to_user_id: int
    to_user_name: str
    amount: float
    is_virtual: bool = False