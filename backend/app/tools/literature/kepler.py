"""Curated methodological reference available to the scoped literature tool."""

from app.schemas.reports import Evidence, Reference


def lookup_method_reference() -> tuple[Evidence, Reference]:
    reference = Reference(
        reference_id="kepler_dv_odd_even",
        title="Description of the Kepler Data Validation one-page summary reports",
        source_identifier="https://exoplanetarchive.ipac.caltech.edu/docs/DVSummaryPageCompanion.html",
        authors=["NASA Exoplanet Archive"],
    )
    evidence = Evidence(
        evidence_id="odd_even_method",
        statement="Kepler Data Validation compares separately fitted depths of odd and even events "
        "to help distinguish transit candidates from alternating eclipses.",
        claim_links=["alternating_eclipses"],
        reference_id=reference.reference_id,
    )
    return evidence, reference
