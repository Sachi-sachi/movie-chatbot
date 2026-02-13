from pydantic import BaseModel
from typing import List, Optional, Literal, Dict, Any


class ChatMessage(BaseModel):
    role: Literal["user", "assistant", "system"]
    content: str


class ChatRequest(BaseModel):
    message: str
    history: Optional[List[ChatMessage]] = []


class ChatResponse(BaseModel):
    answer: str
    sources: List[Dict[str, Any]] = []
