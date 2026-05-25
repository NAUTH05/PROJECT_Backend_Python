import json
from fastapi import APIRouter, Depends, Body
from sqlalchemy.orm import Session
from typing import List
from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.schemas.group import (
    GroupCreate, GroupUpdate, GroupOut,
    GroupExpenseCreate, GroupExpenseUpdate, GroupExpenseOut,
    VirtualMemberCreate, VirtualMemberOut,
    SettlementOut, ExpenseItemOut,
)
from app.services.group import GroupService
from app.repositories.group import GroupRepository
from app.models.user import User

router = APIRouter(prefix="/api/groups", tags=["groups"])


def _serialize_expense(e) -> GroupExpenseOut:
    items = None
    if e.items_json:
        try:
            raw = json.loads(e.items_json)
            items = [ExpenseItemOut(**i) for i in raw]
        except Exception:
            items = None
    virtual_ids = []
    if e.virtual_participants_json:
        try:
            virtual_ids = json.loads(e.virtual_participants_json)
        except Exception:
            pass
    return GroupExpenseOut(
        id=e.id,
        group_id=e.group_id,
        payer_id=e.payer_id,
        description=e.description,
        amount=float(e.amount),
        expense_date=e.expense_date,
        created_at=e.created_at,
        participants=[p.user_id for p in e.participants],
        virtual_participants=virtual_ids,
        items=items,
    )


# ── Groups ─────────────────────────────────────────────────────────────────────

@router.get("", response_model=List[GroupOut])
def list_groups(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return GroupService(db).get_user_groups(current_user.id)


@router.post("", response_model=GroupOut, status_code=201)
def create_group(data: GroupCreate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return GroupService(db).create_group(data.name, data.description, current_user.id)


@router.get("/{group_id}", response_model=GroupOut)
def get_group(group_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return GroupService(db).get_group(group_id, current_user.id)


@router.put("/{group_id}", response_model=GroupOut)
def update_group(group_id: int, data: GroupUpdate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return GroupService(db).update_group(group_id, data.name, data.description, current_user.id)


@router.delete("/{group_id}", status_code=204)
def delete_group(group_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    GroupService(db).delete_group(group_id, current_user.id)


# ── Members ────────────────────────────────────────────────────────────────────

@router.post("/{group_id}/members", status_code=201)
def add_member(
    group_id: int,
    user_id: int = Body(..., embed=True),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return GroupService(db).add_member(group_id, user_id, current_user.id)


@router.delete("/{group_id}/members/{user_id}", status_code=204)
def remove_member(
    group_id: int,
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    GroupService(db).remove_member(group_id, user_id, current_user.id)


# ── Virtual Members ────────────────────────────────────────────────────────────

@router.get("/{group_id}/virtual-members", response_model=List[VirtualMemberOut])
def list_virtual_members(group_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    svc = GroupService(db)
    svc.get_group(group_id, current_user.id)
    return GroupRepository(db).get_virtual_members(group_id)


@router.post("/{group_id}/virtual-members", response_model=VirtualMemberOut, status_code=201)
def add_virtual_member(
    group_id: int,
    data: VirtualMemberCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return GroupService(db).add_virtual_member(group_id, data.name, current_user.id)


@router.delete("/{group_id}/virtual-members/{vm_id}", status_code=204)
def delete_virtual_member(
    group_id: int,
    vm_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    GroupService(db).delete_virtual_member(group_id, vm_id, current_user.id)


# ── Expenses ───────────────────────────────────────────────────────────────────

@router.post("/{group_id}/expenses", response_model=GroupExpenseOut, status_code=201)
def add_expense(
    group_id: int,
    data: GroupExpenseCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items_raw = [i.model_dump() for i in data.items] if data.items else None
    expense = GroupService(db).add_expense(
        group_id, current_user.id,
        data.description, data.amount, data.expense_date,
        data.payer_id, data.participants,
        virtual_participants=data.virtual_participants,
        items=items_raw,
    )
    return _serialize_expense(expense)


@router.get("/{group_id}/expenses", response_model=List[GroupExpenseOut])
def list_expenses(group_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    svc = GroupService(db)
    svc.get_group(group_id, current_user.id)
    expenses = GroupRepository(db).get_expenses(group_id)
    return [_serialize_expense(e) for e in expenses]


@router.put("/{group_id}/expenses/{expense_id}", response_model=GroupExpenseOut)
def update_expense(
    group_id: int,
    expense_id: int,
    data: GroupExpenseUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    expense = GroupService(db).update_expense(group_id, expense_id, current_user.id, data)
    return _serialize_expense(expense)


@router.delete("/{group_id}/expenses/{expense_id}", status_code=204)
def delete_expense(
    group_id: int,
    expense_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    GroupService(db).delete_expense(group_id, expense_id, current_user.id)


@router.get("/{group_id}/settlements", response_model=List[SettlementOut])
def get_settlements(group_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return GroupService(db).calculate_settlements(group_id, current_user.id)