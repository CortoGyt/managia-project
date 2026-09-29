from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_serializer


class ImportPreviewData(BaseModel):
    """
    données temporaires mises en cache dans Redis lors de l'importation CSV

    Mis en cache pendant 1 heure avec la clé : `import:{import_id}`
    Contient tout ce qui est nécessaire pour créer une session/groupe/utilisateurs
    """
    model_config = ConfigDict()

    @field_serializer('start_time', 'timestamp')
    def serialize_datetime(self, value: datetime) -> str:
        """Sérialise les champs datetime au format ISO pour JSON."""
        return value.isoformat() if value else None

    # Session metadata
    session_name: str = Field(..., description="Nom de la session")
    group_name: str = Field(..., description="Nom du groupe à créer")
    formateur_name: str = Field(..., description="Email du formateur")
    start_time: datetime = Field(..., description="Heure de début de la session")
    organization_id: str = Field(..., description="ID de l'organisation")

    # resultat de l'analyse CSV
    rows: list[dict] = Field(default_factory=list, description="Lignes CSV analysées")
    errors: list[str] = Field(default_factory=list, description="Erreurs d'analyse")
    valid_count: int = Field(default=0, description="Nombre de lignes valides")
    invalid_count: int = Field(default=0, description="Nombre de lignes invalides")

    # Metadata
    timestamp: datetime = Field(default_factory=datetime.utcnow)

    def to_redis_json(self) -> str:
        """Sérialise en JSON pour le stockage dans Redis"""
        return self.model_dump_json()

    @classmethod
    def from_redis_json(cls, json_str: str) -> "ImportPreviewData":
        """Désérialise à partir du JSON de Redis"""
        return cls.model_validate_json(json_str)
