from datetime import datetime, date
from typing import Optional, List
from pydantic import BaseModel


class ReceiptItemOut(BaseModel):
    id: int
    receipt_id: int
    item_name: str
    quantity: float
    unit_price: float
    total_price: float
    category: Optional[str] = None

    model_config = {"from_attributes": True}


class ReceiptOut(BaseModel):
    id: int
    user_id: int
    merchant_name: Optional[str] = None
    receipt_date: Optional[date] = None
    image_path: Optional[str] = None
    subtotal: float
    tax: float
    service_fee: float
    discount: float
    total_amount: float
    created_at: datetime
    items: List[ReceiptItemOut] = []

    model_config = {"from_attributes": True}
