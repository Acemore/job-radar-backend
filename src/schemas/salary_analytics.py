from pydantic import BaseModel


class SalaryAnalyticsResponse(BaseModel):
    total_vacancies: int
    vacancies_with_salary: int
    min_salary: int | None = None
    max_salary: int | None = None
    avg_salary: int | None = None
