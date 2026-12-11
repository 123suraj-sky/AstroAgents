"""Typed search and source records shared by retrieval and verification."""

from dataclasses import dataclass
from typing import Literal

from app.schemas.reports import CitationCheck, Evidence, Reference

Topic = Literal["periodicity", "transits", "vetting"]


@dataclass(frozen=True)
class CatalogPassage:
    reference: Reference
    evidence_id: str
    topics: tuple[Topic, ...]
    statement: str
    location: str
    claim_id: str


@dataclass(frozen=True)
class EvidenceCandidate:
    evidence: Evidence
    reference: Reference


@dataclass(frozen=True)
class LiteratureSearch:
    candidates: tuple[EvidenceCandidate, ...]
    leads: tuple[Reference, ...] = ()
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class VerifiedLiterature:
    evidence: list[Evidence]
    references: list[Reference]
    checks: list[CitationCheck]
    warnings: tuple[str, ...]
