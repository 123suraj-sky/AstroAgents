"""Validate references, curated paraphrases and their permitted claim links."""

from app.rag.evidence import LiteratureSearch, VerifiedLiterature
from app.rag.ingestion import CATALOG_VERSION, CURATED_PASSAGES, PASSAGES_BY_ID
from app.schemas.reports import CitationCheck


def verify_citations(
    search: LiteratureSearch, allowed_claims: frozenset[str]
) -> VerifiedLiterature:
    evidence = []
    references = []
    checks = []
    accepted_ids: set[str] = set()
    known_ids = {entry.reference.reference_id for entry in CURATED_PASSAGES}
    identities = {
        value.casefold()
        for entry in CURATED_PASSAGES
        for value in (entry.reference.doi, entry.reference.bibcode)
        if value
    }

    for candidate in search.candidates:
        item, reference = candidate.evidence, candidate.reference
        expected = PASSAGES_BY_ID.get(item.evidence_id)
        if (
            expected is None
            or reference != expected.reference
            or item.reference_id != reference.reference_id
        ):
            reason = "Source metadata does not match the curated citation record."
        elif (
            item.claim_links != [expected.claim_id]
            or expected.claim_id not in allowed_claims
        ):
            reason = (
                "The reference does not support the proposed methodological claim link."
            )
        elif (
            item.statement != expected.statement
            or item.source_location != expected.location
            or item.catalog_version != CATALOG_VERSION
            or item.support_scope != "methodology"
        ):
            reason = "The statement or locator differs from the reviewed methodological paraphrase."
        elif item.evidence_id in accepted_ids:
            continue
        else:
            evidence.append(item)
            references.append(reference)
            accepted_ids.add(item.evidence_id)
            checks.append(
                CitationCheck(
                    reference_id=reference.reference_id,
                    evidence_id=item.evidence_id,
                    status="verified",
                    reason="Reviewed catalog metadata, locator, and methodological link match.",
                )
            )
            continue
        checks.append(
            CitationCheck(
                reference_id=reference.reference_id,
                evidence_id=item.evidence_id,
                status="rejected",
                reason=reason,
            )
        )

    for lead in search.leads:
        identifiers = {value.casefold() for value in (lead.doi, lead.bibcode) if value}
        if (
            not lead.bibcode
            or lead.provider != "nasa_ads"
            or lead.reference_id in known_ids
        ):
            continue
        if identifiers & identities:
            continue
        references.append(lead)
        known_ids.add(lead.reference_id)
        identities.update(identifiers)
        checks.append(
            CitationCheck(
                reference_id=lead.reference_id,
                status="metadata_only",
                reason="ADS returned bibliographic metadata. No passage was verified for a report claim.",
            )
        )
    return VerifiedLiterature(evidence, references, checks, search.warnings)
