import pytest

from src.config import Settings


def test_read_env_config(monkeypatch):
    monkeypatch.delenv("EXTERNAL_CORE_GATEWAY", raising=False)
    assert Settings(_env_file=None).EXTERNAL_CORE_GATEWAY is None

    monkeypatch.setenv("EXTERNAL_CORE_GATEWAY", "")
    assert Settings(_env_file=None).EXTERNAL_CORE_GATEWAY is None

    monkeypatch.setenv("EXTERNAL_CORE_GATEWAY", " ")
    assert Settings(_env_file=None).EXTERNAL_CORE_GATEWAY is None

    monkeypatch.setenv("EXTERNAL_CORE_GATEWAY", "http://127.0.0.1:8080 ")
    assert Settings(_env_file=None).EXTERNAL_CORE_GATEWAY == "http://127.0.0.1:8080"


def test_settings_accepts_explicit_none():
    assert (
        Settings(_env_file=None, EXTERNAL_CORE_GATEWAY=None).EXTERNAL_CORE_GATEWAY
        is None
    )


@pytest.mark.parametrize(
    "field_name", ["EXTERNAL_CORE_GATEWAY", "DOCS_USERNAME", "DOCS_PASSWORD"]
)
def test_empty_str_to_none(field_name, monkeypatch):
    monkeypatch.setenv(field_name, "")
    assert getattr(Settings(_env_file=None), field_name) is None
