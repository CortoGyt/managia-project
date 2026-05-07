from typing import Optional
from pydantic import BaseModel, ConfigDict


class ModelConfigCreate(BaseModel):
    model_config = ConfigDict(protected_namespaces=())
    name: str
    provider: str
    model_id: str
    model_path: str
    endpoint: str
    type: str
    is_active: bool = True
    options: Optional[dict] = {}
