from dataclasses import replace
from unittest.mock import patch
from pathlib import Path

from openai import AzureOpenAI, OpenAI
from streamlit.testing.v1 import AppTest

from catalog import openai_client
from config import Settings


TABLE = {
    "schema": "automobile",
    "name": "sales",
    "description": "",
    "columns": [{"name": "sale_price", "type": "numeric", "nullable": False, "description": ""}],
    "relationships": [],
}
SETTINGS = Settings(
    source_dsn="postgresql://reader@localhost/demo",
    catalog_dsn="postgresql://catalog@localhost/demo",
    schemas=("automobile",),
    timeout=30,
    catalog="demo",
    metadata_file="metadata.json",
    endpoint="https://example.openai.azure.com",
    api_key="test",
    api_version="2024-10-21",
    chat_deployment="chat",
    embedding_deployment="embed",
    dimensions=3,
    retrieval_tables=8,
    max_rows=100,
)


def test_openai_v1_endpoint_uses_v1_client():
    settings = replace(SETTINGS, endpoint="https://example.services.ai.azure.com/openai/v1/")

    client = openai_client(settings)

    assert type(client) is OpenAI
    assert str(client.base_url) == "https://example.services.ai.azure.com/openai/v1/"


def test_legacy_azure_endpoint_keeps_azure_client():
    client = openai_client(SETTINGS)

    assert type(client) is AzureOpenAI


def test_schema_setting_reloads_dotenv_with_file_precedence(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    monkeypatch.setattr("config.find_dotenv", lambda: str(env_file))
    for key in ("SOURCE_DATABASE_DSN", "CATALOG_DATABASE_DSN", "CATALOG_NAME", "AZURE_OPENAI_ENDPOINT",
                "AZURE_OPENAI_API_KEY", "AZURE_OPENAI_CHAT_DEPLOYMENT", "AZURE_OPENAI_EMBEDDING_DEPLOYMENT",
                "SOURCE_SCHEMAS"):
        monkeypatch.delenv(key, raising=False)

    def write_env(schema):
        env_file.write_text(
            "SOURCE_DATABASE_DSN=source\nCATALOG_DATABASE_DSN=catalog\nCATALOG_NAME=demo\n"
            "AZURE_OPENAI_ENDPOINT=https://example.com\nAZURE_OPENAI_API_KEY=test\n"
            "AZURE_OPENAI_CHAT_DEPLOYMENT=chat\nAZURE_OPENAI_EMBEDDING_DEPLOYMENT=embed\n"
            + (f"SOURCE_SCHEMAS={schema}\n" if schema is not None else ""),
            encoding="utf-8",
        )

    write_env("automobile")
    assert Settings.from_env().schemas == ("automobile",)
    write_env("healthcare")
    assert Settings.from_env().schemas == ("healthcare",)
    monkeypatch.setenv("SOURCE_SCHEMAS", "external")
    monkeypatch.setenv("CATALOG_NAME", "external")
    assert Settings.from_env().schemas == ("healthcare",)
    assert Settings.from_env().catalog == "demo"
    write_env(None)
    assert Settings.from_env().schemas == ("external",)
    write_env("healthcare")
    assert Settings.from_env().schemas == ("healthcare",)

    with patch("database.discover", return_value=[TABLE]) as discover, patch("catalog.refresh"):
        app = AppTest.from_file(Path(__file__).resolve().parent.parent / "app.py", default_timeout=60).run()
        assert any("Source schemas: **healthcare**" in item.value for item in app.sidebar.markdown)
        write_env("automobile")
        next(button for button in app.sidebar.button if button.label == "Refresh metadata catalog").click().run()
        assert any("Source schemas: **automobile**" in item.value for item in app.sidebar.markdown)
        assert discover.call_args.args[0].schemas == ("automobile",)


def test_generate_review_and_execute():
    sql = "SELECT SUM(sale_price) FROM automobile.sales"
    with (
        patch("config.Settings.from_env", return_value=SETTINGS),
        patch("catalog.retrieve", return_value=[TABLE]),
        patch("database.discover", return_value=[TABLE]),
        patch("catalog.generate_sql", return_value=sql),
        patch("database.execute", return_value=(["revenue"], [(90000,)], False)) as execute,
    ):
        app = AppTest.from_file(Path(__file__).resolve().parent.parent / "app.py", default_timeout=60).run()
        app.text_area[0].set_value("What is the revenue?")
        next(button for button in app.button if button.label == "Generate SQL").click().run()
        assert not app.exception
        assert app.code[0].value == sql
        execute.assert_not_called()
        next(button for button in app.button if button.label == "Execute SQL").click().run()
        assert not app.exception
        execute.assert_called_once_with(SETTINGS, sql)
        assert app.dataframe[0].value.iloc[0, 0] == 90000


def test_generated_sql_is_cleared_when_source_schemas_change():
    sql = "SELECT SUM(sale_price) FROM automobile.sales"
    with (
        patch("config.Settings.from_env", return_value=SETTINGS) as settings,
        patch("catalog.retrieve", return_value=[TABLE]),
        patch("database.discover", return_value=[TABLE]),
        patch("catalog.generate_sql", return_value=sql),
    ):
        app = AppTest.from_file(Path(__file__).resolve().parent.parent / "app.py", default_timeout=60).run()
        app.text_area[0].set_value("What is the revenue?")
        next(button for button in app.button if button.label == "Generate SQL").click().run()
        assert app.code[0].value == sql

        settings.return_value = replace(SETTINGS, schemas=("healthcare",))
        app.run()
        assert not app.code
        assert any("Configuration changed" in message.value for message in app.info)
