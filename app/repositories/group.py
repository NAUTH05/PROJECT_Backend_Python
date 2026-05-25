import json
from typing import Optional, List
from sqlalchemy.orm import Session, joinedload
from app.models.group import Group, GroupMember, GroupExpense, ExpenseParticipant, VirtualMember


class GroupRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_user_groups(self, user_id: int) -> List[Group]:
        return (
            self.db.query(Group)
            .join(GroupMember, GroupMember.group_id == Group.id)
            .filter(GroupMember.user_id == user_id)
            .options(
                joinedload(Group.members).joinedload(GroupMember.user),
                joinedload(Group.virtual_members),
            )
            .all()
        )

    def get_by_id(self, group_id: int) -> Optional[Group]:
        return (
            self.db.query(Group)
            .filter(Group.id == group_id)
            .options(
                joinedload(Group.members).joinedload(GroupMember.user),
                joinedload(Group.expenses).joinedload(GroupExpense.participants),
                joinedload(Group.virtual_members),
            )
            .first()
        )

    def count(self) -> int:
        return self.db.query(Group).count()

    def get_all(self, skip: int = 0, limit: int = 100) -> List[Group]:
        return self.db.query(Group).offset(skip).limit(limit).all()

    def create(self, name: str, description: Optional[str], created_by: int) -> Group:
        group = Group(name=name, description=description, created_by=created_by)
        self.db.add(group)
        self.db.flush()
        member = GroupMember(group_id=group.id, user_id=created_by)
        self.db.add(member)
        self.db.commit()
        self.db.refresh(group)
        return group

    def update(self, group_id: int, name: Optional[str], description: Optional[str]) -> Group:
        group = self.db.query(Group).filter(Group.id == group_id).first()
        if name is not None:
            group.name = name
        if description is not None:
            group.description = description
        self.db.commit()
        self.db.refresh(group)
        return group

    def delete(self, group_id: int) -> None:
        group = self.db.query(Group).filter(Group.id == group_id).first()
        if group:
            self.db.delete(group)
            self.db.commit()

    def is_member(self, group_id: int, user_id: int) -> bool:
        return self.db.query(GroupMember).filter(
            GroupMember.group_id == group_id, GroupMember.user_id == user_id
        ).first() is not None

    def add_member(self, group_id: int, user_id: int) -> GroupMember:
        m = GroupMember(group_id=group_id, user_id=user_id)
        self.db.add(m)
        self.db.commit()
        self.db.refresh(m)
        return m

    def remove_member(self, group_id: int, user_id: int) -> None:
        m = self.db.query(GroupMember).filter(
            GroupMember.group_id == group_id, GroupMember.user_id == user_id
        ).first()
        if m:
            self.db.delete(m)
            self.db.commit()

    # Virtual members
    def get_virtual_members(self, group_id: int) -> List[VirtualMember]:
        return self.db.query(VirtualMember).filter(VirtualMember.group_id == group_id).all()

    def add_virtual_member(self, group_id: int, name: str) -> VirtualMember:
        vm = VirtualMember(group_id=group_id, name=name)
        self.db.add(vm)
        self.db.commit()
        self.db.refresh(vm)
        return vm

    def delete_virtual_member(self, vm_id: int) -> None:
        vm = self.db.query(VirtualMember).filter(VirtualMember.id == vm_id).first()
        if vm:
            self.db.delete(vm)
            self.db.commit()

    def get_virtual_member_by_id(self, vm_id: int) -> Optional[VirtualMember]:
        return self.db.query(VirtualMember).filter(VirtualMember.id == vm_id).first()

    # Expenses
    def create_expense(
        self, group_id: int, payer_id: int, description: str,
        amount: float, expense_date, participants: List[int],
        virtual_participants: Optional[List[int]] = None,
        items: Optional[list] = None,
    ) -> GroupExpense:
        expense = GroupExpense(
            group_id=group_id, payer_id=payer_id,
            description=description, amount=amount, expense_date=expense_date,
            items_json=json.dumps(items, ensure_ascii=False) if items else None,
            virtual_participants_json=json.dumps(virtual_participants) if virtual_participants else None,
        )
        self.db.add(expense)
        self.db.flush()
        for uid in participants:
            self.db.add(ExpenseParticipant(expense_id=expense.id, user_id=uid))
        self.db.commit()
        self.db.refresh(expense)
        return expense

    def get_expenses(self, group_id: int) -> List[GroupExpense]:
        return (
            self.db.query(GroupExpense)
            .filter(GroupExpense.group_id == group_id)
            .options(joinedload(GroupExpense.participants))
            .all()
        )

    def get_expense_by_id(self, expense_id: int) -> Optional[GroupExpense]:
        return (
            self.db.query(GroupExpense)
            .filter(GroupExpense.id == expense_id)
            .options(joinedload(GroupExpense.participants))
            .first()
        )

    def update_expense(self, expense_id: int, data) -> GroupExpense:
        expense = self.db.query(GroupExpense).filter(GroupExpense.id == expense_id).first()
        if data.description is not None:
            expense.description = data.description
        if data.amount is not None:
            expense.amount = data.amount
        if data.expense_date is not None:
            expense.expense_date = data.expense_date
        if data.payer_id is not None:
            expense.payer_id = data.payer_id
        if data.participants is not None:
            self.db.query(ExpenseParticipant).filter(ExpenseParticipant.expense_id == expense_id).delete()
            for uid in data.participants:
                self.db.add(ExpenseParticipant(expense_id=expense_id, user_id=uid))
        self.db.commit()
        self.db.refresh(expense)
        return expense

    def delete_expense(self, expense_id: int) -> None:
        expense = self.db.query(GroupExpense).filter(GroupExpense.id == expense_id).first()
        if expense:
            self.db.delete(expense)
            self.db.commit()