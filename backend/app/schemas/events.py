"""Versioned progress event with a per-investigation resume cursor."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from app.schemas.research import Failure, Stage, Status


class ProgressEvent(BaseModel):
    schema_version: int = 1
    investigation_id: UUID
    sequence: int
    timestamp: datetime
    status: Status
    stage: Stage
    message: str
    failure: Failure | None = None
