from typing import Optional
from datetime import datetime, timezone
from pydantic import BaseModel, ConfigDict, Field, field_validator
from bson import ObjectId

class PromptBase(BaseModel):
    """Validation de base pour les entrées utilisateur."""
    user_prompt: str

    @field_validator('user_prompt')
    @classmethod
    def text_must_not_be_empty(cls, v):
        if not v.strip():
            raise ValueError('Le texte du prompt ne peut pas être vide.')
        return v

class PromptDisplay(PromptBase):
    """Modèle de sortie pour le Dashboard (synchro avec Image/Video)."""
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
    """Modèle pour les mises à jour partielles."""
    user_prompt: Optional[str] = None
    generated_response: Optional[str] = None

class PromptRequest(BaseModel):
    """Passer un JSON au lieu d'un Form() (à l'avenir.)"""
    model_config = ConfigDict(protected_namespaces=())
    user_prompt: str
    model_id: str
    page: str

class ComparisonResponse(BaseModel):
    """Réponse d'un modèle dans une comparaison."""
    model_id: str
    generated_response: str
    cost: float = 0.0
    tokens_out: int = 0

    model_config = ConfigDict(protected_namespaces=())

class ComparisonDisplay(BaseModel):
    """Modèle de sortie pour une comparaison de deux modèles."""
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