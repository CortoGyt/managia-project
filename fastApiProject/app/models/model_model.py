
from pydantic import BaseModel, ConfigDict, Field


class ModelConfigCreate(BaseModel):
    """Modèle pour enregistrer la configuration d'un fournisseur de modèle d'IA."""
    model_config = ConfigDict(protected_namespaces=())
    name: str = Field(..., description="Nom affiché du modèle")
    provider: str = Field(..., description="Nom du fournisseur (par ex. 'openai', 'anthropic')")
    model_id: str = Field(..., description="Identifiant du modèle utilisé dans les appels API")
    model_path: str = Field(..., description="Chemin interne ou slug pour le modèle")
    endpoint: str = Field(..., description="URL de l'endpoint API pour le fournisseur")
    type: str = Field(..., description="Type de modèle : 'text', 'image', ou 'video'")
    is_active: bool = Field(True, description="Indique si ce modèle est actuellement activé")
    options: dict | None = Field(default_factory=dict, description="Options supplémentaires spécifiques au fournisseur")
