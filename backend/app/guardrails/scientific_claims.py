"""Check that agent assessments are supported by validated report records."""

from app.schemas.reports import InvestigationReport
from app.schemas.tools import ToolResults


def validate_assessment(report: InvestigationReport, tools: ToolResults) -> None:
    observations = {item.observation_id for item in report.observed_signals}
    evidence = {item.evidence_id for item in report.literature_evidence}
    hypotheses = {item.hypothesis_id for item in report.candidate_hypotheses}
    references = {item.reference_id for item in report.references}
    if tools.transit_search.candidate_supported != (
        tools.signal_features.transit is not None
    ):
        raise ValueError("Candidate screen disagrees with extracted transit features")
    for item in report.signal_characterization:
        if not item.observation_ids or not set(item.observation_ids) <= observations:
            raise ValueError("Signal interpretation must cite report observations")
    for source in report.literature_evidence:
        if (
            source.reference_id not in references
            or not set(source.claim_links) <= hypotheses
        ):
            raise ValueError("Evidence has an unresolved reference or claim link")
    for hypothesis in report.candidate_hypotheses:
        if (
            not set(hypothesis.evidence_for + hypothesis.evidence_against)
            <= observations | evidence
        ):
            raise ValueError("Hypothesis refers to unavailable evidence")
    for finding in report.critic_findings:
        if finding.hypothesis_id not in hypotheses:
            raise ValueError("Critic finding refers to an unavailable hypothesis")
    for conclusion in report.conclusions:
        if (
            not conclusion.support_ids
            or not set(conclusion.support_ids) <= observations | evidence
        ):
            raise ValueError("Conclusion must cite report observations or evidence")
