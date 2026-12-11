"""End-to-end HTTP and WebSocket tests backed by PostgreSQL."""

import os
import subprocess
import sys
from pathlib import Path
from threading import Event
from uuid import uuid4

import psycopg
import pytest
from fastapi import WebSocketDisconnect
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.conninfo import make_conninfo

from app.config.settings import Settings
from app.database.session import InvestigationStore
from app.main import create_app
from app.schemas.research import InvestigationRequest
from app.services import research_service

ROOT = Path(__file__).resolve().parents[3]
TARGET = "KIC-11904148"
REQUEST = {
    "target_id": TARGET,
    "research_question": "Is there a periodic transit-like signal?",
}
API = "/api/investigations"


@pytest.fixture
def settings(tmp_path):
    url = os.getenv("ASTROAGENTS_TEST_DATABASE_URL")
    if not url:
        pytest.skip(
            "Set ASTROAGENTS_TEST_DATABASE_URL to run PostgreSQL integration tests."
        )
    schema = "test_" + uuid4().hex
    identifier = sql.Identifier(schema)
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute(sql.SQL("CREATE SCHEMA {}").format(identifier))
        try:
            yield Settings(
                make_conninfo(url, options=f"-c search_path={schema}"), tmp_path
            )
        finally:
            conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(identifier))


@pytest.fixture
def prepared_target(settings):
    path = settings.light_curve_dir / TARGET / "light_curve.csv"
    fixture = (
        ROOT
        / "evaluation"
        / "benchmarks"
        / "kepler_dr25"
        / "kplr011904148-2011177032512_llc.fits"
    )
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/prepare_dataset.py"),
            str(fixture),
            "--output",
            str(path),
        ],
        check=True,
    )
    return path


def _drain(socket, last_sequence=0):
    received = []
    while True:
        try:
            event = socket.receive_json()
        except WebSocketDisconnect as error:
            assert error.code == 1000
            return received
        last_sequence += 1
        assert event["sequence"] == last_sequence
        received.append(event)


def test_live_flow_and_result_survives_restart(settings, prepared_target, monkeypatch):
    release = Event()
    entered = Event()
    calculate = research_service.calculate_periodogram

    def wait_for_subscription(curve):
        entered.set()
        assert release.wait(10)
        return calculate(curve)

    monkeypatch.setattr(
        research_service, "calculate_periodogram", wait_for_subscription
    )
    with TestClient(create_app(settings)) as client:
        try:
            response = client.post(API, json={**REQUEST, "target_id": TARGET.lower()})
            assert response.status_code == 202
            status = response.json()
            investigation_id = status["investigation_id"]
            assert status["status"] == "queued"
            assert status["request"] == REQUEST
            location = response.headers["Location"]
            assert entered.wait(10)
            running = client.get(location).json()
            assert running["status"] == "running"
            assert running["stage"] == "periodogram"
            pending = client.get(location + "/result")
            assert pending.status_code == 409
            assert pending.json()["code"] == "result_pending"
            with client.websocket_connect(location + "/events") as socket:
                initial = [socket.receive_json() for _ in range(3)]
                assert [event["sequence"] for event in initial] == [1, 2, 3]
                assert [event["stage"] for event in initial] == [
                    "queued",
                    "load_data",
                    "periodogram",
                ]
                release.set()
                remaining = _drain(socket, last_sequence=3)
            assert [event["stage"] for event in remaining] == [
                "transit_search",
                "anomalies",
                "signal_features",
                "report",
                "completed",
            ]
            assert all(
                event["investigation_id"] == investigation_id
                for event in initial + remaining
            )

            result = client.get(location + "/result")
            assert result.status_code == 200
            data = result.json()
            report, tools = data["report"], data["tools"]
            assert report["investigation_id"] == investigation_id
            assert report["research_question"] == REQUEST["research_question"]
            assert report["dataset"]["cadences"] == 4309
            assert report["dataset"]["products"][0]["quarter"] == 9
            assert (
                report["dataset"]["curve_sha256"]
                == tools["periodogram"]["method"]["source_sha256"]
            )
            assert report["literature_evidence"] == []
            assert (
                report["observed_signals"][0]["value"]
                == tools["periodogram"]["best_period_days"]
            )
            assert tools["transit_search"]["candidate_supported"] is False
        finally:
            release.set()

    with TestClient(create_app(settings)) as restarted:
        assert restarted.get(location).json()["status"] == "completed"
        assert restarted.get(location + "/result").json() == data
        with restarted.websocket_connect(location + "/events?after=3") as socket:
            assert _drain(socket, last_sequence=3) == remaining


def test_invalid_missing_and_failed_investigations(settings):
    with TestClient(create_app(settings)) as client:
        invalid = client.post(API, json={**REQUEST, "target_id": "../private"})
        assert invalid.status_code == 422
        assert invalid.json()["code"] == "invalid_request"
        missing = f"{API}/{uuid4()}"
        assert client.get(missing).status_code == 404
        assert (
            client.get(missing + "/result").json()["code"] == "investigation_not_found"
        )
        with client.websocket_connect(missing + "/events") as socket:
            with pytest.raises(WebSocketDisconnect) as closed:
                socket.receive_json()
            assert closed.value.code == 4404
        response = client.post(API, json=REQUEST)
        location = response.headers["Location"]
        with client.websocket_connect(location + "/events") as socket:
            events = _drain(socket)
        assert events[-1]["status"] == "failed"
        assert client.get(location).json()["failure"]["code"] == "target_not_found"
        result = client.get(location + "/result")
        assert result.status_code == 409
        assert result.json() == events[-1]["failure"]


def test_worker_recovers_interrupted_run(settings):
    store = InvestigationStore(settings.database_url)
    store.initialize()
    created = store.create(InvestigationRequest.model_validate(REQUEST))
    with store.connect() as conn:
        claimed = store.claim(conn)
        assert claimed.status == "running"
    with TestClient(create_app(settings)) as client:
        with client.websocket_connect(
            f"{API}/{created.investigation_id}/events"
        ) as socket:
            events = _drain(socket)
    assert [event["status"] for event in events] == [
        "queued",
        "running",
        "queued",
        "running",
        "failed",
    ]
    assert events[2]["message"] == "Requeued after worker interruption"


def test_storage_unconfigured():
    with TestClient(create_app(Settings(None, ROOT))) as client:
        response = client.post(API, json=REQUEST)
        assert response.status_code == 503
        assert response.json()["code"] == "data_unavailable"
