"""Controlled transit detection and fundamental-only characterization."""

from math import remainder
from typing import Literal

from app.tools.analysis.kepler import TransitFit
from pydantic import BaseModel, PositiveFloat


class Reference(BaseModel):
    period_days: PositiveFloat
    epoch_bkjd: float
    duration_days: PositiveFloat
    fractional_depth: PositiveFloat


class Tolerances(BaseModel):
    relative_period: PositiveFloat
    epoch_days: PositiveFloat
    duration_days: PositiveFloat
    fractional_depth: PositiveFloat


class Provenance(BaseModel):
    case_csv_sha256: str
    benchmark_version: Literal[1]


class Truth(BaseModel):
    case_id: str
    split: Literal["development"]
    signal_present: bool
    expected_parameters: Reference | None
    tolerances: Tolerances | None
    provenance: Provenance


def characterize(fit: TransitFit | None, truth: Truth):
    ref, limits = truth.expected_parameters, truth.tolerances
    if truth.signal_present != (ref is not None) or (limits is None) != (ref is None):
        raise ValueError("Inconsistent v1 transit references")
    if ref is None or fit is None:
        return None
    ratio = fit.period_days / ref.period_days
    errors = dict(
        relative_period=abs(ratio - 1),
        epoch_days=abs(remainder(fit.epoch_bkjd - ref.epoch_bkjd, ref.period_days)),
        duration_days=abs(fit.duration_days - ref.duration_days),
        fractional_depth=abs(fit.fractional_depth - ref.fractional_depth),
    )
    tolerances = limits.model_dump()
    return dict(
        errors=errors,
        tolerances=tolerances,
        within={key: value <= tolerances[key] for key, value in errors.items()},
        harmonic=next(
            (
                factor
                for factor in (1 / 3, 1 / 2, 2, 3)
                if abs(ratio / factor - 1) <= limits.relative_period
            ),
            None,
        ),
    )


def detection(pairs: list[tuple[bool, bool]]):
    tp = pairs.count((True, True))
    tn = pairs.count((False, False))
    fp = pairs.count((False, True))
    fn = pairs.count((True, False))
    both = bool(tp + fn and tn + fp)
    return dict(
        tp=tp,
        tn=tn,
        fp=fp,
        fn=fn,
        positives=tp + fn,
        negatives=tn + fp,
        precision=tp / (tp + fp) if both and tp + fp else None,
        recall=tp / (tp + fn) if both else None,
        f1=2 * tp / (2 * tp + fp + fn) if both else None,
    )
