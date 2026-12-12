"""Regression checks for v1 scoring and trace integrity."""

import json
import logging
import subprocess
import sys
from contextlib import closing
from pathlib import Path
from uuid import uuid4

import pytest
import runner
from app.observability.logging import logger
from app.observability.metrics import usage
from app.observability.tracing import TraceEvent, workflow_span
from app.tools.analysis.kepler import TransitFit
from metrics.scientific import Truth, characterize, detection


def test_detection_denominators():
    assert detection([(True, True)])["recall"] is None
    missed = detection([(False, False), (True, False)])
    assert missed["precision"] is None
    assert missed["recall"] == missed["f1"] == 0
    assert detection([(True, True), (False, True)])["precision"] == 0.5


def test_cycle_wrap_and_alias():
    truth = Truth.model_validate(
        dict(
            case_id="case",
            split="development",
            signal_present=True,
            provenance=dict(case_csv_sha256="x", benchmark_version=1),
            expected_parameters=dict(
                period_days=4, epoch_bkjd=10, duration_days=0.2, fractional_depth=0.001
            ),
            tolerances=dict(
                relative_period=0.005,
                epoch_days=0.04,
                duration_days=0.05,
                fractional_depth=0.0005,
            ),
        )
    )
    fit = TransitFit(2, 18.01, 0.2, 0.001, 0.0001, 10, 4)
    score = characterize(fit, truth)
    assert score["errors"]["epoch_days"] == pytest.approx(0.01)
    assert score["harmonic"] == 0.5 and not score["within"]["relative_period"]
    assert characterize(None, truth) is None


def test_failed_guardrail_has_no_raw_error(caplog):
    key = uuid4()
    logger.addHandler(caplog.handler)
    try:
        with (
            pytest.raises(ValueError),
            workflow_span(key, "investigation", 0, "run"),
            workflow_span(key, "permission", 0, "guardrail"),
        ):
            raise ValueError("sensitive")
    finally:
        logger.removeHandler(caplog.handler)
    assert "sensitive" not in caplog.text
    events = [
        TraceEvent.model_validate_json(r.getMessage())
        for r in caplog.records
        if r.name == logger.name
    ]
    assert [e.sequence for e in events] == [1, 2, 3, 4]
    assert usage(events).guardrail_blocks == 1
    assert events[-1].details["error_type"] == "ValueError"


def test_saved_case_integrity(tmp_path: Path, monkeypatch):
    # Use a generated public control and the actual graph without Docker for this unit test.
    bundle = tmp_path / "bundle"
    subprocess.run(
        [
            sys.executable,
            str(runner.ROOT / "scripts/build_kepler_benchmark.py"),
            "--output",
            str(bundle),
        ],
        check=True,
    )
    case = runner.CASES[0]
    public = bundle / "inputs" / case
    output = tmp_path / case
    output.mkdir()
    request = json.loads((public / "case.json").read_bytes())
    target = tmp_path / request["target_id"]
    import shutil

    shutil.copytree(public, target)
    monkeypatch.delenv("ASTROAGENTS_NASA_ADS_TOKEN", raising=False)
    from datetime import datetime, timezone

    from app.schemas.research import InvestigationRequest, InvestigationStatus, Status
    from app.workflow.graph import run_investigation

    now = datetime.now(timezone.utc)
    status = InvestigationStatus(
        investigation_id=uuid4(),
        request=InvestigationRequest(
            target_id=target.name, research_question=request["research_question"]
        ),
        status=Status.RUNNING,
        stage="queued",
        created_at=now,
        updated_at=now,
        last_sequence=0,
    )
    trace = output / "trace.jsonl"
    with closing(logging.FileHandler(trace, encoding="utf8")) as handler:
        logger.addHandler(handler)
        try:
            result = run_investigation(status, tmp_path, lambda *_: None)
        finally:
            logger.removeHandler(handler)
    (output / "result.json").write_bytes(result.model_dump_json().encode())
    assert runner.score(bundle, output)["agentic"]["task_success"]
    original = trace.read_bytes()
    trace.write_bytes(original.split(b"\n", 1)[1])
    with pytest.raises(ValueError, match="Missing"):
        runner.score(bundle, output)
    trace.write_bytes(original)
    label = bundle / "evaluator" / f"{case}.json"
    label.write_bytes(label.read_bytes().replace(case.encode(), b"other"))
    with pytest.raises(ValueError, match="Mismatched"):
        runner.score(bundle, output)
