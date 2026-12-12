"""Recheck published measurements and report links independently of trace flags."""

from app.guardrails.scientific_claims import validate_assessment
from app.guardrails.tool_validation import validate_tool_results
from app.workflow.state import InvestigationResult


def assess(result: InvestigationResult):
    report = result.report
    validate_tool_results(report.dataset, result.tools)
    validate_assessment(report, result.tools)
    verified = sum(c.status == "verified" for c in report.citation_checks)
    total = len(report.citation_checks)
    hypotheses = {h.hypothesis_id for h in report.candidate_hypotheses}
    linked = {
        claim for item in report.literature_evidence for claim in item.claim_links
    }
    return dict(
        verified_observations=len(report.observed_signals),
        verified_citations=verified,
        citation_checks=total,
        citation_validity=verified / total if total else None,
        hypothesis_coverage=len(linked & hypotheses) / len(hypotheses)
        if hypotheses
        else None,
        linked_claims=sorted(linked),
        rejected=sum(c.status == "rejected" for c in report.citation_checks),
    )
