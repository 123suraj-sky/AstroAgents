"""Runtime settings for the investigation service."""

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    database_url: str | None
    light_curve_dir: Path

    @classmethod
    def from_environment(cls) -> "Settings":
        default_data = Path(__file__).resolve().parents[3] / "data" / "processed"
        return cls(
            database_url=os.getenv("ASTROAGENTS_DATABASE_URL"),
            light_curve_dir=Path(
                os.getenv("ASTROAGENTS_LIGHT_CURVE_DIR", str(default_data))
            ),
        )
