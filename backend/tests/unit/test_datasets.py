from io import BytesIO
from unittest.mock import Mock

import pytest

from app.agents.data_scientist import TargetUnavailable
from app.config.settings import Settings
from app.integrations import mast
from app.schemas.research import ArchiveProduct, DownloadPrompt
from app.services.datasets import plan, resolve
from app.tools.data.light_curve import ScienceError

TARGET = "KIC-11904151"
NAME = "kplr011904151-2013011073258_llc.fits"
PRODUCT = ArchiveProduct(
    filename=NAME, uri="mast:KEPLER/url/" + NAME, size_bytes=506880
)


def test_public_quarter_and_target_filter(monkeypatch):
    archive = Mock()
    archive.query_criteria.return_value = [1]
    row = dict(
        productFilename=NAME,
        productType="SCIENCE",
        dataRights="PUBLIC",
        dataURI=PRODUCT.uri,
        size=506880,
    )
    archive.get_product_list.return_value = [
        row,
        dict(row, size=1),
        dict(row, dataRights="PRIVATE", size=999999),
        dict(row, productType="AUXILIARY", size=999999),
    ]
    monkeypatch.setattr(mast, "Observations", lambda: archive)
    assert mast.select_product(TARGET) == PRODUCT
    assert mast.select_product("KIC-42") is None
    row.pop("size")
    archive.get_product_list.return_value = [row]
    assert mast.select_product(TARGET).size_bytes is None


@pytest.mark.parametrize(
    "size,prompt", [(5000000, False), (5000001, True), (None, True)]
)
def test_consent_bound_to_product_size(monkeypatch, tmp_path, size, prompt):
    settings = Settings(None, tmp_path, tmp_path / "cache")
    product = PRODUCT.model_copy(update={"size_bytes": size})
    monkeypatch.setattr(mast, "select_product", lambda _: product)
    result = plan(settings, TARGET, None)
    if prompt:
        assert isinstance(result, DownloadPrompt)
        assert plan(settings, TARGET, result.confirmation) == product
        product = product.model_copy(update={"size_bytes": 6000000})
        assert isinstance(plan(settings, TARGET, result.confirmation), DownloadPrompt)
    else:
        assert result == product
    assert not settings.download_dir.exists()


def test_lookup_errors_do_not_queue_data(monkeypatch, tmp_path):
    settings = Settings(None, tmp_path, tmp_path / "cache")
    monkeypatch.setattr(mast, "select_product", lambda _: None)
    with pytest.raises(TargetUnavailable):
        plan(settings, TARGET, None)
    monkeypatch.setattr(mast, "select_product", Mock(side_effect=TimeoutError))
    with pytest.raises(ScienceError, match="retry"):
        plan(settings, TARGET, None)


@pytest.mark.parametrize(
    "length,content",
    [(None, b"abc"), (None, b"abcde"), ("5", b"abcde"), ("4", b"bad!")],
)
def test_failed_transfers_never_publish(monkeypatch, tmp_path, length, content):
    settings = Settings(None, tmp_path, tmp_path / "cache")
    response = BytesIO(content)
    response.headers = {"Content-Length": length}
    monkeypatch.setattr(mast, "urlopen", lambda *args, **kwargs: response)
    with pytest.raises(ScienceError):
        resolve(
            settings,
            TARGET,
            PRODUCT.model_copy(update={"size_bytes": 4}),
            lambda *_: None,
        )
    assert not list(settings.download_dir.iterdir())
