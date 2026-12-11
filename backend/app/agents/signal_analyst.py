"""Interpret validated tool summaries without seeing raw observations."""

from app.guardrails.scientific_claims import supported_interpretation
from app.schemas.reports import Interpretation


def interpret_signal(candidate_supported: bool) -> Interpretation:
    return supported_interpretation(candidate_supported)
