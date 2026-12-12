"""Exercise the metadata-only browser with no archive or database dependency."""

import json
from io import BytesIO
from unittest.mock import Mock
from urllib.parse import parse_qs

import pytest
from fastapi.testclient import TestClient

from app.config.settings import Settings
from app.integrations import mast
from app.main import create_app
from app.services.targets import TargetIndex


def test_metadata_only_filter_and_unique_kics(monkeypatch):
    lookup = Mock(
        return_value=BytesIO(
            b"#Target Name\ntarget_name\nkplr011904151\nkplr000000023\nkplr011904151\n"
        )
    )
    monkeypatch.setattr(mast, "urlopen", lookup)
    assert mast.target_ids() == ("23", "11904151")
    url, body = lookup.call_args.args
    assert url == "https://mast.stsci.edu/api/v0/invoke"
    query = json.loads(parse_qs(body.decode())["request"][0])
    assert query["params"]["columns"] == "target_name"
    assert {f["paramName"] for f in query["params"]["filters"]} == {
        "obs_collection",
        "obs_id",
        "dataRights",
    }


@pytest.mark.parametrize(
    "raw",
    [b'{"status":"ERROR"}', b"target_name\n", b"target_name\nkplr011904151\ninvalid"],
)
def test_bad_archive_response_is_not_a_catalog(monkeypatch, raw):
    monkeypatch.setattr(mast, "urlopen", Mock(return_value=BytesIO(raw)))
    with pytest.raises(ValueError):
        mast.target_ids()


def test_pages_filter_selection_and_saved_fallback(monkeypatch, tmp_path):
    settings = Settings(None, tmp_path / "demo", tmp_path / "cache")
    ids = tuple(map(str, range(100, 113)))
    lookup = Mock(return_value=ids)
    monkeypatch.setattr(mast, "target_ids", lookup)
    monkeypatch.setattr(
        mast, "download", lambda *_: pytest.fail("Unexpected FITS download")
    )
    for root, number in (
        (settings.light_curve_dir, "101"),
        (settings.download_dir, "111"),
    ):
        directory = root / f"KIC-{number}"
        directory.mkdir(parents=True)
        for name in ("light_curve.csv", "light_curve.metadata.json"):
            (directory / name).touch()

    with TestClient(create_app(settings)) as client:
        lookup.assert_not_called()
        assert client.get("/api/targets").json()["updating"]
        first = client.get("/api/targets").json()
        assert first["total"] == 13 and len(first["items"]) == 10
        assert first["items"][0] == {"target_id": "KIC-100", "prepared": False}
        assert first["items"][1]["prepared"]
        assert len(client.get("/api/targets?page=2").json()["items"]) == 3
        assert client.get("/api/targets?prefix=11").json()["matched"] == 3
        assert client.get("/api/targets?prefix=9").json()["matched"] == 0
        assert client.get("/api/targets?prefix=ABC").status_code == 422
        assert client.get("/api/targets?page=0").status_code == 422
        assert client.get("/api/targets?local=true").json()["matched"] == 2
        lookup.assert_called_once()

    with TestClient(create_app(settings)) as client:
        assert client.get("/api/targets").json() == first
        lookup.assert_called_once()
        lookup.side_effect = TimeoutError()
        assert client.get("/api/targets?refresh=true").json()["updating"]
        stale = client.get("/api/targets").json()
        assert (
            stale["items"] == first["items"]
            and stale["warning"]
            and not stale["updating"]
        )
        lookup.side_effect = None
        lookup.return_value = ("42",)
        client.get("/api/targets?refresh=true")
        assert client.get("/api/targets").json()["items"][0]["target_id"] == "KIC-42"


def test_coalesce_concurrent_requests_and_retry(monkeypatch, tmp_path):
    index = TargetIndex(Settings(None, tmp_path))
    jobs = []
    monkeypatch.setattr(mast, "target_ids", Mock(side_effect=TimeoutError()))
    for refresh in (False, True, False):
        assert index.browse("", 1, False, refresh, jobs.append).updating
    assert len(jobs) == 1
    jobs.pop()()
    failed = index.browse("", 1, False, False, jobs.append)
    assert failed.warning and not failed.updating and not jobs
    assert index.browse("", 1, False, True, jobs.append).updating
