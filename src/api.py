import asyncio
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Literal
from urllib.parse import urlparse

import structlog
from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, status
from fastapi.openapi.docs import get_redoc_html, get_swagger_ui_html
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from src.config import settings
from src.database import get_session, get_sqlalchemy_dsn
from src.logger import configure_logging
from src.network.client import ResilientNetworkClient
from src.network.routing import NetworkNodeDTO, RoundRobinNodeProvider
from src.rate_limit import RateLimitMiddleware
from src.repositories.vacancy import VacancyRepository
from src.schedulers.manager import init_scheduler
from src.schemas import SalaryAnalyticsResponse, VacancyDTO, VacancyResponse
from src.utils.analytics import calculate_salary_breakdown, parse_salary_to_numeric
from src.utils.exports import export_vacancies_to_csv, export_vacancies_to_xlsx

configure_logging()
logger = structlog.get_logger()


def _load_nodes_from_file(nodes_file: str) -> list[NetworkNodeDTO]:
    project_root = Path(__file__).resolve().parent.parent
    nodes_path = project_root / nodes_file

    nodes = []

    if nodes_path.exists():
        content = nodes_path.read_text(encoding="utf-8").strip()
        raw_urls = content.splitlines() if content else []

        for raw_url in raw_urls:
            raw_url = raw_url.strip()
            if not raw_url:
                continue

            parsed_url = urlparse(raw_url)
            if not parsed_url.hostname or not parsed_url.port:
                continue

            node = NetworkNodeDTO(
                protocol=parsed_url.scheme,
                host=parsed_url.hostname,
                port=parsed_url.port,
            )

            nodes.append(node)

    return nodes


@asynccontextmanager
async def lifespan(app: FastAPI):
    database_url = get_sqlalchemy_dsn(settings.DATABASE_URL)

    engine = create_async_engine(database_url)
    app.state.engine = engine

    session_factory = async_sessionmaker(
        engine,
        expire_on_commit=False,
        class_=AsyncSession,
    )
    app.state.session_factory = session_factory

    nodes = await asyncio.to_thread(_load_nodes_from_file, settings.NETWORK_NODES_FILE)

    node_provider = RoundRobinNodeProvider(nodes=nodes) if nodes else None
    network_client = ResilientNetworkClient(node_provider=node_provider)

    scheduler = init_scheduler(session_factory, network_client=network_client)
    if not getattr(app.state, "disable_scheduler_start", False):
        scheduler.start()
    app.state.scheduler = scheduler

    yield

    if scheduler.running:
        scheduler.shutdown()

    await network_client.close()

    await engine.dispose()


def verify_docs_credentials(
    credentials: HTTPBasicCredentials | None = Depends(HTTPBasic(auto_error=False)),
) -> None:
    if not settings.DOCS_USERNAME or not settings.DOCS_PASSWORD:
        return
    if (
        credentials is None
        or not secrets.compare_digest(
            credentials.username.encode("utf-8"), settings.DOCS_USERNAME.encode("utf-8")
        )
        or not secrets.compare_digest(
            credentials.password.encode("utf-8"), settings.DOCS_PASSWORD.encode("utf-8")
        )
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized",
            headers={"WWW-Authenticate": "Basic"},
        )


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(RateLimitMiddleware, limit=60, window_seconds=60)


@app.get("/health")
async def health_check(
    session: AsyncSession = Depends(get_session),
) -> JSONResponse:
    try:
        await session.execute(text("SELECT 1"))

        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={"status": "OK", "database": "connected"},
        )
    except Exception as exc:
        logger.exception("health_check_db_failed", error=str(exc))

        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "Service Unavailable", "database": "disconnected"},
        )


@app.get("/api/vacancies", response_model=list[VacancyResponse])
async def get_all_vacancies(
    session: AsyncSession = Depends(get_session),
) -> list[VacancyDTO]:
    repository = VacancyRepository(session)

    return await repository.get_all()


@app.get("/api/vacancies/analytics", response_model=SalaryAnalyticsResponse)
async def get_vacancies_analytics(
    session: AsyncSession = Depends(get_session),
) -> SalaryAnalyticsResponse:
    repository = VacancyRepository(session)
    vacancies = await repository.get_all()

    valid_numeric_salaries: list[int] = []

    for vacancy in vacancies:
        numeric_salary = parse_salary_to_numeric(vacancy.salary)

        if numeric_salary is not None:
            valid_numeric_salaries.append(numeric_salary)

    salary_breakdown = calculate_salary_breakdown(valid_numeric_salaries)

    return SalaryAnalyticsResponse(
        total_vacancies=len(vacancies),
        vacancies_with_salary=len(valid_numeric_salaries),
        **(salary_breakdown or {}),
    )


@app.get("/api/vacancies/export")
async def export_vacancies(
    background_tasks: BackgroundTasks,
    session: AsyncSession = Depends(get_session),
    format: Literal["csv", "xlsx"] = "csv",  # noqa: A002
) -> FileResponse:
    repository = VacancyRepository(session)
    vacancies = await repository.get_all()

    if not vacancies:
        raise HTTPException(status_code=404, detail="No vacancies available for export")

    with NamedTemporaryFile(suffix=f".{format}", delete=False) as tmp_file:
        tmp_path = Path(tmp_file.name)

    try:
        if format == "csv":
            await export_vacancies_to_csv(vacancies, file_path=str(tmp_path))

            media_type = "text/csv"
        else:
            await export_vacancies_to_xlsx(vacancies, file_path=str(tmp_path))

            media_type = (
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )
    except Exception:
        await asyncio.to_thread(tmp_path.unlink, missing_ok=True)
        raise

    background_tasks.add_task(tmp_path.unlink, missing_ok=True)

    return FileResponse(
        tmp_path,
        filename=f"vacancies_report.{format}",
        media_type=media_type,
    )


@app.get(
    "/openapi.json",
    dependencies=[Depends(verify_docs_credentials)],
    include_in_schema=False,
)
def get_openapi_json() -> JSONResponse:
    return JSONResponse(app.openapi())


@app.get(
    "/docs",
    dependencies=[Depends(verify_docs_credentials)],
    include_in_schema=False,
)
def get_docs() -> HTMLResponse:
    return get_swagger_ui_html(
        openapi_url="/openapi.json", title=f"{app.title} - Swagger UI"
    )


@app.get(
    "/redoc",
    dependencies=[Depends(verify_docs_credentials)],
    include_in_schema=False,
)
def get_redoc() -> HTMLResponse:
    return get_redoc_html(openapi_url="/openapi.json", title=f"{app.title} - ReDoc")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("src.api:app", host="127.0.0.1", port=8000, reload=True)
