"""Run one public request against a read-only prepared target."""

import sys
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.schemas.research import InvestigationRequest, InvestigationStatus, Status
from app.workflow.graph import run_investigation


def main() -> None:
    request = InvestigationRequest.model_validate_json(sys.stdin.buffer.read())
    now = datetime.now(timezone.utc)
    status = InvestigationStatus(
        investigation_id=uuid4(),
        request=request,
        created_at=now,
        updated_at=now,
        status=Status.RUNNING,
        stage="queued",
        last_sequence=0,
    )
    result = run_investigation(status, Path("/data"), lambda *_: None)
    sys.stdout.buffer.write(result.model_dump_json().encode())


if __name__ == "__main__":
    main()
