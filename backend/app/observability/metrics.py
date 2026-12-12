"""Usage derived from terminal spans, excluding nested time double-counting."""

from pydantic import BaseModel

from app.observability.tracing import TraceEvent


class ModelUsage(BaseModel):
    tokens: int
    cost_usd: float


class Usage(BaseModel):
    runtime_seconds: float
    tool_calls: int
    model_calls: int
    tokens: int
    estimated_cost_usd: float
    guardrail_blocks: int
    errors: int


def usage(events: list[TraceEvent]) -> Usage:
    finished = [event for event in events if event.outcome != "started"]
    models = [
        ModelUsage.model_validate(event.details)
        for event in finished
        if event.kind == "model"
    ]
    runtime = next(e.duration_seconds for e in finished if e.kind == "run")
    if runtime is None:
        raise ValueError("Missing run duration")
    return Usage(
        runtime_seconds=runtime,
        tool_calls=sum(e.kind == "tool" for e in finished),
        model_calls=len(models),
        tokens=sum(m.tokens for m in models),
        estimated_cost_usd=sum(m.cost_usd for m in models),
        guardrail_blocks=sum(
            e.kind == "guardrail" and e.outcome in {"blocked", "failed"}
            for e in finished
        ),
        errors=sum(e.outcome == "failed" for e in finished),
    )
