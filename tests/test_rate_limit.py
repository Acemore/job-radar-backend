from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.rate_limit import RateLimitMiddleware, SlidingWindow, get_client_address


def _build_test_client() -> TestClient:
    app = FastAPI()
    app.add_middleware(RateLimitMiddleware, limit=12, window_seconds=60)

    @app.get("/health")
    def health_check() -> dict[str, str]:
        return {"status": "OK"}

    @app.get("/api/vacancies")
    def get_all_vacancies() -> str:
        return "all vacancies are here"

    @app.get("/api/vacancies/export")
    def get_vacancies_export() -> str:
        return "vacancies export is here"

    return TestClient(app)


def test_sliding_window(monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr("src.rate_limit.time.monotonic", lambda: clock[0])

    sliding_window = SlidingWindow()

    assert (
        sliding_window.check(
            ("203.0.113.10", "bucket_name"), limit=2, window_seconds=60
        )
        is None
    )
    assert (
        sliding_window.check(
            ("203.0.113.10", "bucket_name"), limit=2, window_seconds=60
        )
        is None
    )

    clock[0] = 1025.0
    assert (
        sliding_window.check(
            ("203.0.113.10", "bucket_name"), limit=2, window_seconds=60
        )
        == 35
    )

    clock[0] = 1060.0
    assert (
        sliding_window.check(
            ("203.0.113.10", "bucket_name"), limit=2, window_seconds=60
        )
        is None
    )


def test_get_client_address():
    fake_request = SimpleNamespace(
        headers={"x-forwarded-for": "203.0.113.10, 203.0.113.11"},
        client=SimpleNamespace(host="some_host"),
    )
    assert get_client_address(fake_request) == "203.0.113.10"

    fake_request = SimpleNamespace(
        headers={"x-forwarded-for": ""},
        client=SimpleNamespace(host="some_host"),
    )
    assert get_client_address(fake_request) == "some_host"

    fake_request = SimpleNamespace(
        headers={"x-forwarded-for": "    "},
        client=SimpleNamespace(host="some_host"),
    )
    assert get_client_address(fake_request) == "some_host"

    fake_request = SimpleNamespace(
        headers={},
        client=SimpleNamespace(host="some_host"),
    )
    assert get_client_address(fake_request) == "some_host"

    fake_request = SimpleNamespace(headers={}, client=None)
    assert get_client_address(fake_request) == "unknown"


def test_rate_limit_bucket_isolated():
    client = _build_test_client()

    response = client.get(
        "/api/vacancies/export", headers={"X-Forwarded-For": "203.0.113.10"}
    )
    assert response.status_code == 200

    response = client.get(
        "/api/vacancies/export", headers={"X-Forwarded-For": "203.0.113.10"}
    )
    assert response.status_code == 429
    assert response.json() == {"detail": "Too Many Requests"}
    assert 1 <= int(response.headers["retry-after"]) <= 60

    response = client.get("/api/vacancies", headers={"X-Forwarded-For": "203.0.113.10"})
    assert response.status_code == 200


def test_rate_limit_bucket_isolated_by_forwarded_for():
    client = _build_test_client()

    client.get(
        "/api/vacancies/export",
        headers={"X-Forwarded-For": "203.0.113.10, 172.18.0.4"},
    )
    response = client.get(
        "/api/vacancies/export", headers={"X-Forwarded-For": "203.0.113.10, 10.0.0.1"}
    )
    assert response.status_code == 429

    response = client.get(
        "/api/vacancies/export", headers={"X-Forwarded-For": "203.0.113.11, 172.18.0.4"}
    )
    assert response.status_code == 200


def test_rate_limit_skips_health_endpoint():
    client = _build_test_client()

    for _ in range(15):
        response = client.get(
            "/health",
            headers={"X-Forwarded-For": "203.0.113.10"},
        )
        assert response.status_code == 200
