"""Versioned progress event with a per-investigation resume cursor."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

from app.schemas.research import Failure, Stage, Status

AgentRole = Literal[
    "research_manager",
    "data_scientist",
    "signal_analyst",
    "literature_agent",
    "hypothesis_agent",
    "critic",
]
ToolName = Literal[
    "load_light_curve",
    "calculate_periodogram",
    "run_box_least_squares",
    "detect_anomalies",
    "extract_signal_features",
    "lookup_method_reference",
    "search_literature",
    "verify_citations",
    "compare_odd_even_depth",
]


class WorkflowTrace(BaseModel):
    agent: AgentRole | None = None
    iteration: int
    tool: ToolName | None = None
    result_reference: str | None = None


class ProgressEvent(BaseModel):
    schema_version: int = 1
    investigation_id: UUID
    sequence: int
    timestamp: datetime
    status: Status
    stage: Stage
    message: str
    failure: Failure | None = None
    workflow: WorkflowTrace | None = None
