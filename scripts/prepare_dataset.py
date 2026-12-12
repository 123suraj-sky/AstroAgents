"""CLI entry point for the shared Kepler preparation pipeline."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.tools.data.prepare import main, prepare_files, sha256_file

__all__ = ["main", "prepare_files", "sha256_file"]

if __name__ == "__main__":
    raise SystemExit(main())
