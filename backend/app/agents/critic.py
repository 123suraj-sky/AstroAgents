"""Challenge the candidate explanations and request a specific diagnostic."""

from dataclasses import dataclass

from app.guardrails.loop_control import ReanalysisRequest
from app.schemas.reports import CriticFinding, Hypothesis
from app.tools.analysis.kepler import ODD_EVEN_DIFFERENCE_SCREEN, OddEvenDepth


@dataclass(frozen=True)
class Critique:
    finding: CriticFinding
    request: ReanalysisRequest | None = None


def critique(hypotheses: list[Hypothesis], diagnostic: OddEvenDepth | None) -> Critique:
    if not any(item.hypothesis_id == "alternating_eclipses" for item in hypotheses):
        return Critique(
            CriticFinding(
                finding_id="peak_ambiguity",
                hypothesis_id="stellar_variability",
                issue="The strongest periodogram peak alone does not distinguish variability from aliases.",
                severity="limitation",
                disposition="unresolved",
            )
        )

    if diagnostic is None:
        reason = "Compare alternating event depths to check whether the BLS period combines two eclipse types."
        return Critique(
            CriticFinding(
                finding_id="odd_even_check",
                hypothesis_id="alternating_eclipses",
                issue=reason,
                severity="follow_up",
                disposition="requested",
            ),
            ReanalysisRequest(method="compare_odd_even_depth", reason=reason),
        )

    snr = diagnostic.absolute_difference_snr
    if snr is None:
        issue = "Insufficient sampled even and odd events to compare their depths."
    elif snr >= ODD_EVEN_DIFFERENCE_SCREEN:
        issue = "Alternating depths differed under the provisional screen; test the eclipsing-binary explanation."
    else:
        issue = "The depth difference did not cross the provisional screen; alternating eclipses remain possible."
    return Critique(
        CriticFinding(
            finding_id="odd_even_check",
            hypothesis_id="alternating_eclipses",
            issue=issue,
            severity="limitation",
            disposition="inconclusive" if snr is None else "checked",
        )
    )
