from unittest.mock import patch
from pathlib import Path

from streamlit.testing.v1 import AppTest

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
