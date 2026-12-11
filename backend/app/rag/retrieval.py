"""Bounded retrieval from the curated, versioned Kepler literature index."""

from app.rag.evidence import EvidenceCandidate, Topic
from app.rag.ingestion import CATALOG_VERSION, CURATED_PASSAGES
from app.schemas.reports import Evidence


def retrieve_curated(topics: tuple[Topic, ...]) -> tuple[EvidenceCandidate, ...]:
    requested = set(topics)
    ranked = sorted(
        CURATED_PASSAGES,
        key=lambda passage: (
            -len(requested.intersection(passage.topics)),
            passage.evidence_id,
        ),
    )
    return tuple(
        EvidenceCandidate(
            reference=passage.reference.model_copy(deep=True),
            evidence=Evidence(
                evidence_id=passage.evidence_id,
                reference_id=passage.reference.reference_id,
                statement=passage.statement,
                claim_links=[passage.claim_id],
                source_location=passage.location,
                catalog_version=CATALOG_VERSION,
                support_scope="methodology",
            ),
        )
        for passage in ranked[:3]
        if requested.intersection(passage.topics)
    )
