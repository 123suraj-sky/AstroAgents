"""Durable investigation state shared by the runner and API."""

from pydantic import BaseModel

from app.schemas.reports import InvestigationReport
from app.schemas.research import InvestigationStatus
from app.schemas.tools import ToolResults


class InvestigationResult(BaseModel):
    report: InvestigationReport
    tools: ToolResults


class InvestigationState(BaseModel):
    status: InvestigationStatus
    result: InvestigationResult | None = None
