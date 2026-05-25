from typing import List
from fastapi import APIRouter, Depends, UploadFile, File, Query
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.schemas.receipt import ReceiptOut
from app.schemas.transaction import TransactionOut
from app.services.receipt import ReceiptService
from app.models.user import User

router = APIRouter(prefix="/api/receipts", tags=["receipts"])


@router.post("/upload", response_model=ReceiptOut, status_code=201)
async def upload_receipt(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return await ReceiptService(db).upload_and_process(current_user.id, file)


@router.get("", response_model=List[ReceiptOut])
def list_receipts(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ReceiptService(db).get_list(current_user.id, skip, limit)


@router.get("/{receipt_id}", response_model=ReceiptOut)
def get_receipt(receipt_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ReceiptService(db).get_one(receipt_id, current_user.id)


@router.post("/{receipt_id}/convert-to-expenses", response_model=List[TransactionOut])
def convert_to_expenses(receipt_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ReceiptService(db).convert_to_expenses(receipt_id, current_user.id)
