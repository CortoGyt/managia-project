from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime

class UsageStats(BaseModel):
    id: str
    type: str  # "text", "image", ou "video"
    modelused: str
    prompt: str
    tokens_in: int = 0
    tokens_out: int = 0
    total_tokens: int = 0
    cost: float
    created_at: datetime

class UserGlobalUsage(BaseModel):
    total_cost: float
    total_requests: int
    details: List[UsageStats]