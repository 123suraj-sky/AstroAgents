"""Assemble a report from tool-backed measurements and preparation metadata."""

from app.schemas.reports import (
    Dataset,
    InvestigationReport,
    Limitation,
    MethodRecord,
    Observation,
    Reference,
)
from app.schemas.research import InvestigationStatus
from app.schemas.tools import ToolResults


def build_report(
    status: InvestigationStatus, dataset: Dataset, tools: ToolResults
) -> InvestigationReport:
    periodogram, transit, anomalies, features = (
        tools.periodogram,
        tools.transit_search,
        tools.anomalies,
        tools.signal_features,
    )
    methods = [
        MethodRecord(
            method=result.method,
            input_reference=dataset.curve_sha256,
            output_reference=f"#/tools/{name}",
        )
        for name, result in (
            ("periodogram", periodogram),
            ("transit_search", transit),
            ("anomalies", anomalies),
            ("signal_features", features),
        )
    ]
    diagnostic = tools.odd_even_depth
    if diagnostic is not None:
        methods.append(
            MethodRecord(
                method=diagnostic.method,
                input_reference=dataset.curve_sha256,
                output_reference="#/tools/odd_even_depth",
            )
        )
    observations = [
        Observation(
            observation_id="peak_period",
            quantity="Strongest Lomb–Scargle peak period",
            value=periodogram.best_period_days,
            unit="day",
            method_reference="#/tools/periodogram",
            value_reference="#/tools/periodogram/best_period_days",
        ),
        Observation(
            observation_id="flagged_cadences",
            quantity="Flagged cadence count",
            value=len(anomalies.anomalies),
            unit="count",
            method_reference="#/tools/anomalies",
            value_reference="#/tools/anomalies/anomalies",
            value_operation="count",
        ),
    ]
    if features.transit is not None:
        fit = features.transit
        for key, label, uncertainty in (
            ("period_days", "BLS candidate period", None),
            ("epoch_bkjd", "BLS candidate midpoint", None),
            ("duration_days", "BLS candidate duration", None),
            ("fractional_depth", "BLS candidate depth", fit.depth_error),
            ("depth_snr", "BLS candidate depth SNR", None),
            ("sampled_events", "Sampled candidate windows", None),
        ):
            observations.append(
                Observation(
                    observation_id=key,
                    quantity=label,
                    value=getattr(fit, key),
                    unit=transit.method.units[key],
                    uncertainty=uncertainty,
                    method_reference="#/tools/signal_features",
                    value_reference=f"#/tools/signal_features/transit/{key}",
                    uncertainty_reference="#/tools/signal_features/transit/depth_error"
                    if uncertainty is not None
                    else None,
                )
            )
    if diagnostic is not None and diagnostic.even_minus_odd_depth is not None:
        observations.append(
            Observation(
                observation_id="odd_even_depth_difference",
                quantity="Even minus odd fitted depth",
                value=diagnostic.even_minus_odd_depth,
                uncertainty=diagnostic.difference_error,
                unit=diagnostic.method.units["even_minus_odd_depth"],
                method_reference="#/tools/odd_even_depth",
                value_reference="#/tools/odd_even_depth/even_minus_odd_depth",
                uncertainty_reference="#/tools/odd_even_depth/difference_error",
            )
        )
    return InvestigationReport(
        investigation_id=status.investigation_id,
        target_id=status.request.target_id,
        research_question=status.request.research_question,
        dataset=dataset,
        methodology=methods,
        observed_signals=observations,
        uncertainties_and_limitations=[
            Limitation(affected_quantity=method.method.name, rationale=warning)
            for method in methods
            for warning in method.method.warnings
        ],
        references=[
            Reference(
                reference_id=product.sha256,
                title=product.filename,
                source_identifier=product.filename,
            )
            for product in dataset.products
        ],
    )
