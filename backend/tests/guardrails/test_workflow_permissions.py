"""Guardrails for scoped tools and critic requests."""

import pytest
from pydantic import ValidationError

from app.guardrails.loop_control import ReanalysisRequest, allow_reanalysis
from app.guardrails.permissions import require_tool_permission


def test_only_data_scientist_can_execute_reanalysis():
    require_tool_permission("data_scientist", "compare_odd_even_depth")
    require_tool_permission("literature_agent", "lookup_method_reference")
    with pytest.raises(PermissionError):
        require_tool_permission("critic", "compare_odd_even_depth")
    with pytest.raises(PermissionError):
        require_tool_permission("literature_agent", "load_light_curve")


def test_reanalysis_rejects_unknown_tools_and_repeated_requests():
    request = ReanalysisRequest(method="compare_odd_even_depth", reason="Check alternating events")
    assert allow_reanalysis(request, ())
    assert not allow_reanalysis(request, ("compare_odd_even_depth",))
    with pytest.raises(ValidationError):
        ReanalysisRequest.model_validate({"method": "load_light_curve", "reason": "Repeated read"})
