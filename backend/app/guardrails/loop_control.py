"""Limit critic follow-up to one supported, previously unrun diagnostic."""

from typing import Literal

from pydantic import BaseModel, ConfigDict

MAX_REANALYSES = 1


class ReanalysisRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    method: Literal["compare_odd_even_depth"]
    reason: str


def allow_reanalysis(request: ReanalysisRequest, used_methods: tuple[str, ...]) -> bool:
    return len(used_methods) < MAX_REANALYSES and request.method not in used_methods
