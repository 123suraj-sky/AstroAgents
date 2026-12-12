"""End-to-end HTTP and WebSocket tests backed by PostgreSQL."""

import os
import subprocess
import sys
from dataclasses import replace
from pathlib import Path
from threading import Event
from uuid import uuid4

import psycopg
import pytest
from fastapi import WebSocketDisconnect
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.conninfo import make_conninfo

from app.agents import critic, data_scientist, literature_agent
from app.config.settings import Settings
from app.database.session import InvestigationStore
from app.main import create_app
from app.schemas.reports import Reference
from app.schemas.research import InvestigationRequest
from app.workflow import graph

ROOT = Path(__file__).resolve().parents[3]
TARGET = "KIC-11904148"
REQUEST = {
    "target_id": TARGET,
    "research_question": "Is there a periodic transit-like signal?",
}
API = "/api/investigations"


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.delenv("ASTROAGENTS_NASA_ADS_TOKEN", raising=False)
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
    calculate = data_scientist.calculate_periodogram

    def wait_for_subscription(curve):
        entered.set()
        assert release.wait(10)
        return calculate(curve)

    monkeypatch.setattr(data_scientist, "calculate_periodogram", wait_for_subscription)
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
                initial = [socket.receive_json() for _ in range(6)]
                assert [event["sequence"] for event in initial] == list(range(1, 7))
                assert [event["stage"] for event in initial] == [
                    "queued",
                    "research_manager",
                    "research_manager",
                    "load_data",
                    "load_data",
                    "periodogram",
                ]
                release.set()
                remaining = _drain(socket, last_sequence=6)
            assert [
                event["stage"]
                for event in remaining
                if not (event["workflow"] and event["workflow"]["tool"])
            ] == [
                "signal_analyst",
                "literature_agent",
                "hypothesis_agent",
                "critic",
                "report",
                "completed",
            ]
            assert [
                event["workflow"]["result_reference"]
                for event in remaining
                if (event["workflow"] and event["workflow"]["result_reference"])
            ] == [
                "#/tools/periodogram",
                "#/tools/transit_search",
                "#/tools/anomalies",
                "#/tools/signal_features",
                "#/report/literature_evidence",
                "#/report/citation_checks",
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
            series = tools["light_curve"]
            assert series["source_sha256"] == report["dataset"]["curve_sha256"]
            assert len(series["time_bkjd"]) == len(series["normalized_flux"]) == 4309
            assert series["time_bkjd"][0] == report["dataset"]["time_start"]
            assert series["time_bkjd"][-1] == report["dataset"]["time_end"]
            assert (
                report["dataset"]["curve_sha256"]
                == tools["periodogram"]["method"]["source_sha256"]
            )
            evidence = report["literature_evidence"][0]
            assert evidence["claim_links"] == ["observing_window"]
            assert evidence["support_scope"] == "methodology"
            assert evidence["source_location"]
            assert report["citation_checks"][0]["status"] == "verified"
            assert (
                report["observed_signals"][0]["value_reference"]
                == "#/tools/periodogram/best_period_days"
            )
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
        with restarted.websocket_connect(location + "/events?after=6") as socket:
            assert _drain(socket, last_sequence=6) == remaining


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
    assert [event["status"] for event in events[:4]] == [
        "queued",
        "running",
        "queued",
        "running",
    ]
    assert events[-1]["status"] == "failed"
    assert events[2]["message"] == "Requeued after worker interruption"


def test_storage_unconfigured():
    with TestClient(create_app(Settings(None, ROOT))) as client:
        response = client.post(API, json=REQUEST)
        assert response.status_code == 503
        assert response.json()["code"] == "data_unavailable"


@pytest.mark.parametrize("repeat_request", [False, True])
def test_injected_transit_critic_loop(
    settings, prepared_target, monkeypatch, repeat_request
):
    # Only one neutral CSV is copied into the API's configured data root.
    pair = settings.light_curve_dir.parent / f"{settings.light_curve_dir.name}_pair"
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/build_kepler_benchmark.py"),
            "--output",
            str(pair),
        ],
        check=True,
    )
    prepared_target.write_bytes(
        (pair / "inputs/KDR25-002/light_curve.csv").read_bytes()
    )
    if repeat_request:
        review = critic.critique

        def request_again(hypotheses, diagnostic):
            return review(hypotheses, None)

        monkeypatch.setattr(critic, "critique", request_again)

    with TestClient(create_app(settings)) as client:
        response = client.post(API, json=REQUEST)
        assert response.status_code == 202
        location = response.headers["Location"]
        with client.websocket_connect(location + "/events") as socket:
            events = _drain(socket)
        assert events[-1]["status"] == "completed"
        result = client.get(location + "/result")
        assert result.status_code == 200
        body = result.json()

    calls = [
        event["workflow"]
        for event in events
        if (event["workflow"] and event["workflow"]["tool"] == "compare_odd_even_depth")
    ]
    assert [
        (call["agent"], call["iteration"], call["result_reference"]) for call in calls
    ] == [
        ("data_scientist", 1, None),
        ("data_scientist", 1, "#/tools/odd_even_depth"),
    ]
    assert [
        event["workflow"]["iteration"] for event in events if event["stage"] == "critic"
    ] == [0, 0, 1] + ([1] if repeat_request else [])
    report, tools = body["report"], body["tools"]
    assert tools["transit_search"]["candidate_supported"] is True
    assert tools["light_curve"]["source_sha256"] == report["dataset"]["curve_sha256"]
    assert abs(tools["transit_search"]["best_fit"]["period_days"] - 3.41) < 0.017
    diagnostic = tools["odd_even_depth"]
    assert diagnostic["odd_events"] >= 2 and diagnostic["even_events"] >= 2
    assert diagnostic["absolute_difference_snr"] < 3
    observation = next(
        item
        for item in report["observed_signals"]
        if item["observation_id"] == "odd_even_depth_difference"
    )
    assert observation["value"] == diagnostic["even_minus_odd_depth"]
    assert observation["uncertainty"] == diagnostic["difference_error"]
    assert {item["reference_id"] for item in report["literature_evidence"]} == {
        "kepler_dv_odd_even",
        "bls_kovacs",
        "kepler_dv_twicken",
    }
    assert {check["status"] for check in report["citation_checks"]} == {"verified"}
    assert all(
        item["support_scope"] == "methodology" for item in report["literature_evidence"]
    )
    assert len(report["candidate_hypotheses"]) == 2
    assert report["additional_analysis"][0]["status"] == "completed"
    assert (
        report["additional_analysis"][0]["result_reference"] == "#/tools/odd_even_depth"
    )
    if repeat_request:
        assert [entry["status"] for entry in report["additional_analysis"]] == [
            "completed",
            "blocked",
        ]
        assert report["critic_findings"][0]["disposition"] == "blocked"
    else:
        assert len(report["additional_analysis"]) == 1
        assert report["critic_findings"][0]["disposition"] == "checked"


