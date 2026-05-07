from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class ModelConfigCreate(BaseModel):
    """Model for registering an AI model provider configuration."""
    model_config = ConfigDict(protected_namespaces=())
    name: str = Field(..., description="Display name of the model")
    provider: str = Field(..., description="Provider name (e.g. 'openai', 'anthropic')")
    model_id: str = Field(..., description="Model identifier used in API calls")
    model_path: str = Field(..., description="Internal path or slug for the model")
    endpoint: str = Field(..., description="API endpoint URL for the provider")
    type: str = Field(..., description="Type of model: 'text', 'image', or 'video'")
    is_active: bool = Field(True, description="Whether this model is currently enabled")
    options: Optional[dict] = Field(default_factory=dict, description="Additional provider-specific options")
