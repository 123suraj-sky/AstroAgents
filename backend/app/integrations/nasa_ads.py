"""Bounded metadata search against the authenticated NASA ADS API."""

import json
import re
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from pydantic import BaseModel, Field, ValidationError

from app.schemas.reports import Reference

SEARCH_URL = "https://api.adsabs.harvard.edu/v1/search/query"
MAX_ROWS = 5
MAX_RESPONSE_BYTES = 128 * 1024
BIBCODE = re.compile(r"[0-9]{4}[A-Za-z0-9.&]{15}", re.ASCII)
DOI = re.compile(r"10\.[0-9]{4,9}/[-._;()/:A-Z0-9]+", re.IGNORECASE | re.ASCII)


class AdsUnavailable(Exception):
    pass


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class _AdsDocument(BaseModel):
    bibcode: str = Field(min_length=19, max_length=19)
    title: list[str] = Field(min_length=1, max_length=4)
    author: list[str] = Field(default_factory=list, max_length=500)
    doi: list[str] = Field(default_factory=list, max_length=12)
    year: int | None = Field(default=None, ge=1600, le=2200)


def search_ads(token: str, *, transit_candidate: bool) -> tuple[Reference, ...]:
    query = (
        'abs:"Kepler" AND (abs:"eclipsing binary" OR abs:"transit vetting")'
        if transit_candidate
        else 'abs:"Kepler" AND abs:"Lomb-Scargle"'
    )
    params = urlencode(
        {
            "q": query,
            "fl": "bibcode,title,author,doi,year",
            "rows": MAX_ROWS,
            "sort": "score desc",
        }
    )
    request = Request(
        f"{SEARCH_URL}?{params}", headers={"Authorization": f"Bearer {token}"}
    )
    try:
        with build_opener(_NoRedirect()).open(request, timeout=5) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise AdsUnavailable(
                "NASA ADS response exceeded the configured size limit."
            )
        docs = json.loads(raw)["response"]["docs"]
        if not isinstance(docs, list):
            raise TypeError("ADS docs must be an array")
    except HTTPError as error:
        error.close()
        raise AdsUnavailable(
            f"NASA ADS rejected the search (HTTP {error.code})."
        ) from error
    except (URLError, OSError, ValueError, KeyError, TypeError) as error:
        raise AdsUnavailable(
            "NASA ADS search did not return usable metadata."
        ) from error

    results = []
    for item in docs[:MAX_ROWS]:
        try:
            document = _AdsDocument.model_validate(item)
        except ValidationError:
            continue
        title = document.title[0].strip()
        if not BIBCODE.fullmatch(document.bibcode) or not title or len(title) > 500:
            continue
        doi = next((value for value in document.doi if DOI.fullmatch(value)), None)
        results.append(
            Reference(
                reference_id=f"ads:{document.bibcode}",
                provider="nasa_ads",
                title=title,
                source_identifier=document.bibcode,
                bibcode=document.bibcode,
                doi=doi,
                publication_year=document.year,
                authors=[name[:160] for name in document.author[:10]],
                authors_complete=len(document.author) <= 10
                if document.author
                else None,
                url=f"https://ui.adsabs.harvard.edu/abs/{quote(document.bibcode, safe='')}/abstract",
            )
        )
    return tuple(results)
