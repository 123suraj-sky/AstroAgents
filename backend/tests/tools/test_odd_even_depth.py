"""Numerical check for the critic's fixed-ephemeris diagnostic."""

import numpy as np
import pytest

from app.tools.analysis.kepler import (
    Method,
    TransitFit,
    TransitSearch,
    compare_odd_even_depth,
)
from app.tools.data.light_curve import LightCurve


def test_odd_even_depth_uses_event_parity_and_abstains_on_sparse_coverage():
    times = np.array(
        [t + offset for t in (0, 3, 6, 9, 12) for offset in (-0.03, 0.03, 0.4)]
    )
    flux = np.array(
        [
            value
            for depth in (0.01, 0.02, 0.01, 0.02, 0.01)
            for value in (1 - depth, 1 - depth, 1)
        ]
    )
    errors = np.full(len(times), 0.001)
    method = Method("bls", 1, "fixture", len(times), {}, {}, ())
    fit = TransitFit(3.0, 0.0, 0.16, 0.015, 0.001, 15.0, 5)
    search = TransitSearch(method, fit, True)

    result = compare_odd_even_depth(
        LightCurve(times, flux, errors, "fixture", len(times)), search
    )
    assert (result.odd_events, result.even_events) == (3, 2)
    assert result.even_minus_odd_depth == pytest.approx(0.01)
    assert result.difference_error == pytest.approx(0.001 * np.sqrt(1 / 6 + 1 / 4))
    assert result.absolute_difference_snr > 3

    # Retain one even window. Coverage is insufficient even when a fit exists.
    keep = (times < 8) | (times > 10)
    result = compare_odd_even_depth(
        LightCurve(times[keep], flux[keep], errors[keep], "fixture", len(times)),
        search,
    )
    assert (result.odd_events, result.even_events) == (3, 1)
    assert result.even_minus_odd_depth is None
    assert result.absolute_difference_snr is None
