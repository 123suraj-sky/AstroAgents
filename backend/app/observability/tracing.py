"""Ordered per-investigation events. Never log raw questions, errors or curves."""

from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from itertools import count
from time import perf_counter
from typing import Iterator, Literal
from uuid import UUID

from pydantic import BaseModel, JsonValue

from app.observability.logging import logger

Kind = Literal[
    "run", "state", "agent", "tool", "guardrail", "retrieval", "decision", "model"
]
_sequence: ContextVar[Iterator[int]] = ContextVar("sequence")


class TraceEvent(BaseModel):
    investigation_id: UUID
    sequence: int
    timestamp: datetime
    kind: Kind
    operation: str
    iteration: int
    outcome: Literal["started", "completed", "failed", "blocked"]
    duration_seconds: float | None = None
    details: dict[str, JsonValue]


def record(
    run_id: UUID,
    kind: Kind,
    operation: str,
    iteration: int,
    outcome: Literal["started", "completed", "failed", "blocked"] = "completed",
    duration_seconds: float | None = None,
    **details: JsonValue,
) -> None:
    event = TraceEvent(
        investigation_id=run_id,
        sequence=next(_sequence.get()),
        timestamp=datetime.now(timezone.utc),
        kind=kind,
        operation=operation,
        iteration=iteration,
        outcome=outcome,
        duration_seconds=duration_seconds,
        details=details,
    )
    logger.info(event.model_dump_json())


@contextmanager
def workflow_span(
    investigation_id: UUID,
    operation: str,
    iteration: int,
    kind: Kind = "agent",
    **details: JsonValue,
) -> Iterator[None]:
    token = _sequence.set(count(1)) if kind == "run" else None
    started = perf_counter()
    try:
        record(investigation_id, kind, operation, iteration, "started", None, **details)
        try:
            yield
        except Exception as exc:
            record(
                investigation_id,
                kind,
                operation,
                iteration,
                "failed",
                perf_counter() - started,
                error_type=type(exc).__name__,
                **details,
            )
            raise
        else:
            record(
                investigation_id,
                kind,
                operation,
                iteration,
                "completed",
                perf_counter() - started,
                **details,
            )
    finally:
        if token is not None:
            _sequence.reset(token)
