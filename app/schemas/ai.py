from pydantic import BaseModel
from typing import List, Optional


class CategorizeRequest(BaseModel):
    description: str


class CategorizeResponse(BaseModel):
    category: str
    confidence: float


class InsightOut(BaseModel):
    message: str
    type: str  # info | warning | success


class ForecastOut(BaseModel):
    category: str
    predicted_amount: float
    trend: str  # up | down | stable


class ChatMessage(BaseModel):
    role: str  # user | assistant
    content: str


class ChatRequest(BaseModel):
    messages: List[ChatMessage]
    language: Optional[str] = "en"


class ChatResponse(BaseModel):
    reply: str
