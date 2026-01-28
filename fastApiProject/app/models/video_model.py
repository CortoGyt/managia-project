from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class VideoModelConfig(BaseModel):
    id: str
    resolution: Optional[str] = None
    duration_sec: Optional[int] = None


class VideoProviderConfig(BaseModel):
    name: str
    type: str
    provider: str
    model: VideoModelConfig


class VideoRequest(BaseModel):
    prompt: str = Field(..., example="A futuristic city skyline at sunset")


class VideoResponse(BaseModel):
    id: str
    prompt: str
    video_url: str
    created_at: datetime
    generation_model: VideoProviderConfig
