"""Versioned excerpts of Kepler literature prepared as short editorial paraphrases."""

from app.rag.evidence import CatalogPassage
from app.schemas.reports import Reference

CATALOG_VERSION = "kepler-methods-v1"
CURATED_PASSAGES = (
    CatalogPassage(
        reference=Reference(
            reference_id="kepler_dv_odd_even",
            title="Description of the Kepler Data Validation one-page summary reports",
            source_identifier="https://exoplanetarchive.ipac.caltech.edu/docs/DVSummaryPageCompanion.html",
            url="https://exoplanetarchive.ipac.caltech.edu/docs/DVSummaryPageCompanion.html",
            authors=["NASA Exoplanet Archive"],
            authors_complete=True,
            provider="curated",
        ),
        evidence_id="odd_even_method",
        topics=("transits", "vetting"),
        statement="Kepler Data Validation fits odd and even events separately so differences in "
        "depth can help identify alternating eclipses.",
        location="Description of the odd and even transit summary panels",
        claim_id="alternating_eclipses",
    ),
    CatalogPassage(
        reference=Reference(
            reference_id="lomb_scargle_vanderplas",
            title="Understanding the Lomb–Scargle Periodogram",
            source_identifier="10.3847/1538-4365/aab766",
            url="https://doi.org/10.3847/1538-4365/aab766",
            doi="10.3847/1538-4365/aab766",
            bibcode="2018ApJS..236...16V",
            authors=["Jacob T. VanderPlas"],
            authors_complete=True,
            publication_year=2018,
            provider="curated",
        ),
        evidence_id="observing_window_aliases",
        topics=("periodicity",),
        statement="Features of the observing window can create aliases in a Lomb–Scargle "
        "periodogram, so the strongest peak may differ from the underlying frequency.",
        location="Sections 4.2.2 and 7.3, the Kepler window and aliasing",
        claim_id="observing_window",
    ),
    CatalogPassage(
        reference=Reference(
            reference_id="bls_kovacs",
            title="A box-fitting algorithm in the search for periodic transits",
            source_identifier="10.1051/0004-6361:20020802",
            url="https://doi.org/10.1051/0004-6361:20020802",
            doi="10.1051/0004-6361:20020802",
            bibcode="2002A&A...391..369K",
            authors=["G. Kovács", "S. Zucker", "T. Mazeh"],
            authors_complete=True,
            publication_year=2002,
            provider="curated",
        ),
        evidence_id="box_fitting_method",
        topics=("transits",),
        statement="Box least squares searches for recurring intervals of lower flux "
        "by fitting a periodic two-level model.",
        location="Abstract and Section 2, the BLS algorithm",
        claim_id="transit_like",
    ),
    CatalogPassage(
        reference=Reference(
            reference_id="kepler_dv_twicken",
            title="Kepler Data Validation I: Architecture, Diagnostic Tests, and Data Products for Vetting Transiting Planet Candidates",
            source_identifier="10.1088/1538-3873/aab694",
            url="https://doi.org/10.1088/1538-3873/aab694",
            doi="10.1088/1538-3873/aab694",
            authors=["Joseph D. Twicken"],
            authors_complete=False,
            publication_year=2018,
            provider="curated",
        ),
        evidence_id="kepler_false_positive_vetting",
        topics=("vetting",),
        statement="The Kepler Data Validation pipeline applies multiple diagnostic tests to "
        "assess candidate events and identify possible false positives.",
        location="Abstract and diagnostic tests overview",
        claim_id="transit_like",
    ),
)
PASSAGES_BY_ID = {entry.evidence_id: entry for entry in CURATED_PASSAGES}
