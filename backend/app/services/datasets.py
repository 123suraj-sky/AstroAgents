"""Keep unapproved downloads out of the queue and partial targets out of the cache."""

import logging
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Callable

from app.agents.data_scientist import TargetUnavailable, load_dataset
from app.config.settings import Settings
from app.integrations import mast
from app.schemas.research import ArchiveProduct, DownloadPrompt, Stage
from app.tools.data.light_curve import ScienceError
from app.tools.data.prepare import prepare_files

logger = logging.getLogger(__name__)


def available_root(settings: Settings, target: str) -> Path | None:
    for root in (settings.light_curve_dir, settings.download_dir):
        if root is not None and all(
            (root / target / file).is_file()
            for file in ("light_curve.csv", "light_curve.metadata.json")
        ):
            return root
    return None


def plan(
    settings: Settings, target: str, confirmation: str | None
) -> ArchiveProduct | DownloadPrompt | None:
    if settings.download_dir is None or available_root(settings, target):
        return None
    try:
        product = mast.select_product(target)
    except Exception as exc:
        logger.warning("MAST lookup failed for %s (%s)", target, type(exc).__name__)
        raise ScienceError(
            "data_unavailable", "Could not check NASA MAST. Please retry shortly."
        ) from exc
    if product is None:
        raise TargetUnavailable(
            f"No public Kepler long-cadence light curve found for {target}. Check the KIC number."
        )
    if product.size_bytes is None or product.size_bytes > settings.confirmation_bytes:
        fingerprint = sha256(
            f"{target}:{product.model_dump_json()}".encode()
        ).hexdigest()
        if confirmation != fingerprint:
            return DownloadPrompt(
                target_id=target,
                product=product,
                threshold_bytes=settings.confirmation_bytes,
                confirmation=fingerprint,
            )
    return product


def resolve(
    settings: Settings,
    target: str,
    product: ArchiveProduct | None,
    notify: Callable[[Stage, str], None],
) -> Path:
    # The database worker serializes publications and rechecks queued duplicates.
    cached = available_root(settings, target)
    if cached:
        return cached
    root = settings.download_dir
    if product is None or root is None:
        return settings.light_curve_dir
    size = f"{product.size_bytes:,} bytes" if product.size_bytes else "size unknown"
    notify("download", f"Downloading {product.filename} from NASA MAST ({size})")
    try:
        root.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=root) as temporary:
            work = Path(temporary)
            raw = work / product.filename
            mast.download(product, raw)
            notify(
                "prepare",
                f"Downloaded {raw.stat().st_size:,} bytes. Filtering and normalizing Kepler cadences",
            )
            prepared = work / target
            prepare_files([raw], prepared / "light_curve.csv")
            load_dataset(work, target)
            raw.rename(prepared / product.filename)
            prepared.rename(root / target)
    except ScienceError:
        raise
    except Exception as exc:
        logger.warning(
            "Kepler retrieval failed for %s (%s)", target, type(exc).__name__
        )
        raise ScienceError(
            "data_unavailable",
            "Could not download or prepare the Kepler file. Retry or check the server logs.",
        ) from exc
    return root
