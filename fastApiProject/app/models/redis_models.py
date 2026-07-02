from pydantic import BaseModel, Field, ConfigDict, field_serializer
from typing import List, Optional
from datetime import datetime


class ImportPreviewData(BaseModel):
    """
    ✅ Temporary data cached in Redis during CSV import

    Cached for 1 hour with key: `import:{import_id}`
    Contains everything needed to create session/group/users
    """
    model_config = ConfigDict()

    @field_serializer('start_time', 'timestamp')
    def serialize_datetime(self, value: datetime) -> str:
        """Serialize datetime fields to ISO format for JSON."""
        return value.isoformat() if value else None

    # Session metadata
    session_name: str = Field(..., description="Session name")
    group_name: str = Field(..., description="Group name to create")
    formateur_name: str = Field(..., description="Trainer email")
    start_time: datetime = Field(..., description="Session start time")
    organization_id: str = Field(..., description="Organization ID")

    # CSV parsing results
    rows: List[dict] = Field(default_factory=list, description="Parsed CSV rows")
    errors: List[str] = Field(default_factory=list, description="Parsing errors")
    valid_count: int = Field(default=0, description="Number of valid rows")
    invalid_count: int = Field(default=0, description="Number of invalid rows")

    # Metadata
    timestamp: datetime = Field(default_factory=datetime.utcnow)

    def to_redis_json(self) -> str:
        """Serialize to JSON for Redis storage"""
        return self.model_dump_json()

    @classmethod
    def from_redis_json(cls, json_str: str) -> "ImportPreviewData":
        """Deserialize from Redis JSON"""
        return cls.model_validate_json(json_str)
