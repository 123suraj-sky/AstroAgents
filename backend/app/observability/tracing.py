"""Structured tracing shared by workflow nodes and their scoped tools."""

import logging
from contextlib import contextmanager
from time import perf_counter
from typing import Iterator
from uuid import UUID

logger = logging.getLogger(__name__)


@contextmanager
def workflow_span(
    investigation_id: UUID, operation: str, iteration: int
) -> Iterator[None]:
    started = perf_counter()
    outcome = "completed"
    try:
        yield
    except Exception:
        outcome = "failed"
        raise
    finally:
        logger.info(
            "workflow_operation",
            extra={
                "investigation_id": str(investigation_id),
                "operation": operation,
                "iteration": iteration,
                "outcome": outcome,
                "duration_seconds": perf_counter() - started,
            },
        )
