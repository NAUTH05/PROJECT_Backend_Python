from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.schemas.ai import CategorizeRequest, CategorizeResponse, InsightOut, ForecastOut, ChatRequest, ChatResponse
from app.services.ai import AIService
from app.models.user import User

router = APIRouter(prefix="/api/ai", tags=["ai"])


@router.post("/categorize", response_model=CategorizeResponse)
def categorize(data: CategorizeRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return AIService(db).categorize(data.description)


@router.get("/insights", response_model=List[InsightOut])
def insights(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return AIService(db).get_insights(current_user.id)


@router.get("/forecast", response_model=List[ForecastOut])
def forecast(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return AIService(db).get_forecast(current_user.id)


@router.post("/chat", response_model=ChatResponse)
def chat(data: ChatRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    msgs = [{"role": m.role, "content": m.content} for m in data.messages]
    reply = AIService(db).chat(current_user.id, msgs, data.language or "en")
    return ChatResponse(reply=reply)
