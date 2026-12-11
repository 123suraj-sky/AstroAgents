"""Form competing explanations from measured observations and cited methodology."""

from app.schemas.reports import Hypothesis
from app.tools.analysis.kepler import ODD_EVEN_DIFFERENCE_SCREEN


def supported_claim_ids(candidate_supported: bool) -> frozenset[str]:
    if candidate_supported:
        return frozenset({"transit_like", "alternating_eclipses"})
    return frozenset({"stellar_variability", "observing_window"})


def propose_hypotheses(
    candidate_supported: bool,
    odd_even_difference_snr: float | None,
) -> list[Hypothesis]:
    if candidate_supported:
        different_depths = (
            odd_even_difference_snr is not None
            and odd_even_difference_snr >= ODD_EVEN_DIFFERENCE_SCREEN
        )
        return [
            Hypothesis(
                hypothesis_id="transit_like",
                explanation="A recurring occultation could produce the dips.",
                evidence_for=["period_days", "fractional_depth"],
                evidence_against=[],
                status="plausible",
            ),
            Hypothesis(
                hypothesis_id="alternating_eclipses",
                explanation="Alternating primary and secondary eclipses could produce a repeating dip train.",
                evidence_for=["odd_even_depth_difference"] if different_depths else [],
                evidence_against=[],
                status="open",
            ),
        ]
    return [
        Hypothesis(
            hypothesis_id="stellar_variability",
            explanation="Intrinsic stellar variability could contribute to the periodogram peak.",
            evidence_for=["peak_period"],
            evidence_against=[],
            status="open",
        ),
        Hypothesis(
            hypothesis_id="observing_window",
            explanation="Sampling or instrumental variability could contribute to the peak.",
            evidence_for=[],
            evidence_against=[],
            status="open",
        ),
    ]
