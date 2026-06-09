from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime


class UsageStats(BaseModel):
    id: str = Field(..., description="MongoDB document ID")
    type: str = Field(..., description="Type of AI request: 'text', 'image', or 'video'")
    modelused: str = Field(..., description="Identifier of the model used")
    prompt: str = Field(..., description="The user's prompt text")
    tokens_in: int = Field(0, description="Number of input tokens consumed")
    tokens_out: int = Field(0, description="Number of output tokens generated")
    total_tokens: int = Field(0, description="Total tokens consumed")
    cost: float = Field(..., description="Cost of the request in USD")
    created_at: datetime = Field(..., description="Timestamp of the request")


class UserGlobalUsage(BaseModel):
    total_cost: float = Field(..., description="Total cost across all requests in USD")
    total_requests: int = Field(..., description="Total number of AI requests made")
    details: List[UsageStats] = Field(..., description="Per-request breakdown")
