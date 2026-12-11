"""Check retrieval relevance, citation verification, and optional ADS metadata."""

import io
import json
from dataclasses import replace
from urllib.error import URLError
from urllib.parse import parse_qs, urlsplit

from app.guardrails.evidence import verify_citations
from app.integrations import nasa_ads
from app.rag.evidence import LiteratureSearch
from app.rag.retrieval import retrieve_curated
from app.tools.literature.kepler import search_literature


def test_curated_search_varies_by_profile_and_rejects_mismatched_claim_context(
    monkeypatch,
):
    monkeypatch.delenv("ASTROAGENTS_NASA_ADS_TOKEN", raising=False)
    baseline = search_literature(False)
    assert [item.evidence.evidence_id for item in baseline.candidates] == [
        "observing_window_aliases"
    ]
    supported = search_literature(True)
    assert len(supported.candidates) == 3
    verified = verify_citations(
        supported, frozenset({"alternating_eclipses", "transit_like"})
    )
    assert len(verified.evidence) == 3
    candidate = baseline.candidates[0]
    forged = replace(
        candidate,
        reference=candidate.reference.model_copy(update={"doi": "10.9999/fake"}),
    )
    rejected = verify_citations(
        LiteratureSearch((candidate, forged)),
        frozenset({"alternating_eclipses"}),
    )
    assert rejected.evidence == []
    assert rejected.references == []
    assert [check.status for check in rejected.checks] == ["rejected", "rejected"]


def test_ads_metadata_is_bounded_deduplicated_and_excluded_from_claim_support(
    monkeypatch,
):
    class Opener:
        def open(self, request, timeout):
            assert request.headers["Authorization"] == "Bearer integration-test"
            url = urlsplit(request.full_url)
            assert url.hostname == "api.adsabs.harvard.edu"
            params = parse_qs(url.query)
            assert params["rows"] == ["5"]
            assert params["q"] == ['abs:"Kepler" AND abs:"Lomb-Scargle"']
            assert timeout == 5
            return io.BytesIO(
                json.dumps(
                    {
                        "response": {
                            "docs": [
                                {
                                    "bibcode": "2018ApJS..236...16V",
                                    "title": ["Known paper"],
                                    "doi": ["10.3847/1538-4365/AAB766"],
                                    "year": "2018",
                                },
                                {
                                    "bibcode": "2024AJ....167...23A",
                                    "title": ["Example indexed lead"],
                                    "author": ["A. Example"],
                                    "year": "2024",
                                },
                                {
                                    "bibcode": "invalid",
                                    "title": ["Discard invalid identity"],
                                },
                            ]
                        }
                    }
                ).encode()
            )

    monkeypatch.setattr(nasa_ads, "build_opener", lambda *_: Opener())
    monkeypatch.setenv("ASTROAGENTS_NASA_ADS_TOKEN", "integration-test")
    search = search_literature(False)
    assert len(search.leads) == 2
    verified = verify_citations(search, frozenset({"observing_window"}))
    assert len(verified.evidence) == 1
    assert len(verified.references) == 2
    assert [check.status for check in verified.checks] == ["verified", "metadata_only"]
    assert verified.checks[1].evidence_id is None
    assert verified.references[1].provider == "nasa_ads"


def test_ads_failure_preserves_local_evidence(monkeypatch):
    class Opener:
        def open(self, request, timeout):
            raise URLError("offline")

    monkeypatch.setattr(nasa_ads, "build_opener", lambda *_: Opener())
    monkeypatch.setenv("ASTROAGENTS_NASA_ADS_TOKEN", "integration-test")
    result = search_literature(False)
    assert result.candidates == retrieve_curated(("periodicity",))
    assert not result.leads
    assert "NASA ADS" in result.warnings[0]
