"""Public metadata for the Kepler target picker."""

from datetime import datetime

from pydantic import BaseModel


class TargetItem(BaseModel):
    target_id: str
    prepared: bool


class TargetPage(BaseModel):
    items: list[TargetItem]
    total: int
    matched: int
    page: int
    page_size: int
    fetched_at: datetime | None
    updating: bool
    warning: str | None = None
