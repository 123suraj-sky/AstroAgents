"""Interpret validated tool summaries without seeing raw observations."""

from app.schemas.reports import Interpretation


def interpret_signal(candidate_supported: bool) -> Interpretation:
    if candidate_supported:
        return Interpretation(
            statement="The search supports a repeating transit-like dip candidate.",
            observation_ids=["period_days", "fractional_depth", "depth_snr"],
            confidence="provisional",
            confounders=[
                "Eclipsing binary",
                "Stellar variability",
                "Instrumental systematics",
            ],
        )
    return Interpretation(
        statement="The strongest Lomb–Scargle peak is a candidate period for further investigation.",
        observation_ids=["peak_period"],
        abstention="The BLS screen did not support transit characterization.",
        confounders=[
            "Observing-window alias",
            "Stellar variability",
            "Instrumental systematics",
        ],
    )
