"""Public request, lifecycle and failure contracts."""

from datetime import datetime
from enum import Enum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class InvestigationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    target_id: str = Field(pattern=r"^KIC-[1-9][0-9]{0,8}$")
    research_question: str = Field(min_length=1, max_length=4000)

    @field_validator("target_id", mode="before")
    @classmethod
    def canonical_target(cls, value: object) -> object:
        return value.strip().upper() if isinstance(value, str) else value


class Status(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


Stage = Literal[
    "queued",
    "load_data",
    "research_manager",
    "periodogram",
    "transit_search",
    "anomalies",
    "signal_features",
    "signal_analyst",
    "literature_agent",
    "hypothesis_agent",
    "critic",
    "reanalysis",
    "report",
    "completed",
]


class Failure(BaseModel):
    investigation_id: UUID | None = None
    stage: Stage | Literal["request", "result"]
    code: Literal[
        "invalid_request",
        "target_not_found",
        "data_unavailable",
        "insufficient_data",
        "analysis_failed",
        "investigation_not_found",
        "result_pending",
    ]
    message: str
    retryable: bool


class InvestigationStatus(BaseModel):
    investigation_id: UUID
    request: InvestigationRequest
    status: Status
    stage: Stage
    created_at: datetime
    updated_at: datetime
    last_sequence: int
    failure: Failure | None = None
