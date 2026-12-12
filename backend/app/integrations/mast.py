"""Resolve public Kepler long-cadence metadata before transferring a single FITS."""

import re
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

from astroquery.mast import Observations  # type: ignore[import-untyped]

from app.schemas.research import ArchiveProduct
from app.tools.data.light_curve import ScienceError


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
