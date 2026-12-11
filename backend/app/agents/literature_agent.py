"""Select a literature search profile from the measured signal classification."""

from app.rag.evidence import LiteratureSearch
from app.tools.literature.kepler import search_literature


def retrieve_literature(candidate_supported: bool) -> LiteratureSearch:
    return search_literature(candidate_supported)
