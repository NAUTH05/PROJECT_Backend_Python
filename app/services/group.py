import json
from typing import List, Dict, Optional
from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.repositories.group import GroupRepository
from app.repositories.user import UserRepository
from app.models.group import Group, GroupExpense, VirtualMember
from app.schemas.group import SettlementOut, VirtualMemberOut


class GroupService:
    def __init__(self, db: Session):
        self.repo = GroupRepository(db)
        self.user_repo = UserRepository(db)

    def get_user_groups(self, user_id: int) -> List[Group]:
        return self.repo.get_user_groups(user_id)

    def get_group(self, group_id: int, user_id: int) -> Group:
        group = self.repo.get_by_id(group_id)
        if not group:
            raise HTTPException(status_code=404, detail="Group not found")
        if not self.repo.is_member(group_id, user_id):
            raise HTTPException(status_code=403, detail="Not a group member")
        return group

    def create_group(self, name: str, description, user_id: int) -> Group:
        return self.repo.create(name, description, user_id)

    def update_group(self, group_id: int, name: Optional[str], description: Optional[str], user_id: int) -> Group:
        group = self.repo.get_by_id(group_id)
        if not group:
            raise HTTPException(status_code=404, detail="Group not found")
        if group.created_by != user_id:
            raise HTTPException(status_code=403, detail="Only group creator can edit")
        return self.repo.update(group_id, name, description)

    def delete_group(self, group_id: int, user_id: int) -> None:
        group = self.repo.get_by_id(group_id)
        if not group:
            raise HTTPException(status_code=404, detail="Group not found")
        if group.created_by != user_id:
            raise HTTPException(status_code=403, detail="Only group creator can delete")
        self.repo.delete(group_id)

    def add_member(self, group_id: int, user_id: int, requester_id: int):
        group = self.repo.get_by_id(group_id)
        if not group:
            raise HTTPException(status_code=404, detail="Group not found")
        if group.created_by != requester_id:
            raise HTTPException(status_code=403, detail="Only group creator can add members")
        if not self.user_repo.get_by_id(user_id):
            raise HTTPException(status_code=404, detail="User not found")
        if self.repo.is_member(group_id, user_id):
            raise HTTPException(status_code=400, detail="User is already a member")
        return self.repo.add_member(group_id, user_id)

    def remove_member(self, group_id: int, user_id: int, requester_id: int) -> None:
        group = self.repo.get_by_id(group_id)
        if not group:
            raise HTTPException(status_code=404, detail="Group not found")
        if group.created_by != requester_id:
            raise HTTPException(status_code=403, detail="Only group creator can remove members")
        if user_id == requester_id:
            raise HTTPException(status_code=400, detail="Creator cannot remove themselves")
        if not self.repo.is_member(group_id, user_id):
            raise HTTPException(status_code=404, detail="User is not a member")
        self.repo.remove_member(group_id, user_id)

    # Virtual members
    def add_virtual_member(self, group_id: int, name: str, requester_id: int) -> VirtualMember:
        if not self.repo.is_member(group_id, requester_id):
            raise HTTPException(status_code=403, detail="Not a group member")
        return self.repo.add_virtual_member(group_id, name)

    def delete_virtual_member(self, group_id: int, vm_id: int, requester_id: int) -> None:
        if not self.repo.is_member(group_id, requester_id):
            raise HTTPException(status_code=403, detail="Not a group member")
        self.repo.delete_virtual_member(vm_id)

    def add_expense(
        self, group_id: int, user_id: int,
        description: str, amount: float, expense_date, payer_id: int,
        participants: List[int],
        virtual_participants: Optional[List[int]] = None,
        items: Optional[list] = None,
    ) -> GroupExpense:
        if not self.repo.is_member(group_id, user_id):
            raise HTTPException(status_code=403, detail="Not a group member")
        for uid in participants:
            if not self.repo.is_member(group_id, uid):
                raise HTTPException(status_code=400, detail=f"User {uid} is not a group member")
        return self.repo.create_expense(
            group_id, payer_id, description, amount, expense_date,
            participants, virtual_participants, items,
        )

    def update_expense(self, group_id: int, expense_id: int, user_id: int, data) -> GroupExpense:
        if not self.repo.is_member(group_id, user_id):
            raise HTTPException(status_code=403, detail="Not a group member")
        expense = self.repo.get_expense_by_id(expense_id)
        if not expense or expense.group_id != group_id:
            raise HTTPException(status_code=404, detail="Expense not found")
        if data.participants is not None:
            for uid in data.participants:
                if not self.repo.is_member(group_id, uid):
                    raise HTTPException(status_code=400, detail=f"User {uid} is not a group member")
        return self.repo.update_expense(expense_id, data)

    def delete_expense(self, group_id: int, expense_id: int, user_id: int) -> None:
        if not self.repo.is_member(group_id, user_id):
            raise HTTPException(status_code=403, detail="Not a group member")
        expense = self.repo.get_expense_by_id(expense_id)
        if not expense or expense.group_id != group_id:
            raise HTTPException(status_code=404, detail="Expense not found")
        self.repo.delete_expense(expense_id)

    def _get_user_name(self, user_id: int) -> str:
        u = self.user_repo.get_by_id(user_id)
        return u.full_name if u else str(user_id)

    def calculate_settlements(self, group_id: int, user_id: int) -> List[SettlementOut]:
        self.get_group(group_id, user_id)
        expenses = self.repo.get_expenses(group_id)

        balances: Dict[int, float] = {}
        virtual_debts: Dict[tuple, float] = {}

        for expense in expenses:
            real_participants = [p.user_id for p in expense.participants]
            virtual_ids = json.loads(expense.virtual_participants_json) if expense.virtual_participants_json else []
            items = json.loads(expense.items_json) if expense.items_json else []

            if items:
                user_shares: Dict[int, float] = {}
                for item in items:
                    total = float(item.get("total_price", 0))
                    item_real = item.get("participants", [])
                    item_virt = item.get("virtual_participants", [])
                    all_count = len(item_real) + len(item_virt)
                    if all_count == 0:
                        continue
                    share = total / all_count
                    for uid in item_real:
                        user_shares[uid] = user_shares.get(uid, 0) + share
                    for vm_id in item_virt:
                        key = (vm_id, expense.payer_id)
                        virtual_debts[key] = virtual_debts.get(key, 0) + share
                for uid, amt in user_shares.items():
                    balances[uid] = balances.get(uid, 0) - amt
                balances[expense.payer_id] = balances.get(expense.payer_id, 0) + sum(user_shares.values())
            else:
                total_count = len(real_participants) + len(virtual_ids)
                if total_count == 0:
                    continue
                share = float(expense.amount) / total_count
                for uid in real_participants:
                    balances[uid] = balances.get(uid, 0) - share
                balances[expense.payer_id] = balances.get(expense.payer_id, 0) + float(expense.amount)
                for vm_id in virtual_ids:
                    key = (vm_id, expense.payer_id)
                    virtual_debts[key] = virtual_debts.get(key, 0) + share

        creditors = sorted([(uid, bal) for uid, bal in balances.items() if bal > 0.01], key=lambda x: -x[1])
        debtors = sorted([(uid, -bal) for uid, bal in balances.items() if bal < -0.01], key=lambda x: -x[1])

        settlements = []
        i, j = 0, 0
        while i < len(creditors) and j < len(debtors):
            cred_id, cred_amt = creditors[i]
            debt_id, debt_amt = debtors[j]
            pay = min(cred_amt, debt_amt)
            settlements.append(SettlementOut(
                from_user_id=debt_id,
                from_user_name=self._get_user_name(debt_id),
                to_user_id=cred_id,
                to_user_name=self._get_user_name(cred_id),
                amount=round(pay, 2),
            ))
            creditors[i] = (cred_id, cred_amt - pay)
            debtors[j] = (debt_id, debt_amt - pay)
            if creditors[i][1] < 0.01:
                i += 1
            if debtors[j][1] < 0.01:
                j += 1

        for (vm_id, payer_id), amount in virtual_debts.items():
            if amount < 0.01:
                continue
            vm = self.repo.get_virtual_member_by_id(vm_id)
            vm_name = vm.name if vm else f"Thành viên ảo #{vm_id}"
            settlements.append(SettlementOut(
                from_user_id=vm_id,
                from_user_name=vm_name,
                to_user_id=payer_id,
                to_user_name=self._get_user_name(payer_id),
                amount=round(amount, 2),
                is_virtual=True,
            ))

        return settlements