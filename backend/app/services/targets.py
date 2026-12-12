"""One shared, on-demand MAST index. Only a page of IDs reaches the browser."""

import logging
from datetime import datetime, timezone
from threading import Lock
from typing import Callable

from pydantic import BaseModel

from app.config.settings import Settings
from app.integrations import mast
from app.schemas.targets import TargetItem, TargetPage
from app.services.datasets import available_root

logger = logging.getLogger(__name__)
PAGE_SIZE = 10


class Catalog(BaseModel):
    fetched_at: datetime
    ids: tuple[str, ...]


class TargetIndex:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.path = (
            settings.download_dir / "kepler-catalog.json"
            if settings.download_dir
            else None
        )
        self.lock = Lock()
        self.catalog: Catalog | None = None
        self.updating = False
        self.warning: str | None = None

    def _update(self) -> None:
        try:
            catalog = Catalog(
                ids=mast.target_ids(), fetched_at=datetime.now(timezone.utc)
            )
            if self.path:
                try:
                    self.path.parent.mkdir(parents=True, exist_ok=True)
                    temp = self.path.with_suffix(".tmp")
                    temp.write_text(catalog.model_dump_json(), encoding="utf-8")
                    temp.replace(self.path)
                except OSError:
                    logger.warning("Could not persist the MAST target index")
            with self.lock:
                self.catalog = catalog
        except Exception:
            logger.exception("MAST target lookup failed")
            with self.lock:
                self.warning = "Could not refresh the NASA MAST list. Please try again."
        finally:
            with self.lock:
                self.updating = False

    def browse(
        self,
        prefix: str,
        page: int,
        local: bool,
        refresh: bool,
        schedule: Callable[[Callable[[], None]], None],
    ) -> TargetPage:
        with self.lock:
            if (
                self.catalog is None
                and not self.updating
                and self.warning is None
                and self.path
                and self.path.exists()
            ):
                try:
                    self.catalog = Catalog.model_validate_json(self.path.read_bytes())
                except (ValueError, OSError):
                    logger.warning("Ignoring unreadable target index")
            if not self.updating and (
                refresh or (self.catalog is None and self.warning is None)
            ):
                self.updating = True
                self.warning = None
                schedule(self._update)
            catalog, updating, warning = self.catalog, self.updating, self.warning

        ids = catalog.ids if catalog else ()
        if local:
            prepared = self._prepared_ids()
            ids = tuple(number for number in ids if number in prepared)
        if prefix:
            ids = tuple(number for number in ids if number.startswith(prefix))
        page = min(page, max(1, (len(ids) + PAGE_SIZE - 1) // PAGE_SIZE))
        start = (page - 1) * PAGE_SIZE
        items = []
        for number in ids[start : start + PAGE_SIZE]:
            target = "KIC-" + number
            items.append(
                TargetItem(
                    target_id=target,
                    prepared=available_root(self.settings, target) is not None,
                )
            )
        return TargetPage(
            items=items,
            total=len(catalog.ids) if catalog else 0,
            matched=len(ids),
            page=page,
            page_size=PAGE_SIZE,
            fetched_at=catalog.fetched_at if catalog else None,
            updating=updating,
            warning=warning,
        )

    def _prepared_ids(self) -> set[str]:
        return {
            folder.name[4:]
            for root in (self.settings.light_curve_dir, self.settings.download_dir)
            if root is not None
            for folder in root.glob("KIC-*")
            if available_root(self.settings, folder.name)
        }
