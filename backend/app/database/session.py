"""PostgreSQL persistence for investigation status, results and progress events."""

from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Iterator
from uuid import UUID, uuid4

import psycopg
from psycopg import Connection
from psycopg.types.json import Jsonb

from app.schemas.events import ProgressEvent, WorkflowTrace
from app.schemas.research import (
    ArchiveProduct,
    Failure,
    InvestigationRequest,
    InvestigationStatus,
    Stage,
    Status,
)
from app.workflow.state import InvestigationResult, InvestigationState


class InvestigationStore:
    def __init__(self, url: str) -> None:
        self.url = url

    @contextmanager
    def connect(self) -> Iterator[Connection]:
        with psycopg.connect(self.url, connect_timeout=5, autocommit=True) as conn:
            yield conn

    def initialize(self) -> None:
        with self.connect() as conn, conn.transaction():
            # Serialize initial migrations across simultaneous API starts.
            conn.execute("SELECT pg_advisory_xact_lock(41940202)")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS investigations (
                    id uuid PRIMARY KEY,
                    created_at timestamptz NOT NULL,
                    status jsonb NOT NULL,
                    result jsonb
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS investigation_events (
                    investigation_id uuid NOT NULL REFERENCES investigations(id),
                    sequence integer NOT NULL,
                    event jsonb NOT NULL,
                    PRIMARY KEY (investigation_id, sequence)
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS investigation_queue_idx
                ON investigations (created_at, id)
                WHERE status->>'status' = 'queued'
            """)

    def create(
        self, request: InvestigationRequest, download: ArchiveProduct | None = None
    ) -> InvestigationStatus:
        now = datetime.now(timezone.utc)
        status = InvestigationStatus(
            investigation_id=uuid4(),
            request=request,
            download=download,
            status=Status.QUEUED,
            stage="queued",
            created_at=now,
            updated_at=now,
            last_sequence=1,
        )
        with self.connect() as conn, conn.transaction():
            conn.execute(
                "INSERT INTO investigations (id, created_at, status) VALUES (%s, %s, %s)",
                (status.investigation_id, now, Jsonb(status.model_dump(mode="json"))),
            )
            self._record_event(conn, status, "Investigation queued")
        return status

    def get_status(self, investigation_id: UUID) -> InvestigationStatus | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT status FROM investigations WHERE id = %s",
                (investigation_id,),
            ).fetchone()
        return InvestigationStatus.model_validate(row[0]) if row else None

    def get(self, investigation_id: UUID) -> InvestigationState | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT status, result FROM investigations WHERE id = %s",
                (investigation_id,),
            ).fetchone()
        return InvestigationState(status=row[0], result=row[1]) if row else None

    def events_after(
        self, investigation_id: UUID, sequence: int
    ) -> list[ProgressEvent]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT event FROM investigation_events
                WHERE investigation_id = %s AND sequence > %s ORDER BY sequence LIMIT 100
            """,
                (investigation_id, sequence),
            ).fetchall()
        return [ProgressEvent.model_validate(row[0]) for row in rows]

    def claim(self, conn: Connection) -> InvestigationStatus | None:
        with conn.transaction():
            row = conn.execute("""
                SELECT status FROM investigations WHERE status->>'status' = 'queued'
                ORDER BY created_at, id LIMIT 1 FOR UPDATE SKIP LOCKED
            """).fetchone()
            if row is None:
                return None
            return self.advance(
                conn,
                InvestigationStatus.model_validate(row[0]),
                Status.RUNNING,
                "research_manager",
                "Investigation started",
            )

    def recover_interrupted(self, conn: Connection) -> None:
        # Only the process holding the worker advisory lock can recover runs.
        rows = conn.execute(
            "SELECT status FROM investigations WHERE status->>'status' = 'running'"
        ).fetchall()
        for (status,) in rows:
            self.advance(
                conn,
                InvestigationStatus.model_validate(status),
                Status.QUEUED,
                "queued",
                "Requeued after worker interruption",
            )

    def advance(
        self,
        conn: Connection,
        current: InvestigationStatus,
        status: Status,
        stage: Stage,
        message: str,
        *,
        result: InvestigationResult | None = None,
        failure: Failure | None = None,
        workflow: WorkflowTrace | None = None,
    ) -> InvestigationStatus:
        updated = InvestigationStatus(
            investigation_id=current.investigation_id,
            request=current.request,
            download=current.download,
            created_at=current.created_at,
            updated_at=datetime.now(timezone.utc),
            last_sequence=current.last_sequence + 1,
            status=status,
            stage=stage,
            failure=failure,
        )
        with conn.transaction():
            conn.execute(
                "UPDATE investigations SET status = %s, result = %s WHERE id = %s",
                (
                    Jsonb(updated.model_dump(mode="json")),
                    Jsonb(result.model_dump(mode="json")) if result else None,
                    current.investigation_id,
                ),
            )
            self._record_event(conn, updated, message, workflow)
        return updated

    @staticmethod
    def _record_event(
        conn: Connection,
        status: InvestigationStatus,
        message: str,
        workflow: WorkflowTrace | None = None,
    ) -> None:
        event = ProgressEvent(
            investigation_id=status.investigation_id,
            sequence=status.last_sequence,
            timestamp=status.updated_at,
            status=status.status,
            stage=status.stage,
            message=message,
            failure=status.failure,
            workflow=workflow,
        )
        conn.execute(
            "INSERT INTO investigation_events VALUES (%s, %s, %s)",
            (
                status.investigation_id,
                event.sequence,
                Jsonb(event.model_dump(mode="json")),
            ),
        )
