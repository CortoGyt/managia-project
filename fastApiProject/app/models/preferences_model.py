from pydantic import BaseModel, ConfigDict


class PreferenceUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    allowed_models: list[str]
