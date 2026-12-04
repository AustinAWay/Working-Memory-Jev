import asyncio
import importlib

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def server(monkeypatch):
    module = importlib.import_module("backend.server")
    monkeypatch.setattr(module, "get_api_key", lambda: "private-test-key")
    monkeypatch.setattr(module, "parser_ready", lambda: True)
    return module


@pytest.fixture
def client(server):
    with TestClient(server.app, base_url="http://127.0.0.1:8765") as http:
        yield http


def payload(**updates):
    return {"passage": "Water flows downhill.", "goal": "Understand direction.",
            "known_concepts": "water", "presentation": "visible", "capacity": 4, **updates}


def test_health_exposes_readiness_without_credentials(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["key_configured"] is True
    assert "private-test-key" not in response.text


@pytest.mark.parametrize("change", [{"passage": "  "}, {"passage": "a" * 6001},
                                   {"capacity": 0}, {"capacity": 13}, {"capacity": True},
                                   {"presentation": "unknown"}, {"extra_key": "oops"}])
def test_invalid_inputs_do_not_reach_analysis(server, client, monkeypatch, change):
    async def should_not_run(*args):
        pytest.fail("invalid input reached paid API work")
    monkeypatch.setattr(server, "run_analysis", should_not_run)
    response = client.post("/api/analyze", json=payload(**change))
    assert response.status_code == 422
    assert response.json()["error"]["message"]


def test_cross_origin_post_is_rejected(client):
    response = client.post("/api/analyze", json=payload(), headers={"Origin": "https://example.com"})
    assert response.status_code == 403


def test_dns_rebinding_host_is_rejected(client):
    assert client.get("/api/health", headers={"Host": "attacker.example:8765"}).status_code == 400


def test_form_post_is_rejected(client):
    response = client.post("/api/analyze", data={"passage": "hello"})
    assert response.status_code == 415


def test_body_size_is_bounded(client):
    response = client.post("/api/analyze", content=b" " * 40001, headers={"Content-Type": "application/json"})
    assert response.status_code == 413


def test_excessively_nested_json_is_rejected_before_analysis(server, client, monkeypatch):
    async def should_not_run(*args):
        pytest.fail("malformed JSON reached paid API work")

    monkeypatch.setattr(server, "run_analysis", should_not_run)
    response = client.post("/api/analyze", content=b"[" * 10000 + b"0" + b"]" * 10000,
                           headers={"Content-Type": "application/json"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_input"


def test_valid_result_passes_through(server, client, monkeypatch):
    async def analyze(data, key):
        assert key == "private-test-key"
        assert data["passage"] == "Water flows downhill."
        return {"id": "analysis-test", "segments": [], "meta": {"unvalidated": True}}
    monkeypatch.setattr(server, "run_analysis", analyze)
    response = client.post("/api/analyze", json=payload(), headers={"Origin": "http://127.0.0.1:8765"})
    assert response.status_code == 200
    assert response.json()["id"] == "analysis-test"
    assert response.headers["Cache-Control"] == "no-store"


def test_missing_key_is_clear(server, client, monkeypatch):
    monkeypatch.setattr(server, "get_api_key", lambda: "")
    response = client.post("/api/analyze", json=payload())
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "missing_key"


def test_unexpected_error_does_not_leak_provider_or_passage(server, client, monkeypatch):
    async def fail(*args):
        raise RuntimeError("private-test-key sensitive passage")
    monkeypatch.setattr(server, "run_analysis", fail)
    response = client.post("/api/analyze", json=payload())
    assert response.status_code == 500
    assert "private-test-key" not in response.text
    assert "sensitive passage" not in response.text


def test_overall_deadline_cancels_work(server, client, monkeypatch):
    state = {"cancelled": False}
    async def slow(*args):
        try:
            await asyncio.sleep(3)
        except asyncio.CancelledError:
            state["cancelled"] = True
            raise
    monkeypatch.setattr(server, "run_analysis", slow)
    monkeypatch.setattr(server, "ANALYSIS_TIMEOUT", .03)
    response = client.post("/api/analyze", json=payload())
    assert response.status_code == 504
    assert state["cancelled"]


def test_private_paths_are_not_served(client):
    for path in ["/.env", "/backend/server.py", "/../work/passage.env", "/docs/design-concept.png"]:
        assert client.get(path).status_code == 404


def test_six_slots_rejected_before_paid_work(server, client, monkeypatch):
    calls = []
    async def analyze(*args):
        calls.append(True)
        return {'id': 'unexpected'}
    monkeypatch.setattr(server, 'run_analysis', analyze)
    response = client.post('/api/analyze', json=payload(capacity=6))
    assert response.status_code == 422
    assert '1–5 slots' in response.json()['error']['message']
    assert calls == []


@pytest.mark.parametrize('capacity', [1, 5])
def test_http_slot_endpoints_are_accepted(server, client, monkeypatch, capacity):
    seen = []
    async def analyze(data, key):
        seen.append(data['capacity'])
        return {'id': 'accepted'}
    monkeypatch.setattr(server, 'run_analysis', analyze)
    response = client.post('/api/analyze', json=payload(capacity=capacity))
    assert response.status_code == 200
    assert seen == [capacity]


@pytest.mark.parametrize('grade', [1, 6, 12, None])
def test_reading_grade_reaches_analysis_with_six_as_the_default(server, client, monkeypatch, grade):
    seen = []
    async def analyze(data, key):
        seen.append(data.get('reading_grade'))
        return {'id': 'accepted'}
    monkeypatch.setattr(server, 'run_analysis', analyze)
    request = payload() if grade is None else payload(reading_grade=grade)
    response = client.post('/api/analyze', json=request)
    assert response.status_code == 200
    assert seen == [6 if grade is None else grade]


@pytest.mark.parametrize('grade', [0, 13, True, '6', 6.5])
def test_invalid_reading_grade_is_rejected_before_paid_work(server, client, monkeypatch, grade):
    async def should_not_run(*args):
        pytest.fail('invalid reading grade reached paid API work')
    monkeypatch.setattr(server, 'run_analysis', should_not_run)
    response = client.post('/api/analyze', json=payload(reading_grade=grade))
    assert response.status_code == 422
