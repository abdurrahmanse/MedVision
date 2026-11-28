from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict, field_validator


class PredictionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    predicted_class: str
    confidence: float
    model_version: str
    created_at: datetime
    image_url: str

    @field_validator("created_at")
    @classmethod
    def mark_as_utc(cls, value: datetime) -> datetime:
        # The column stores naive UTC. Without an offset, clients read it as local time
        # and the frontend's schema validation rejects it.
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value
