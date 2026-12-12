"""Resolve public Kepler long-cadence metadata before transferring a single FITS."""

import json
import re
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

from astroquery.mast import Observations  # type: ignore[import-untyped]

from app.schemas.research import ArchiveProduct
from app.tools.data.light_curve import ScienceError


def target_ids() -> tuple[str, ...]:
    """Request only identifiers, excluding short cadence and pixel products."""
    limit = 500_000
    query = {
        "service": "Mast.Caom.Filtered",
        "params": {
            "columns": "target_name",
            "filters": [
                {"paramName": "obs_collection", "values": ["Kepler"]},
                {"paramName": "obs_id", "values": [], "freeText": "kplr%_lc_Q%"},
                {"paramName": "dataRights", "values": ["PUBLIC"]},
            ],
        },
        "format": "csv",
        "pagesize": limit,
        "page": 1,
    }
    data = urlencode({"request": json.dumps(query)}).encode()
    with urlopen("https://mast.stsci.edu/api/v0/invoke", data, timeout=180) as response:
        lines = response.read().decode("utf-8-sig").splitlines()
    rows = [line.strip() for line in lines if line.strip() and not line.startswith("#")]
    if not rows or rows[0] != "target_name" or len(rows) - 1 >= limit:
        raise ValueError("Unexpected or truncated MAST catalog")
    keys = set()
    for row in rows[1:]:
        if not re.fullmatch(r"kplr[0-9]{9}", row):
            raise ValueError("Invalid Kepler identifier")
        keys.add(int(row[4:]))
    if not keys or 0 in keys:
        raise ValueError("Invalid Kepler catalog")
    return tuple(str(number) for number in sorted(keys))


def select_product(target_id: str) -> ArchiveProduct | None:
    digits = target_id.removeprefix("KIC-").zfill(9)
    name = "kplr" + digits
    archive = Observations()
    archive.TIMEOUT = 30
    observations = archive.query_criteria(target_name=name, obs_collection="Kepler")
    if not len(observations):
        return None
    products = archive.get_product_list(observations)
    candidates = []
    for row in products:
        filename = str(row["productFilename"])
        if (
            not re.fullmatch(name + r"-[0-9]{13}_llc\.fits", filename)
            or str(row["productType"]).upper() != "SCIENCE"
            or str(row["dataRights"]).upper() != "PUBLIC"
        ):
            continue
        uri = str(row["dataURI"])
        if not uri.startswith("mast:KEPLER/") or not uri.endswith("/" + filename):
            continue
        try:
            size = int(str(row["size"]))
        except (KeyError, ValueError):
            size = 0
        candidates.append(
            ArchiveProduct(
                filename=filename, uri=uri, size_bytes=size if size > 0 else None
            )
        )
    # One quarter keeps BLS inside its validated grid. Prefer substantial coverage.
    return max(
        candidates, key=lambda item: (item.size_bytes or 0, item.filename), default=None
    )


def download(product: ArchiveProduct, path: Path) -> None:
    url = "https://mast.stsci.edu/api/v0.1/Download/file?" + urlencode(
        {"uri": product.uri}
    )
    changed = "MAST returned a different file size. Start again to check the download."
    with urlopen(url, timeout=60) as response, path.open("xb") as output:
        length = response.headers.get("Content-Length")
        if (
            length
            and product.size_bytes is not None
            and int(length) != product.size_bytes
        ):
            raise ScienceError("data_unavailable", changed)
        while chunk := response.read(65536):
            if (
                product.size_bytes is not None
                and output.tell() + len(chunk) > product.size_bytes
            ):
                raise ScienceError("data_unavailable", changed)
            output.write(chunk)
        if product.size_bytes is not None and output.tell() != product.size_bytes:
            raise ScienceError("data_unavailable", changed)
        if not output.tell() or (length and output.tell() != int(length)):
            raise ScienceError(
                "data_unavailable", "MAST returned an incomplete file. Try again."
            )
