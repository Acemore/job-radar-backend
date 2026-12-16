import pytest

from src.config import settings


@pytest.mark.parametrize("route", ["/docs", "/redoc", "/openapi.json"])
def test_docs_open_when_credentials_unset(route, client, monkeypatch):
    monkeypatch.setattr(settings, "DOCS_USERNAME", None)
    monkeypatch.setattr(settings, "DOCS_PASSWORD", None)

    response = client.get(route)

    assert response.status_code == 200


@pytest.mark.parametrize("route", ["/docs", "/redoc", "/openapi.json"])
@pytest.mark.parametrize(
    "auth",
    [
        None,
        ("valid_username", "invalid_password"),
        ("invalid_username", "valid_password"),
    ],
)
def test_docs_unauthorized_when_credentials_set(route, auth, client, monkeypatch):
    monkeypatch.setattr(settings, "DOCS_USERNAME", "valid_username")
    monkeypatch.setattr(settings, "DOCS_PASSWORD", "valid_password")

    parametrized_route_response = client.get(route, auth=auth)

    assert parametrized_route_response.status_code == 401
    assert "Basic" in parametrized_route_response.headers["www-authenticate"]

    health_route_response = client.get("/health")

    assert health_route_response.status_code == 200


@pytest.mark.parametrize("route", ["/docs", "/redoc", "/openapi.json"])
def test_docs_authorized_with_valid_credentials(route, client, monkeypatch):
    monkeypatch.setattr(settings, "DOCS_USERNAME", "valid_login")
    monkeypatch.setattr(settings, "DOCS_PASSWORD", "valid_password")

    response = client.get(route, auth=(settings.DOCS_USERNAME, settings.DOCS_PASSWORD))

    assert response.status_code == 200
