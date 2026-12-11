"""Check that report claims link to measured values and reviewed evidence."""

import math

from app.schemas.reports import (
    Conclusion,
    Interpretation,
    InvestigationReport,
    Observation,
)
from app.schemas.tools import ToolResults


class ScientificValidationError(ValueError):
    """An inconsistent scientific output was blocked before publication."""


def _resolve_measurement(
    artifacts: dict[str, object],
    method_reference: str,
    pointer: str | None,
) -> tuple[object, dict[str, str]]:
    prefix = "#/tools/"
    if not (
        method_reference.startswith(prefix)
        and pointer is not None
        and pointer.startswith(method_reference + "/")
    ):
        raise ScientificValidationError(
            "Observation lacks a measurement pointer to its declared tool"
        )
    artifact = artifacts.get(method_reference.removeprefix(prefix))
    if not isinstance(artifact, dict):
        raise ScientificValidationError(
            "Observation references an unavailable tool artifact"
        )
    value: object = artifact
    path = pointer.removeprefix(method_reference + "/").split("/")
    for segment in path:
        if not isinstance(value, dict) or segment not in value:
            raise ScientificValidationError(
                "Observation references an unavailable measurement"
            )
        value = value[segment]
    return value, artifact["method"]["units"]


def verify_observation(item: Observation, artifacts: dict[str, object]) -> None:
    source, units = _resolve_measurement(
        artifacts, item.method_reference, item.value_reference
    )
    measured: float
    unit: str | None
    if item.value_operation == "count" and isinstance(source, list):
        measured = len(source)
        unit = "count"
    elif (
        item.value_operation == "identity"
        and isinstance(source, (int, float))
        and not isinstance(source, bool)
    ):
        measured = source
        assert item.value_reference is not None
        unit = units.get(item.value_reference.rsplit("/", 1)[-1])
    else:
        raise ScientificValidationError(
            "The referenced value does not support the measurement operation"
        )
    if not math.isfinite(item.value) or item.value != measured or item.unit != unit:
        raise ScientificValidationError(
            "Observation value or unit does not match its tool result"
        )
    if item.uncertainty is not None or item.uncertainty_reference is not None:
        uncertainty, units = _resolve_measurement(
            artifacts,
            item.method_reference,
            item.uncertainty_reference,
        )
        if not (
            type(uncertainty) in (float, int)
            and item.uncertainty is not None
            and math.isfinite(item.uncertainty)
            and item.uncertainty > 0
            and uncertainty == item.uncertainty
            and item.uncertainty_reference is not None
            and units.get(item.uncertainty_reference.rsplit("/", 1)[-1]) == item.unit
        ):
            raise ScientificValidationError(
                "Observation uncertainty does not match its tool result"
            )


def _unique(values: list[str]) -> set[str]:
    keys = set(values)
    if len(keys) != len(values):
        raise ScientificValidationError("Report contains duplicate record identifiers")
    return keys


def validate_assessment(report: InvestigationReport, tools: ToolResults) -> None:
    observations = _unique([item.observation_id for item in report.observed_signals])
    evidence = _unique([item.evidence_id for item in report.literature_evidence])
    hypotheses = _unique([item.hypothesis_id for item in report.candidate_hypotheses])
    references = _unique([item.reference_id for item in report.references])
    methods = _unique([method.output_reference for method in report.methodology])
    if observations & evidence:
        raise ScientificValidationError(
            "Observation and evidence identifiers must be distinct"
        )

    # The light curve is an input snapshot tied to the dataset's preparation
    # provenance. Observation pointers refer to derived measurements.
    artifacts = tools.model_dump(mode="json", exclude={"light_curve"})
    expected_artifacts = {
        f"#/tools/{key}" for key, value in artifacts.items() if value is not None
    }
    if methods != expected_artifacts:
        raise ScientificValidationError(
            "Report methodology must describe every published tool artifact"
        )
    for method in report.methodology:
        artifact = artifacts[method.output_reference.removeprefix("#/tools/")]
        if (
            method.input_reference != report.dataset.curve_sha256
            or artifact["method"] != method.model_dump(mode="json")["method"]
        ):
            raise ScientificValidationError(
                "Report methodology differs from the underlying tool artifact"
            )
    for observation in report.observed_signals:
        verify_observation(observation, artifacts)

    interpretation = supported_interpretation(tools.transit_search.candidate_supported)
    if not set(
        interpretation.observation_ids
    ) <= observations or report.signal_characterization != [interpretation]:
        raise ScientificValidationError(
            "Signal interpretation exceeds the supported tool classification"
        )
    if report.conclusions != [
        Conclusion(
            statement=interpretation.statement,
            support_ids=interpretation.observation_ids,
            confidence=interpretation.confidence,
            abstention=interpretation.abstention,
        )
    ]:
        raise ScientificValidationError(
            "Conclusion exceeds the supported signal interpretation"
        )
    verified = {
        (check.evidence_id, check.reference_id)
        for check in report.citation_checks
        if check.status == "verified"
    }
    if verified != {
        (item.evidence_id, item.reference_id) for item in report.literature_evidence
    }:
        raise ScientificValidationError(
            "Literature evidence lacks matching verified citations"
        )
    for source in report.literature_evidence:
        if (
            source.reference_id not in references
            or not set(source.claim_links) <= hypotheses
            or source.support_scope != "methodology"
        ):
            raise ScientificValidationError(
                "Literature contains an unresolved or unsupported claim link"
            )
    for hypothesis in report.candidate_hypotheses:
        if (
            not set(hypothesis.evidence_for + hypothesis.evidence_against)
            <= observations
        ):
            raise ScientificValidationError(
                "Target hypotheses must use measured target observations"
            )
    for finding in report.critic_findings:
        if finding.hypothesis_id not in hypotheses:
            raise ScientificValidationError(
                "Critic finding refers to an unavailable hypothesis"
            )
    for analysis in report.additional_analysis:
        if (
            analysis.result_reference is not None
            and analysis.result_reference not in methods
        ):
            raise ScientificValidationError(
                "Follow-up analysis references an unavailable tool result"
            )


def supported_interpretation(candidate_supported: bool) -> Interpretation:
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
