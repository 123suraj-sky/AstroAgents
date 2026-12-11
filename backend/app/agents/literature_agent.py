"""Select relevant curated evidence based on the observed signal class."""

from app.schemas.reports import Evidence, Reference
from app.tools.literature.kepler import lookup_method_reference


def get_transit_method_evidence() -> tuple[list[Evidence], list[Reference]]:
    evidence, reference = lookup_method_reference()
    return [evidence], [reference]
