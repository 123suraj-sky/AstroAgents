"""Structured research report and references to its numerical artifacts."""

from datetime import date as Date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.tools.analysis.kepler import Method


class Product(BaseModel):
    filename: str
    sha256: str
    quarter: int | None
    rows_total: int
    rows_retained: int
    rows_nonfinite_time_or_flux: int
    rows_nonzero_quality_with_finite_flux: int
    baseline_median_pdcsap_flux: float
    time_unit: str
    time_reference: int
    flux_unit: str


class Dataset(BaseModel):
    mission: str = "Kepler"
    release: str = "DR25"
    products: list[Product]
    time_basis: str
    time_start: float
    time_end: float
    flux_unit: str = "normalized flux"
    quality_policy: str
    preparation_version: int
    cadences: int
    curve_sha256: str


class MethodRecord(BaseModel):
    method: Method
    input_reference: str
    output_reference: str


class Observation(BaseModel):
    observation_id: str
    quantity: str
    value: float
    unit: str
    uncertainty: float | None = None
    method_reference: str
    value_reference: str | None = None
    uncertainty_reference: str | None = None
    value_operation: Literal["identity", "count"] = "identity"


class Interpretation(BaseModel):
    statement: str
    observation_ids: list[str]
    confidence: str | None = None
    abstention: str | None = None
    confounders: list[str] = Field(default_factory=list)


class Reference(BaseModel):
    reference_id: str
    title: str
    source_identifier: str
    authors: list[str] = Field(default_factory=list)
    date: Date | None = None
    publication_year: int | None = None
    doi: str | None = None
    bibcode: str | None = None
    url: str | None = None
    provider: Literal["curated", "nasa_ads"] | None = None
    authors_complete: bool | None = None


class Evidence(BaseModel):
    evidence_id: str
    statement: str
    claim_links: list[str]
    source_location: str | None = None
    catalog_version: str | None = None
    support_scope: Literal["methodology"] | None = None
    reference_id: str


class CitationCheck(BaseModel):
    reference_id: str
    evidence_id: str | None = None
    status: Literal["verified", "metadata_only", "rejected"]
    reason: str


class Hypothesis(BaseModel):
    hypothesis_id: str
    explanation: str
    evidence_for: list[str]
    evidence_against: list[str]
    status: str


class CriticFinding(BaseModel):
    finding_id: str
    hypothesis_id: str
    issue: str
    severity: str
    disposition: str


class AdditionalAnalysis(BaseModel):
    method: str
    reason: str
    status: str
    result_reference: str | None = None


class Conclusion(BaseModel):
    statement: str
    support_ids: list[str]
    confidence: str | None = None
    abstention: str | None = None


class Limitation(BaseModel):
    affected_quantity: str
    rationale: str


class InvestigationReport(BaseModel):
    investigation_id: UUID
    schema_version: int = 1
    target_id: str
    research_question: str
    dataset: Dataset
    methodology: list[MethodRecord]
    observed_signals: list[Observation]
    signal_characterization: list[Interpretation] = Field(default_factory=list)
    literature_evidence: list[Evidence] = Field(default_factory=list)
    candidate_hypotheses: list[Hypothesis] = Field(default_factory=list)
    critic_findings: list[CriticFinding] = Field(default_factory=list)
    additional_analysis: list[AdditionalAnalysis] = Field(default_factory=list)
    conclusions: list[Conclusion] = Field(default_factory=list)
    uncertainties_and_limitations: list[Limitation]
    references: list[Reference]
    citation_checks: list[CitationCheck] = Field(default_factory=list)
