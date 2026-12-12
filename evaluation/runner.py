"""Execute the controlled pair in isolated containers, then score saved artifacts."""

import argparse
import json
import subprocess
import sys
from hashlib import sha256
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.observability.metrics import usage
from app.observability.tracing import TraceEvent
from app.schemas.research import InvestigationRequest
from app.workflow.state import InvestigationResult
from metrics.evidence import assess
from metrics.scientific import Truth, characterize, detection
from metrics.tools import audit

ROOT = Path(__file__).resolve().parents[1]
CASES = ("KDR25-001", "KDR25-002")


def execute(folder: Path, output: Path, image: str):
    public = json.loads((folder / "case.json").read_bytes())
    if public["case_id"] != folder.name:
        raise ValueError("Case manifest mismatch")
    request = InvestigationRequest(
        target_id=public["target_id"], research_question=public["research_question"]
    )
    command = [
        "docker",
        "run",
        "--rm",
        "-i",
        "--network=none",
        "--read-only",
        "--tmpfs",
        "/tmp",
        "--mount",
        f"type=bind,source={folder},target=/data/{request.target_id},readonly",
        image,
        "python",
        "-B",
        "-m",
        "app.workflow.offline",
    ]
    output.mkdir()
    process = subprocess.run(
        command,
        input=request.model_dump_json().encode(),
        capture_output=True,
        timeout=180,
    )
    (output / "stderr.log").write_bytes(process.stderr)
    if process.returncode:
        raise RuntimeError(f"Investigation failed. See {output / 'stderr.log'}")
    (output / "result.json").write_bytes(process.stdout)
    lines = [
        line
        for line in process.stderr.splitlines()
        if line.startswith(b'{"investigation_id":')
    ]
    (output / "trace.jsonl").write_bytes(b"\n".join(lines) + b"\n")


def score(bundle: Path, folder: Path):
    case = folder.name
    label = (bundle / "evaluator" / f"{case}.json").read_bytes()
    truth = Truth.model_validate_json(label)
    artifact = (folder / "result.json").read_bytes()
    result = InvestigationResult.model_validate_json(artifact)
    trace = (folder / "trace.jsonl").read_bytes()
    events = [TraceEvent.model_validate_json(line) for line in trace.splitlines()]
    digest = sha256(
        (bundle / "inputs" / case / "light_curve.csv").read_bytes()
    ).hexdigest()
    if (
        truth.case_id != case
        or digest != truth.provenance.case_csv_sha256
        or digest != result.report.dataset.curve_sha256
    ):
        raise ValueError("Mismatched case or curve digest")
    agentic = audit(events, result)
    evidence = assess(result)
    search = result.tools.transit_search
    predicted = search.candidate_supported
    characterization = characterize(search.best_fit if predicted else None, truth)
    agentic["task_success"] = (
        agentic["trajectory_valid"]
        and predicted == truth.signal_present
        and (not predicted or all(characterization["within"].values()))
    )
    return dict(
        case_id=case,
        investigation_id=str(result.report.investigation_id),
        curve_sha256=digest,
        result_sha256=sha256(artifact).hexdigest(),
        trace_sha256=sha256(trace).hexdigest(),
        label_sha256=sha256(label).hexdigest(),
        events=len(events),
        scientific=dict(
            actual=truth.signal_present,
            predicted=predicted,
            abstained=bool(result.report.conclusions[0].abstention),
            characterization=characterization,
        ),
        agentic=agentic,
        evidence=evidence,
        system=usage(events).model_dump(),
    )


def summarize(cases):
    sciences = [c["scientific"] for c in cases]
    counts = detection([(s["actual"], s["predicted"]) for s in sciences])
    fits = [s["characterization"] for s in sciences if s["characterization"]]
    if counts["positives"] != 1 or counts["negatives"] != 1:
        raise ValueError("Expected one positive and one negative control")
    return dict(
        detection=counts,
        characterized=len(fits),
        period_within_tolerance_fraction=sum(
            f["within"]["relative_period"] for f in fits
        )
        / counts["positives"],
        cases=cases,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--rescore",
        action="store_true",
        help="Verify the saved summary from its artifacts without Docker",
    )
    args = parser.parse_args()
    bundle, output = args.bundle.resolve(), args.output.resolve()
    summary = output / "summary.json"
    if not args.rescore:
        output.mkdir(parents=True)
        image = subprocess.check_output(
            [
                "docker",
                "build",
                "-q",
                str(Path(__file__).resolve().parents[1] / "backend"),
            ],
            text=True,
        ).strip()
        (output / "image.txt").write_text(image, encoding="utf8")
        for case in CASES:
            execute(bundle / "inputs" / case, output / case, image)
    # The worker processes are gone before the first evaluator file is opened.
    metrics = summarize([score(bundle, output / case) for case in CASES])
    if args.rescore:
        if metrics != json.loads(summary.read_bytes()):
            raise ValueError("Metrics differ from the saved summary")
    else:
        summary.write_text(
            json.dumps(metrics, indent=2, allow_nan=False) + "\n", encoding="utf8"
        )
    print(summary)
    if not all(c["agentic"]["trajectory_valid"] for c in metrics["cases"]):
        raise SystemExit("Invalid workflow trajectory")


if __name__ == "__main__":
    main()
