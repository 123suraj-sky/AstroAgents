"""Scoped literature lookup used by the investigation workflow."""

import os

from app.integrations.nasa_ads import AdsUnavailable, search_ads
from app.rag.evidence import LiteratureSearch, Topic
from app.rag.retrieval import retrieve_curated


def search_literature(candidate_supported: bool) -> LiteratureSearch:
    topics: tuple[Topic, ...] = (
        ("transits", "vetting") if candidate_supported else ("periodicity",)
    )
    candidates = retrieve_curated(topics)
    token = os.getenv("ASTROAGENTS_NASA_ADS_TOKEN")
    if not token:
        return LiteratureSearch(candidates)
    try:
        return LiteratureSearch(
            candidates, search_ads(token, transit_candidate=candidate_supported)
        )
    except AdsUnavailable as error:
        return LiteratureSearch(candidates, warnings=(str(error),))
