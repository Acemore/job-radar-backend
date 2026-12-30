import pytest


@pytest.fixture
def mock_vacancy_full():
    return """
    <div class="vacancy-card">
        <div class="vacancy-card__title">
            <a href="/vacancies/10000123">Senior Python Developer</a>
        </div>
        <div class="vacancy-card__company-title">
            <a href="/companies/cyber_core">Cyber Core Tech</a>
        </div>
        <div class="vacancy-card__title-line">
            <div class="salary">
                от&nbsp;250&nbsp;000&nbsp;до&nbsp;350&nbsp;000&nbsp;₽
            </div>
        </div>
    </div>
    """


@pytest.fixture
def mock_vacancy_alternative():
    return """
    <div class="vacancy-card">
        <div class="vacancy-card__title">
            <a href="/vacancies/999999">Frontend Engineer (React)</a>
        </div>
        <div class="vacancy-card__company">ООО Рога и Копыта</div>
        <div class="vacancy-card__salary">до 4 000 $</div>
    </div>
    """


@pytest.fixture
def mock_vacancy_empty():
    return """
    <div class="vacancy-card">
        <div class="vacancy-card__title">
            <a>Анонимная вакансия</a>
        </div>
    </div>
    """


@pytest.fixture(scope="session")
def hh_mock_dirty_data() -> str:
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Стресс-тест парсера - hh.ru</title>
    </head>
    <body>
        <template style="display:none" id="HH-Lux-InitialState">
            {
                "vacancySearchResult": {
                    "vacancies": [
                        {
                            "vacancyId": 999999,
                            "name": "Python Developer",
                            "company": {},
                            "compensation": {
                                "noCompensation": true
                            }
                        },
                        {
                            "vacancyId": 888888,
                            "name": "Senior FastAPI Engineer",
                            "company": null,
                            "compensation": {
                                "to": 400000
                            }
                        }
                    ]
                }
            }
        </template>
    </body>
    </html>
    """.strip()


@pytest.fixture
def mock_vacancy_with_salary_hint() -> str:
    return """
    <div class="vacancy-card">
        <div class="vacancy-card__title">
            <a href="/vacancies/1000170531">Backend Engineer (Python)</a>
        </div>
        <div class="vacancy-card__company-title">
            <a href="/companies/evraz">ЕВРАЗ</a>
        </div>
        <div class="vacancy-card__salary">
            Зарплата не указана
            <span>
                Похожие специалисты получают 77 000 - 119 000 ₽
            </span>
        </div>
    </div>
    """


@pytest.fixture
def mock_vacancy_with_basic_salary_and_hint() -> str:
    return """
    <div class="vacancy-card">
        <div class="vacancy-card__title">
            <a href="/vacancies/1000170888">Data Engineer (ETL)</a>
        </div>
        <div class="vacancy-card__company-title">
            <a href="/companies/selectel">Selectel</a>
        </div>
        <div class="vacancy-card__salary">
            <div class="basic-salary">от 200 000 ₽</div>
            <div class="salary-hint">
                Похожие специалисты получают 180 000 - 250 000 ₽
            </div>
        </div>
    </div>
    """
