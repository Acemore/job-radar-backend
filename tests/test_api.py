from collections.abc import AsyncGenerator
from pathlib import Path
from tempfile import NamedTemporaryFile
from unittest.mock import AsyncMock

import pytest
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from structlog.testing import capture_logs

from src.api import app
from src.database import get_session
from src.repositories.vacancy import VacancyRepository
from src.schemas.vacancy import VacancyDTO


def test_health_endpoint_success(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/json"
    assert response.json() == {"status": "OK", "database": "connected"}


def test_health_endpoint_db_unavailable(client):
    async def override_get_session() -> AsyncGenerator[AsyncSession, None]:
        mock_session = AsyncMock()
        mock_session.execute.side_effect = SQLAlchemyError("DB connection failed")

        yield mock_session

    app.dependency_overrides[get_session] = override_get_session

    try:
        with capture_logs() as cap_logs:
            response = client.get("/health")

            assert any(
                cap_log.get("event") == "health_check_db_failed"
                and cap_log.get("log_level") == "error"
                for cap_log in cap_logs
            )

        assert response.status_code == 503
        assert response.headers["content-type"] == "application/json"
        assert response.json() == {
            "status": "Service Unavailable",
            "database": "disconnected",
        }
    finally:
        app.dependency_overrides.clear()


def test_get_vacancies_endpoint(client, seed_vacancies):
    response = client.get("/api/vacancies")

    assert response.status_code == 200

    db_vacancies = response.json()

    assert len(db_vacancies) == 2

    vacancies_by_link = {vacancy["link"]: vacancy for vacancy in db_vacancies}

    assert vacancies_by_link["https://habr.com"]["title"] == "Python Developer"
    assert vacancies_by_link["https://habr.com"]["company_name"] == "Google"
    assert vacancies_by_link["https://habr.com"]["salary"] == "150000"

    assert vacancies_by_link["https://hh.ru"]["title"] == "FastAPI Engineer"
    assert vacancies_by_link["https://hh.ru"]["company_name"] == "Yandex"
    assert vacancies_by_link["https://hh.ru"]["salary"] == "200000"


def test_get_vacancies_analytics_without_rur_salaries(client, seed_vacancies):
    response = client.get("/api/vacancies/analytics")

    assert response.status_code == 200

    analytics = response.json()

    assert analytics["total_vacancies"] == 2
    assert analytics["vacancies_with_salary"] == 0
    assert analytics["min_salary"] is None
    assert analytics["max_salary"] is None
    assert analytics["avg_salary"] is None


async def test_get_vacancies_analytics_with_valid_rur_salaries(client, db_session):
    repo = VacancyRepository(db_session)

    vacancies = [
        VacancyDTO(
            title="Backend Python Developer",
            company_name="TechCorp",
            salary="100 000 руб.",
            link="https://hh.ru",
        ),
        VacancyDTO(
            title="Senior FastAPI Developer",
            company_name="FinTech Lab",
            salary="200 000 ₽",
            link="https://job.ru",
        ),
        VacancyDTO(
            title="Remote Python Engineer",
            company_name="GlobalSoft",
            salary="3 000 USD",
            link="https://habr.com",
        ),
    ]

    await repo.create_many(vacancies)
    await db_session.commit()

    response = client.get("/api/vacancies/analytics")

    assert response.status_code == 200

    analytics = response.json()

    assert analytics["total_vacancies"] == 3
    assert analytics["vacancies_with_salary"] == 2
    assert analytics["min_salary"] == 100000
    assert analytics["max_salary"] == 200000
    assert analytics["avg_salary"] == 150000


def test_export_vacancies_empty_db_returns_404(client):
    response = client.get("/api/vacancies/export")

    assert response.status_code == 404
    assert response.json().get("detail") == "No vacancies available for export"


def test_export_vacancies_csv_success(client, seed_vacancies):
    response = client.get("/api/vacancies/export", params={"format": "csv"})

    assert response.status_code == 200
    assert "text/csv" in response.headers["content-type"]
    assert "vacancies_report.csv" in response.headers["content-disposition"]

    response_text = response.text

    assert "Title,Company_name,Salary,Link" in response_text
    assert "https://habr.com" in response_text
    assert "https://hh.ru" in response_text


def test_export_vacancies_xlsx_success(client, seed_vacancies):
    response = client.get("/api/vacancies/export", params={"format": "xlsx"})

    assert response.status_code == 200
    assert (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        in response.headers["content-type"]
    )
    assert "vacancies_report.xlsx" in response.headers["content-disposition"]

    response_content = response.content

    assert len(response_content) > 0
    assert response_content.startswith(b"PK")


def test_export_vacancies_invalid_format_returns_422(client):
    response = client.get("/api/vacancies/export", params={"format": "pdf"})

    assert response.status_code == 422


def test_export_vacancies_deletes_temp_files_success(
    client, seed_vacancies, monkeypatch
):
    created_paths = []
    real_ntf = NamedTemporaryFile

    def spy_ntf(*args, **kwargs):
        tmp_file = real_ntf(*args, **kwargs)
        created_paths.append(Path(tmp_file.name))
        return tmp_file

    monkeypatch.setattr("src.api.NamedTemporaryFile", spy_ntf)

    client.get("/api/vacancies/export", headers={"X-Forwarded-For": "203.0.113.10"})

    assert len(created_paths) == 1
    assert not created_paths[0].exists()


def test_export_vacancies_deletes_temp_files_fail(client, seed_vacancies, monkeypatch):
    created_paths = []
    real_ntf = NamedTemporaryFile

    def spy_ntf(*args, **kwargs):
        tmp_file = real_ntf(*args, **kwargs)
        created_paths.append(Path(tmp_file.name))
        return tmp_file

    monkeypatch.setattr("src.api.NamedTemporaryFile", spy_ntf)

    async def fake_export(*args, **kwargs):
        raise RuntimeError("export failed")

    monkeypatch.setattr("src.api.export_vacancies_to_csv", fake_export)

    with pytest.raises(RuntimeError, match="export failed"):
        client.get("/api/vacancies/export", headers={"X-Forwarded-For": "203.0.113.11"})

    assert len(created_paths) == 1
    assert not created_paths[0].exists()