def test_unverified_citation_is_flagged_without_publishing_its_claim(
    settings,
    prepared_target,
    monkeypatch,
):
    retrieve = literature_agent.retrieve_literature

    def with_forged_citation(supported):
        search = retrieve(supported)
        candidate = search.candidates[0]
        forged = candidate.evidence.model_copy(
            update={"statement": "The target has a confirmed planet."}
        )
        lead = Reference(
            reference_id="ads:2024AJ....167...23A",
            title="Example indexed lead",
            source_identifier="2024AJ....167...23A",
            bibcode="2024AJ....167...23A",
            provider="nasa_ads",
            publication_year=2024,
        )
        return replace(
            search, candidates=(replace(candidate, evidence=forged),), leads=(lead,)
        )

    monkeypatch.setattr(literature_agent, "retrieve_literature", with_forged_citation)
    with TestClient(create_app(settings)) as client:
        run = client.post(API, json=REQUEST)
        location = run.headers["Location"]
        with client.websocket_connect(location + "/events") as socket:
            events = _drain(socket)
        assert events[-1]["status"] == "completed"
        report = client.get(location + "/result").json()["report"]

    assert report["literature_evidence"] == []
    assert [check["status"] for check in report["citation_checks"]] == [
        "rejected",
        "metadata_only",
    ]
    assert report["citation_checks"][0]["reference_id"] == "lomb_scargle_vanderplas"
    assert any(
        "excluded" in item["rationale"]
        for item in report["uncertainties_and_limitations"]
    )
    assert any(ref["provider"] == "nasa_ads" for ref in report["references"])
    assert "confirmed planet" not in str(report)


