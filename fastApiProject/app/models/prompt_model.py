from typing import Optional
from datetime import datetime, timezone
from pydantic import BaseModel, ConfigDict, Field, field_validator
from bson import ObjectId

class PromptBase(BaseModel):
    """Base validation for user prompt input."""
    user_prompt: str

    @field_validator('user_prompt')
    @classmethod
    def text_must_not_be_empty(cls, v):
        if not v.strip():
            raise ValueError('Le texte du prompt ne peut pas être vide.')
        return v


class PromptDisplay(PromptBase):
    """Output model for the dashboard (consistent with Image/Video responses)."""
    id: str = Field(alias="_id", serialization_alias="id")
    user_email: str
    user_prompt: str
    generated_response: str
    modelused: str
    page: str
    type: str = "text"
    image_name: Optional[str] = None
    cost: float = 0.0
    tokens_in: int = 0
    tokens_out: int = 0
    total_tokens: int = 0
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @field_validator('id', mode='before')
    @classmethod
    def validate_id(cls, v):
        if isinstance(v, ObjectId):
            return str(v)
        return v

    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True,
    )

class PromptUpdate(BaseModel):
    """Model for partial prompt updates."""
    model_config = ConfigDict(extra='forbid')

    user_prompt: Optional[str] = None
    generated_response: Optional[str] = None
    # NOTE: Immutable fields (not on this model): id, user_email, modelused, page, type, image_name, cost, tokens_*, created_at


class PromptRequest(BaseModel):
    """Request body for submitting a prompt via JSON."""
    model_config = ConfigDict(protected_namespaces=())
    user_prompt: str
    model_id: str
    page: str


class ComparisonResponse(BaseModel):
    """Single model response within a comparison."""
    model_id: str
    generated_response: str
    cost: float = 0.0
    tokens_out: int = 0

    model_config = ConfigDict(protected_namespaces=())


class ComparisonDisplay(BaseModel):
    """Output model for a two-model prompt comparison."""
    id: str = Field(alias="_id", serialization_alias="id")
    comparison_id: str
    user_email: str
    user_prompt: str
    responses: list[ComparisonResponse]
    page: str
    type: str = "comparison"
    image_name: Optional[str] = None
    tokens_in: int = 0
    total_cost: float = 0.0
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @field_validator('id', mode='before')
    @classmethod
    def validate_id(cls, v):
        if isinstance(v, ObjectId):
            return str(v)
        return v

    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True,
    )
