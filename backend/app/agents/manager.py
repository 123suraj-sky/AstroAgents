"""Plan the fixed one-target Kepler investigation."""

from typing import Literal

from pydantic import BaseModel

from app.schemas.research import InvestigationRequest


class ResearchPlan(BaseModel):
    target_id: str
    next_agent: Literal["data_scientist"] = "data_scientist"
    task: str = "Measure periodic variability, repeating dips, and anomalous cadences"


def plan_investigation(request: InvestigationRequest) -> ResearchPlan:
    return ResearchPlan(target_id=request.target_id)
