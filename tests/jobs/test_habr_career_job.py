from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, Mock, patch

import httpx
from sqlalchemy import select
from structlog.testing import capture_logs

from src.exceptions.fetcher import FetcherNetworkError
from src.fetchers.habr_career import HABR_CAREER_URL
from src.models.vacancy import VacancyModel
from src.schedulers.habr_career import run_habr_career_job


async def test_run_habr_career_job(db_session, habr_mock_html):
    client = AsyncMock()
    response = Mock()

    response.text = habr_mock_html
    client.make_request.return_value = response

    with patch("src.schedulers.habr_career.ResilientNetworkClient") as mock_client:
        mock_client.return_value = client

        @asynccontextmanager
        async def fake_session_factory():
            yield db_session

        with capture_logs() as cap_logs:
            await run_habr_career_job(
                session_factory=fake_session_factory, network_client=client
            )

            cap_log = {
                "event": "habr_career_job_completed",
                "log_level": "info",
                "parsed_count": 1,
                "created_count": 1,
            }

            assert cap_log in cap_logs

    client.make_request.assert_awaited_once_with(HABR_CAREER_URL)

    db_vacancies_object = await db_session.execute(select(VacancyModel))
    db_vacancies = db_vacancies_object.scalars().all()

    assert len(db_vacancies) == 1

    vacancies_by_link = {vacancy.link: vacancy for vacancy in db_vacancies}

    assert "https://career.habr.com/vacancies/10001" in vacancies_by_link

    target_vacancy = vacancies_by_link["https://career.habr.com/vacancies/10001"]

    assert target_vacancy.title == "Python Developer (FastAPI)"
    assert target_vacancy.company_name == "Test Company"
    assert target_vacancy.salary == "от 150 000 ₽"
    assert target_vacancy.link == "https://career.habr.com/vacancies/10001"


async def test_run_habr_career_job_fetcher_error(db_session):
    with patch(
        "src.schedulers.habr_career.fetch_habr_career",
        new_callable=AsyncMock,
    ) as mock_fetch:
        fake_network_error = httpx.ConnectError("Network dead")
        mock_fetch.side_effect = FetcherNetworkError(
            "Network failure", original_exception=fake_network_error
        )

        with patch("src.schedulers.habr_career.parse_habr_vacancies") as mock_parser:

            @asynccontextmanager
            async def fake_session_factory():
                yield db_session

            client = AsyncMock()

            await run_habr_career_job(
                session_factory=fake_session_factory, network_client=client
            )

            mock_parser.assert_not_called()
