"""Runtime settings for the investigation service."""

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    database_url: str | None
    light_curve_dir: Path
    download_dir: Path | None = None
    confirmation_bytes: int = 5_000_000

    @classmethod
    def from_environment(cls) -> "Settings":
        default_data = Path(__file__).resolve().parents[3] / "data" / "processed"
        root = Path(os.getenv("ASTROAGENTS_LIGHT_CURVE_DIR", str(default_data)))
        limit = int(os.getenv("ASTROAGENTS_CONFIRM_BYTES", "5000000"))
        if limit < 0:
            raise ValueError("ASTROAGENTS_CONFIRM_BYTES must be nonnegative")
        return cls(
            database_url=os.getenv("ASTROAGENTS_DATABASE_URL"),
            light_curve_dir=root,
            download_dir=Path(
                os.getenv("ASTROAGENTS_DOWNLOAD_DIR", str(root / "downloads"))
            ),
            confirmation_bytes=limit,
        )