@pytest.mark.parametrize("corruption", ["number", "interpretation"])
def test_unsupported_scientific_report_is_blocked(
    settings, prepared_target, monkeypatch, corruption
):
    build = graph.build_report

    def corrupt_report(status, dataset, tools):
        report = build(status, dataset, tools)
        report.observed_signals[0].value *= 2
        return report

    interpret_signal = graph.signal_analyst.interpret_signal

    def overstate_interpretation(supported):
        interpretation = interpret_signal(supported)
        return interpretation.model_copy(
            update={"statement": "The observed dips confirm a planet."}
        )

    if corruption == "number":
        monkeypatch.setattr(graph, "build_report", corrupt_report)
    else:
        monkeypatch.setattr(
            graph.signal_analyst, "interpret_signal", overstate_interpretation
        )
    with TestClient(create_app(settings)) as client:
        run = client.post(API, json=REQUEST)
        location = run.headers["Location"]
        with client.websocket_connect(location + "/events") as socket:
            events = _drain(socket)
        assert events[-1]["status"] == "failed"
        result = client.get(location + "/result")
        assert result.status_code == 409
        assert result.json()["stage"] == "report"
        assert "Scientific validation blocked" in result.json()["message"]


def test_archive_approval_download_and_reuse(settings, monkeypatch):
    from app.integrations import mast
    from app.schemas.research import ArchiveProduct

    cache = settings.light_curve_dir / "cache"
    settings = replace(settings, download_dir=cache, confirmation_bytes=1)
    source = (
        ROOT / "evaluation/benchmarks/kepler_dr25/kplr011904148-2011177032512_llc.fits"
    )
    product = ArchiveProduct(
        filename=source.name,
        uri="mast:KEPLER/url/" + source.name,
        size_bytes=source.stat().st_size,
    )
    monkeypatch.setattr(mast, "select_product", lambda _: product)
    downloads = []

    def transfer(selected, path):
        downloads.append(selected)
        path.write_bytes(source.read_bytes())

    monkeypatch.setattr(mast, "download", transfer)
    with TestClient(create_app(settings)) as client:
        for query in ("", "?confirm_download=wrong"):
            prompt = client.post(API + query, json=REQUEST)
            assert prompt.status_code == 409
            assert prompt.json()["product"]["size_bytes"] == 506880
            assert not downloads and not cache.exists()
        accepted = client.post(
            API,
            params={"confirm_download": prompt.json()["confirmation"]},
            json=REQUEST,
        )
        assert accepted.status_code == 202
        location = accepted.headers["Location"]
        with client.websocket_connect(location + "/events") as socket:
            events = _drain(socket)
        assert [event["stage"] for event in events[2:4]] == ["download", "prepare"]
        assert events[-1]["status"] == "completed"
        assert (
            client.get(location + "/result").json()["report"]["dataset"]["cadences"]
            == 4309
        )
        monkeypatch.setattr(
            mast, "select_product", lambda _: pytest.fail("Unexpected network lookup")
        )
        again = client.post(API, json=REQUEST)
        with client.websocket_connect(again.headers["Location"] + "/events") as socket:
            assert _drain(socket)[-1]["status"] == "completed"
        assert downloads == [product]
