from datetime import date
from typing import List
from fastapi import HTTPException, UploadFile
from sqlalchemy.orm import Session
import os, shutil, uuid
from app.repositories.receipt import ReceiptRepository
from app.repositories.transaction import TransactionRepository
from app.models.receipt import Receipt
from app.utils.ocr import process_receipt_image
from app.core.config import settings


class ReceiptService:
    def __init__(self, db: Session):
        self.repo = ReceiptRepository(db)
        self.tx_repo = TransactionRepository(db)

    def get_list(self, user_id: int, skip: int = 0, limit: int = 20) -> List[Receipt]:
        return self.repo.get_by_user(user_id, skip, limit)

    def get_one(self, receipt_id: int, user_id: int) -> Receipt:
        receipt = self.repo.get_by_id(receipt_id)
        if not receipt or receipt.user_id != user_id:
            raise HTTPException(status_code=404, detail="Receipt not found")
        return receipt

    async def upload_and_process(self, user_id: int, file: UploadFile) -> Receipt:
        os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
        ext = os.path.splitext(file.filename or "")[-1] or ".jpg"
        filename = f"{uuid.uuid4()}{ext}"
        filepath = os.path.join(settings.UPLOAD_DIR, filename)

        with open(filepath, "wb") as f:
            shutil.copyfileobj(file.file, f)

        parsed = process_receipt_image(filepath)

        receipt = self.repo.create(
            user_id=user_id,
            merchant_name=parsed.get("merchant_name"),
            receipt_date=parsed.get("receipt_date") or date.today(),
            image_path=filepath,
            raw_text=parsed.get("raw_text", ""),
            subtotal=parsed.get("subtotal", 0),
            tax=parsed.get("tax", 0),
            service_fee=parsed.get("service_fee", 0),
            discount=parsed.get("discount", 0),
            total_amount=parsed.get("total", 0),
        )

        for item in parsed.get("items", []):
            self.repo.add_item(
                receipt_id=receipt.id,
                item_name=item.get("name", "Unknown"),
                quantity=item.get("quantity", 1),
                unit_price=item.get("unit_price", 0),
                total_price=item.get("total_price", 0),
                category=item.get("category"),
            )

        return self.repo.get_by_id(receipt.id)

    def convert_to_expenses(self, receipt_id: int, user_id: int) -> List:
        receipt = self.get_one(receipt_id, user_id)
        txs = []
        for item in receipt.items:
            tx = self.tx_repo.create(
                user_id=user_id,
                type="expense",
                amount=float(item.total_price),
                category=item.category or "Other",
                description=item.item_name,
                transaction_date=receipt.receipt_date or date.today(),
                receipt_id=receipt.id,
            )
            txs.append(tx)
        return txs
